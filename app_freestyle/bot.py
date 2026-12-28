"""AxtroBot Freestyle for RLBot v5, offline and LAN games: it would rather score with a trick than the safe way.

It picks new buttons 15 times a second, and halfway through every move once more. During the last few frames of each
move it tries its next moves out in its own copy of the match (look_ahead.py) and takes the one that ends best. If
looking ahead is not possible on this PC, or a thought is not ready in time, it plays the brain's favourite move instead.
"""
import os
import sys
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (this folder's files, not those of the other AxtroBot)
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np  # noqa: E402
from rlbot.flat import ControllerState, GamePacket, MatchPhase  # noqa: E402
from rlbot.managers import Bot  # noqa: E402
from rlgym.rocket_league import common_values as cv  # noqa: E402
from rlgym.rocket_league.action_parsers import LookupTableAction  # noqa: E402
from rlgym_compat import GameState  # noqa: E402

import config  # noqa: E402
from env import build_obs_builder  # noqa: E402
from look_ahead import Delay, LookAhead, buttons, describe  # noqa: E402
from policy import Brain  # noqa: E402

AGENT_ID = "homegrown/rl-bot-freestyle"  # must match agent_id in bot.toml


class TrainedBot(Bot):
    def initialize(self):
        self.brain = Brain()
        self.brain.load_best()
        self.logger.info("Loaded AxtroBot Freestyle at %s steps", f"{self.brain.steps:,}")

        self.action_table = LookupTableAction.make_lookup_table()
        self.obs_builder = build_obs_builder()
        self.game_state = GameState.create_compat_game_state(self.field_info, self.match_config)
        self.controller = ControllerState()
        self.last_decision_frame = None
        self.last_frame = None
        self.air_time = {}

        # Boost pads: the game lists them in a different order than training did. Its timer counts the seconds UNTIL a pad is
        # back, as training did (measured in real matches), although RLBot describes it as the time since it was taken.
        # _fix_boost_pad_timers keeps an eye on which way it runs.
        self.pad_seen, self.pad_rises = {}, 0
        known = np.array(cv.BOOST_LOCATIONS)[:, :2]
        self.pad_index, self.pad_recharge = [], []
        for pad in self.field_info.boost_pads:
            xy = np.array([pad.location.x, pad.location.y])
            self.pad_index.append(int(np.argmin(np.linalg.norm(known - xy, axis=1))))
            self.pad_recharge.append(float(cv.BIG_PAD_RECHARGE_SECONDS if pad.is_full_boost
                                           else cv.SMALL_PAD_RECHARGE_SECONDS))

        self.ahead = None
        self.plan = None  # the next move, once it has been thought about
        self.half_plan = self.move = None  # the same for the middle of a move; the move being made
        self.noted = None  # the last frame whose tricks were written down
        self.touch_time = {}  # when each car last touched the ball
        self.delay = Delay()
        self.failures, self.slowest = 0, 0.0
        self.count = {"looked ahead": 0, "favourite": 0, "halves": 0, "changed": 0}
        try:
            ahead = LookAhead()
            for _ in range(10):  # (the first thoughts are slow: get them over with before the match)
                ahead.prepare(0, ahead.think(0), 0)
            ahead.forget()
            self.lead = int(ahead.settings["lead_ticks"])
            self.ahead = ahead
            self.logger.info("Looking ahead%s", "" if ahead.small else " (without AVX-512: fewer lines per move)")
        except Exception as error:
            self.logger.warning("Cannot look ahead on this PC (%s): playing the brain's favourite moves.", error)

    def get_output(self, packet: GamePacket) -> ControllerState:
        self.game_state.update(packet)
        self._track(packet)
        playing = packet.match_info.match_phase in (MatchPhase.Active, MatchPhase.Kickoff)
        if not self.brain.loaded or not playing or len(packet.balls) == 0:
            self.last_decision_frame = self.plan = self.half_plan = self.move = self.noted = None
            if self.ahead is not None:
                self.ahead.forget()
                self.ahead.new_round()
            self.controller = ControllerState()
            return self.controller

        # New buttons every TICK_SKIP frames, held in between (same rhythm as training).
        frame = packet.match_info.frame_num
        for player in packet.players:
            if player.player_id == self.player_id:
                self.delay.note(frame, buttons(player.last_input))
        if self.ahead is not None:
            self._note(packet, frame)
        since = None if self.last_decision_frame is None else frame - self.last_decision_frame
        if since is None or not 0 <= since < config.TICK_SKIP:
            plan, self.plan, self.half_plan = self.plan, None, None
            self.last_decision_frame = frame
            if plan is not None and since is not None and 0 <= since < config.TICK_SKIP + 4:
                self.count["looked ahead"] += 1
                self._press(plan)
            else:
                self.count["favourite"] += 1
                if self.ahead is not None:
                    self.ahead.forget()
                self._decide(packet)
                self.move = None
            self.delay.pressed(frame, buttons(self.controller))
        elif self.ahead is not None:
            self._between(packet, frame, since)
        return self.controller

    def _between(self, packet: GamePacket, frame, since):
        """While a move is being made: think about going on with it at its middle, then about the next one."""
        middle = config.TICK_SKIP // 2
        if self.move is not None:
            if since < middle:
                if self.half_plan is None and since >= middle - self.lead:
                    self.half_plan = self._think(packet, middle - since + self.delay.frames, frame, self.move)
                return
            if self.half_plan is not None:
                plan, self.half_plan = self.half_plan, None
                self.count["halves"] += 1
                if plan != self.move:  # it has changed its mind
                    self.count["changed"] += 1
                    self._press(plan)
                    self.delay.pressed(frame, buttons(self.controller))
        if self.plan is None and since >= config.TICK_SKIP - self.lead:
            self.plan = self._think(packet, config.TICK_SKIP - since + self.delay.frames, frame)

    def _note(self, packet: GamePacket, frame):
        """Keep up which tricks are under way (every packet: a touch or a flip can be over before the next decision)."""
        try:
            touched = [0, 0]
            for player in packet.players:
                when = None if player.latest_touch is None else player.latest_touch.game_seconds
                before = self.touch_time.get(player.player_id, "new")
                self.touch_time[player.player_id] = when
                if when is not None and before != "new" and when != before and player.team in (0, 1):
                    touched[player.team] = 1
            self._look(packet)
            self.ahead.note(0 if self.noted is None else frame - self.noted, *touched)
            self.noted = frame
        except Exception as error:
            self._failed(error)

    def _look(self, packet: GamePacket):
        """Write the match as it is now down for the simulator. Returns our side."""
        self._refresh(packet)
        return describe(self.ahead.state, self.game_state, self.player_id, self.controller,
                        {p.player_id: p for p in packet.players})

    def _think(self, packet: GamePacket, ticks, frame, holding=None):
        """The best move for the moment "ticks" frames away (when it will start), or None. holding: the move it would
        be halfway through then."""
        ticks = max(ticks - 1, 0)  # (the game carries out a new move in the very next tick, the simulator one tick after that)
        try:
            side = self._look(packet)
            self.ahead.put()
            self.ahead.play_on(ticks)
            move = self.ahead.think(side, holding)
            if holding is None:
                self.ahead.watch(side, frame + ticks)
            self.ahead.prepare(side, move, holding is None)
            self.slowest = max(self.slowest, float(self.ahead.info[1]))
            return move
        except Exception as error:
            self._failed(error)
            return None

    def _failed(self, error):
        self.failures += 1
        if self.failures in (1, 10, 100, 1000):
            self.logger.warning("Looking ahead failed %d times (%s)", self.failures, error)

    def retire(self):
        if self.ahead is not None:
            self.logger.info("Moves: %s, failures %d, slowest thought %.0f ms", self.count, self.failures, self.slowest)
            self.ahead.close()

    def _track(self, packet: GamePacket):
        """Every frame, patch two details so the game looks exactly like the training simulator.

        1. "Time since the jump ended": the simulator always knows it; the game only reports
           it while a flip is still available, so we run our own clock.
        2. "Is boosting": holding the boost button with an empty tank is not boosting.
        """
        frame = packet.match_info.frame_num
        elapsed = 0 if self.last_frame is None else max(frame - self.last_frame, 0)
        self.last_frame = frame
        for player_id, car in self.game_state.cars.items():
            if self.ahead is not None and car.is_jumping and car.jump_time > 4.5 / 120:
                car.on_ground = False  # (the wheels leave the ground 5 frames after a jump starts)
            if car.boost_amount <= 0:
                car.boost_active_time = 0.0
            if car.on_ground or not car.has_jumped or car.is_jumping:
                self.air_time[player_id] = 0.0
            else:
                self.air_time[player_id] = min(self.air_time.get(player_id, 0.0) + elapsed / 120.0,
                                               cv.DOUBLEJUMP_MAX_DELAY)

    def _build_obs(self, packet: GamePacket):
        """What the bot sees right now, laid out exactly like the training observations."""
        me = self.game_state.cars.get(self.player_id)
        if me is None:
            return None
        self._refresh(packet)
        return self.obs_builder.build_obs([self.player_id], self._one_v_one_view(me), {})[self.player_id]

    def _decide(self, packet: GamePacket):
        obs = self._build_obs(packet)
        if obs is None:
            return
        self._press(int(self.brain.act(obs)[0]))

    def _press(self, move):
        self.move = move
        action = self.action_table[move]
        self.controller = ControllerState(
            throttle=float(action[0]), steer=float(action[1]), pitch=float(action[2]), yaw=float(action[3]),
            roll=float(action[4]), jump=bool(action[5] > 0), boost=bool(action[6] > 0),
            handbrake=bool(action[7] > 0),
        )

    def _refresh(self, packet: GamePacket):
        """Two numbers the game counts differently: time until a boost pad is back, and time since a jump ended."""
        self._fix_boost_pad_timers(packet)
        for player_id, car in self.game_state.cars.items():
            car.air_time_since_jump = self.air_time.get(player_id, 0.0)

    def _fix_boost_pad_timers(self, packet: GamePacket):
        timers = self.game_state.boost_pad_timers
        for i, pad in enumerate(packet.boost_pads):
            before, now = self.pad_seen.get(i, 0.0), 0.0 if pad.is_active else float(pad.timer)
            self.pad_seen[i] = now
            if before > 0 and now > 0 and 0 < abs(now - before) < 1:  # still the same wait: does the number fall or rise?
                self.pad_rises = min(max(self.pad_rises + (1 if now > before else -1), -50), 50)
            left = self.pad_recharge[i] - now if self.pad_rises > 0 else now
            timers[self.pad_index[i]] = 0.0 if pad.is_active else min(max(left, 0.0), self.pad_recharge[i])

    def _one_v_one_view(self, me):
        """The bot trained 1v1, so show it only itself and the nearest opponent."""
        state = self.game_state
        cars = {self.player_id: me}
        opponents = [car for car in state.cars.values() if car.team_num != me.team_num]
        if opponents:
            cars["opponent"] = min(
                opponents, key=lambda car: float(np.linalg.norm(car.physics.position - me.physics.position)))
        return SimpleNamespace(cars=cars, ball=state.ball, inverted_ball=state.inverted_ball,
                               boost_pad_timers=state.boost_pad_timers,
                               inverted_boost_pad_timers=state.inverted_boost_pad_timers)


if __name__ == "__main__":
    TrainedBot(AGENT_ID).run(wants_match_communications=False, wants_ball_predictions=False)

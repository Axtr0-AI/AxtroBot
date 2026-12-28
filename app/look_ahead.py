"""Looking ahead: before every move the bot tries a number of plans out in a copy of the match, plays each on for about
half a second and takes the one that ends best. In there its own brain drives its car, and the other car plays on in
several ways: like the brain, like a person, or, when it could be coming for a crash, straight at the bot's car.
None of the bot's plans is written by hand: they are the brain's own play, that of two helper brains, or moves out of a hat.
While a move is being made it already looks for good plans for the next decision ("prepare"); the decision itself then
tries the best of those again from what really happened.

The work is done in look_ahead.dll on several processor threads. The folder "ahead" next to this file holds it, the
brains, the arena's shape and settings.json. It needs a processor with AVX2 (nearly every PC since 2015). With AVX-512
it uses smaller, faster copies of the brains for the lines it plays on, so it gets through more of them.
"""
import collections
import ctypes
import json
import math
import os
import threading

import numpy as np

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ahead")
_F = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
_I = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
PADS, CAR = 34, 58
TOO_LONG = 8.0  # ms over its time: the answer is due 25 ms after a thought begins


def _processor_is_new_enough():
    return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))  # 40 = AVX2


class LookAhead:
    def __init__(self, folder=FOLDER, **changes):
        if not _processor_is_new_enough():
            raise RuntimeError("this processor has no AVX2")
        with open(os.path.join(folder, "settings.json")) as f:
            self.settings = {**json.load(f), **changes}
        s = self.settings
        lib = self._lib = self._library(os.path.join(folder, "look_ahead.dll"))
        self._check(lib.fs_init(os.path.join(folder, "arena")))
        # half of what the processor can do at once: the other half is for the game
        threads = s.get("threads") or max(2, min(8, (os.cpu_count() or 4) // 2))
        self._handle = lib.fs_planner_create(os.path.join(folder, "policy.bin"), os.path.join(folder, "critic.bin"),
                                             s["scale"], s["gamma"], threads, 1)
        if not self._handle:
            raise RuntimeError(lib.fs_last_error().decode(errors="replace"))
        self.small = lib.fs_planner_small(self._handle, os.path.join(folder, "small.bin")) == 0  # (needs AVX-512)
        if self.small:  # how a person might drive the other car; ways: who drives it in each way of playing on, 0 the brain, 1 a person
            other = s["other_car"]
            ways = np.array(other["ways"], np.int32)
            self._check(lib.fs_planner_rival(self._handle, os.path.join(folder, other["brain"]), ways, len(ways)))
        self._danger()
        for brain in s["helpers"]:  # brains that have practised other things: a few plans are played on as they like
            self._check(lib.fs_planner_helper(self._handle, os.path.join(folder, brain["brain"]),
                                              os.path.join(folder, brain["small"]), brain["one_side"], brain["plans"]))
        self._now = self._numbers(s)
        self._early = self._numbers({**s, **s["ahead_of_time"]}) if s.get("ahead_of_time") else None
        self.light = False  # fewer plans, for a PC that does not get through all of them in time (lighten)
        self._long = collections.deque(maxlen=150)  # which of the last thoughts took too long (about 5 seconds)
        self._job, self._idle, self._wake = None, threading.Event(), threading.Event()
        self._idle.set()
        self.prepared = np.zeros(4, np.float32)
        if self._early is not None:
            threading.Thread(target=self._helper, daemon=True).start()
        self.state = np.zeros(lib.fs_planner_state_size(), dtype=np.float32)
        self.moves, self.values = np.zeros(300, np.int32), np.zeros(300, np.float32)
        self.info = np.zeros(4, np.float32)  # [ways of playing on that were finished, milliseconds, plan, lines]
        self.watched = np.zeros(4, np.float32)  # [the brain off by, the person off by, guesses checked, a person?]
        self.thoughts = 0

    @staticmethod
    def _library(path):
        lib = ctypes.CDLL(path)
        handle, number, real, text = ctypes.c_void_p, ctypes.c_int, ctypes.c_float, ctypes.c_wchar_p
        lib.fs_last_error.restype = ctypes.c_char_p
        lib.fs_planner_create.restype = handle
        lib.fs_planner_destroy.restype = None
        for name, takes in (
                ("init", [text]),
                ("planner_create", [text, text, real, real, number, ctypes.c_uint64]),
                ("planner_destroy", [handle]),
                ("planner_small", [handle, text]),
                ("planner_rival", [handle, text, _I, number]),
                ("planner_helper", [handle, text, text, number, number]),
                ("planner_danger", [handle, real, real, real, _I, number, number]),
                ("planner_put", [handle, _F]),
                ("planner_pushed", [handle, number, number]),
                ("planner_ahead", [handle, number]),
                ("planner_plan", [handle, number, _F, number, ctypes.c_uint64, _I, _F, _F]),
                ("planner_ponder", [handle, number, number, number, _F, ctypes.c_uint64, _F]),
                ("planner_stop", [handle, number]),
                ("planner_watch", [handle, number, ctypes.c_double, _F]),
                ("planner_forget", [handle])):
            getattr(lib, "fs_" + name).argtypes = takes
        return lib

    def _check(self, result):
        if result != 0:
            raise RuntimeError(self._lib.fs_last_error().decode(errors="replace"))

    def _danger(self):
        """While the other car could be on top of this one within so many seconds, it may be coming for the CAR (way -3)."""
        danger = self.settings["danger"]
        ways = np.array([w if self.small or w < 1 else 0 for w in danger["ways"]], np.int32)
        self._check(self._lib.fs_planner_danger(self._handle, danger["seconds"], danger["straight"], danger["speed"], ways,
                                                len(ways), danger["wild"]))

    @staticmethod
    def _numbers(s):
        return np.array([s[k] for k in ("tries", "rolled", "keep", "own", "deep", "often", "steps", "views", "temperature",
                                        "budget_ms", "sift", "wild", "looks", "gap")], dtype=np.float32)

    def _helper(self):
        while True:
            self._wake.wait()
            self._wake.clear()
            if self._job is None:
                return
            team, move, middle, seed = self._job
            try:
                self._lib.fs_planner_ponder(self._handle, team, move, middle, self._early, seed, self.prepared)
            except Exception:  # (no more thinking ahead of time, but nobody may wait for a thread that is gone)
                self._early = None
            self._idle.set()

    def prepare(self, team, move, middle):
        """Start looking for plans for the next decision, in the background. Any other call here ends it. middle: that
        decision comes halfway through "move"; otherwise "move" is in its second half and another one comes after it."""
        if self._early is None:
            return
        self._settle()
        self._job = (int(team), int(move), int(middle), self.thoughts + 1_000_000_007)
        self._idle.clear()
        self._wake.set()

    def _settle(self):
        if not self._idle.is_set():
            self._lib.fs_planner_stop(self._handle, 1)
            self._idle.wait()
            self._lib.fs_planner_stop(self._handle, 0)

    def put(self, pushed=(-1, -1)):
        """The match is now as "state" says. pushed: how many ticks ago a hit of the blue / orange car gave the ball its
        extra push (Pushes); below 0: not lately."""
        self._settle()
        self._check(self._lib.fs_planner_put(self._handle, self.state))
        self._check(self._lib.fs_planner_ahead(self._handle, 1))  # (works out what the wheels carry over from tick to tick)
        self._check(self._lib.fs_planner_put(self._handle, self.state))
        if max(pushed) >= 0:
            self._check(self._lib.fs_planner_pushed(self._handle, int(pushed[0]), int(pushed[1])))

    def play_on(self, ticks):
        """Play the situation on for some 1/120 s ticks with the buttons both cars are holding."""
        self._check(self._lib.fs_planner_ahead(self._handle, int(ticks)))

    def think(self, team, holding=None):
        """The move (0-89) to make in the situation now, for the blue (0) or orange (1) car. holding: the move it is
        halfway through, if this is not the beginning of a new one."""
        self._settle()
        self.thoughts += 1
        move = self._lib.fs_planner_plan(self._handle, int(team), self._now, -1 if holding is None else int(holding),
                                         self.thoughts, self.moves, self.values, self.info)
        if move < 0:
            raise RuntimeError(self._lib.fs_last_error().decode(errors="replace"))
        self._long.append(self.info[1] > self.settings["budget_ms"] + TOO_LONG)
        return move

    def too_slow(self):
        """More than a quarter of the last thoughts took too long. Every plan is always tried once, however long that takes."""
        return len(self._long) == self._long.maxlen and sum(self._long) * 4 > len(self._long)

    def lighten(self):
        """From now on with fewer plans ("light" in settings.json): on a slow PC a few that are ready in time are worth much
        more than many that are not."""
        if self.light or not self.settings.get("light"):
            return
        self._settle()
        s = self.settings
        s = self.settings = {**s, **{k: {**s[k], **v} if isinstance(v, dict) and s.get(k) else v for k, v in s["light"].items()
                                     if s.get(k) is not None}}
        self._now = self._numbers(s)
        if self._early is not None:
            self._early = self._numbers({**s, **s["ahead_of_time"]})
        self._danger()
        self.forget()
        self.light = True

    def watch(self, team, tick):
        """See which has been foreseeing the other car better, the brain or the idea of a person: once per whole move,
        right after think. tick: when that move starts."""
        self._check(self._lib.fs_planner_watch(self._handle, int(team), float(tick), self.watched))

    def forget(self):
        """The plans it had in mind no longer apply (a new round, or a move was missed)."""
        self._settle()
        self._lib.fs_planner_forget(self._handle)

    def close(self):
        if self._handle:
            self._settle()
            self._job = None
            self._wake.set()
            self._lib.fs_planner_destroy(self._handle)
            self._handle = None


def buttons(c):
    return (c.throttle, c.steer, c.pitch, c.yaw, c.roll, float(c.jump), float(c.boost), float(c.handbrake))


def describe(state, game, me_id, holding, players):
    """Fill "state" with the match as RLBot reports it. game: rlgym_compat's GameState (pad timers already in seconds
    until respawn); holding: the buttons our own car holds; players: RLBot's PlayerInfo by player id.
    Returns our car's side (0 blue, 1 orange)."""
    me = game.cars[me_id]
    others = [(k, c) for k, c in game.cars.items() if c.team_num == 1 - me.team_num]
    if not others:
        raise RuntimeError("no other car")
    other_id, other = min(others, key=lambda kc: float(np.linalg.norm(kc[1].physics.position - me.physics.position)))
    ball = game.ball
    state[0:3], state[3:6], state[6:9] = ball.position, ball.linear_velocity, ball.angular_velocity
    state[9:9 + PADS] = game.boost_pad_timers
    side = 0 if me.is_blue else 1
    for player_id, car, seat in ((me_id, me, side), (other_id, other, 1 - side)):
        c = state[9 + PADS + seat * CAR:9 + PADS + (seat + 1) * CAR]
        c[:] = 0
        p = car.physics
        m = p.rotation_mtx  # columns: forward, right, up
        c[0:3], c[3:6], c[6:9] = p.position, p.linear_velocity, p.angular_velocity
        c[9:12], c[12:15], c[15:18] = m[:, 0], m[:, 1], m[:, 2]
        info = players[player_id]
        held = buttons(holding if player_id == me_id else info.last_input)
        c[18:27] = (car.boost_amount, car.on_ground, car.has_jumped, car.is_jumping, min(car.jump_time, 0.2) if car.is_jumping else 0.2 if car.has_jumped else 0.0,
                    car.has_double_jumped, car.has_flipped, car.is_flipping and not car.on_ground, car.flip_time)
        c[27:30] = car.flip_torque
        c[30:35] = (car.air_time_since_jump, car.demo_respawn_timer, car.supersonic_time, car.boost_active_time, car.handbrake)
        c[35:43] = held
        c[43:51] = buttons(info.last_input)  # (the tick before: what the game says it used)
    return side


class Delay:
    """How many game frames (1/120 s) later than expected the game carries out a button press: the look-ahead plans from
    the moment its move will really start. Measured from the game's own report of the last buttons."""

    def __init__(self, start=0, most=4):
        self.frames, self.most = int(start), most
        self.seen = collections.deque(maxlen=41)
        self.waiting = self.last = None
        self.before = 0  # the packet before this one

    def pressed(self, frame, buttons):
        """New buttons were sent, as the answer to the packet of this frame."""
        buttons = np.array(buttons, dtype=np.float32)
        if self.last is None or np.abs(buttons - self.last).max() > 0.02:
            self.waiting = (frame, buttons)
        self.last = buttons

    def note(self, frame, reported):
        """What the game says our buttons were in the frame before this packet. In the packet before it they were not there
        yet: below 120 FPS there are several frames in between, and the game takes new buttons at the first of them."""
        before, self.before = self.before, frame
        if self.waiting is None:
            return
        reported = np.array(reported, dtype=np.float32)
        late = max(before, self.waiting[0]) - self.waiting[0] if frame > self.waiting[0] else -1
        if late < 0 or late > 7:
            self.waiting = None
        elif np.abs(reported - self.waiting[1]).max() <= 0.02:
            self.waiting = None
            self.seen.append(late)
            if len(self.seen) >= 9:
                self.frames = int(min(self.most, np.median(self.seen)))


class Pushes:
    """When a hit last gave the ball its extra push. The game never gives it in two ticks running, and a thought that
    begins in the middle of a hit has to know, or its imagined ball is pushed twice. No packet says so. It was now if a
    car has touched the ball and the ball's speed jumped, or, in case the game reports a touch late, if it jumped
    straight away from a car right beside it."""

    def __init__(self):
        self.frame, self.speed, self.touch, self.last = None, None, {}, [-9, -9]

    def note(self, packet):
        frame = packet.match_info.frame_num
        if frame == self.frame or not packet.balls:
            return
        if self.frame is not None and frame < self.frame:  # (a new match: the count begins again)
            self.last = [-9, -9]
        ball = packet.balls[0].physics
        speed, ticks = (ball.velocity.x, ball.velocity.y, ball.velocity.z), 0 if self.frame is None else frame - self.frame
        touched = [False, False]
        players = [p for p in packet.players if p.team in (0, 1)]  # (nobody who only watches)
        for p in players:
            when = None if p.latest_touch is None else p.latest_touch.game_seconds
            touched[p.team] |= when is not None and self.touch.get(p.player_id, when) != when
            self.touch[p.player_id] = when
        if 0 < ticks < 60:
            jump = (speed[0] - self.speed[0], speed[1] - self.speed[1], speed[2] - self.speed[2] + 650.0 / 120)
            size = math.sqrt(jump[0] ** 2 + jump[1] ** 2 + jump[2] ** 2)
            for p in players:
                if touched[p.team]:
                    hit = ticks > 1 or size > 5
                elif ticks == 1 and size > 20 and not touched[1 - p.team]:
                    away = (ball.location.x - p.physics.location.x, ball.location.y - p.physics.location.y,
                            ball.location.z - p.physics.location.z)
                    far = math.sqrt(away[0] ** 2 + away[1] ** 2 + away[2] ** 2)
                    hit = far < 210 and jump[0] * away[0] + jump[1] * away[1] + jump[2] * away[2] > 0.5 * size * far
                else:
                    hit = False
                if hit and p.demolished_timeout <= 0 and frame > self.last[p.team] + 1:
                    self.last[p.team] = frame
        self.frame, self.speed = frame, speed

    def ago(self, frame):
        """For the blue and the orange car: how many ticks before "frame" it was, or -1 if it was not in the last two."""
        return [frame - last if 0 <= frame - last <= 1 else -1 for last in self.last]

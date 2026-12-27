"""Looking ahead: before every move the bot tries a number of plans out in a copy of the match, plays each on for about
half a second with its own brain in both cars, and takes the one that ends best. There are no hand-written moves.
While a move is being made it already looks for good plans for the next one ("prepare"); the decision itself then tries
the best of those again from what really happened.

The work is done in look_ahead.dll on several processor threads. The folder "ahead" next to this file holds it, the
brain, the arena's shape and settings.json. It needs a processor with AVX2 (nearly every PC since 2015). With AVX-512
it uses a smaller, faster copy of the brain for the lines it plays on, so it gets through more of them.
"""
import collections
import ctypes
import json
import os
import threading

import numpy as np

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ahead")
_F = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
_I = np.ctypeslib.ndpointer(dtype=np.int32, flags="C_CONTIGUOUS")
PADS, CAR = 34, 58


def _processor_is_new_enough():
    return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(40))  # 40 = AVX2


class LookAhead:
    def __init__(self, folder=FOLDER, **changes):
        if not _processor_is_new_enough():
            raise RuntimeError("this processor has no AVX2")
        with open(os.path.join(folder, "settings.json")) as f:
            self.settings = {**json.load(f), **changes}
        s = self.settings
        lib = self._lib = ctypes.CDLL(os.path.join(folder, "look_ahead.dll"))
        lib.fs_last_error.restype = ctypes.c_char_p
        lib.fs_init.argtypes = [ctypes.c_wchar_p]
        lib.fs_planner_create.restype = ctypes.c_void_p
        lib.fs_planner_create.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_float, ctypes.c_float, _F,
                                          ctypes.c_int, ctypes.c_uint64]
        lib.fs_planner_destroy.restype = None
        lib.fs_planner_destroy.argtypes = [ctypes.c_void_p]
        lib.fs_planner_put.argtypes = [ctypes.c_void_p, _F]
        lib.fs_planner_ahead.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.fs_planner_view.argtypes = [ctypes.c_void_p, ctypes.c_int, _F]
        lib.fs_planner_forget.argtypes = [ctypes.c_void_p]
        lib.fs_planner_plan2.argtypes = [ctypes.c_void_p, ctypes.c_int, _F, ctypes.c_uint64, _I, _F, _F]
        lib.fs_planner_ponder.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, _F, ctypes.c_uint64, _F]
        lib.fs_planner_stop.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.fs_planner_small.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        self._check(lib.fs_init(os.path.join(folder, "arena")))
        threads = s.get("threads") or max(2, min(6, (os.cpu_count() or 4) // 2 - 1))
        brains = [os.path.join(folder, x) for x in ("policy.bin", "critic.bin")]
        weights = np.array(s["weights"], dtype=np.float32)
        self._handle = lib.fs_planner_create(*brains, s["scale"], s["gamma"], weights, threads, 1)
        if not self._handle:
            raise RuntimeError(lib.fs_last_error().decode(errors="replace"))
        small = os.path.join(folder, "small.bin")
        self.small = os.path.isfile(small) and lib.fs_planner_small(self._handle, small) == 0  # (needs a recent processor)
        self._now = self._numbers(s)
        self._early = self._numbers({**s, **s["ahead_of_time"]}) if s.get("ahead_of_time") else None
        self._job, self._idle, self._wake = None, threading.Event(), threading.Event()
        self._idle.set()
        self.prepared = np.zeros(4, np.float32)
        if self._early is not None:
            threading.Thread(target=self._helper, daemon=True).start()
        self.state = np.zeros(lib.fs_planner_state_size(), dtype=np.float32)
        self.moves, self.values = np.zeros(300, np.int32), np.zeros(300, np.float32)
        self.info = np.zeros(4, np.float32)  # [ways of playing on that were finished, milliseconds, plan, lines]
        self.thoughts = 0

    def _check(self, result):
        if result != 0:
            raise RuntimeError(self._lib.fs_last_error().decode(errors="replace"))

    @staticmethod
    def _numbers(s):
        return np.array([s["tries"], s["rolled"], s["keep"], s["own"], s["deep"], s["often"], s["steps"], s["views"], s["temperature"],
                         s["budget_ms"], s.get("sift", 0), s.get("grow", 0)], dtype=np.float32)

    def _helper(self):
        while True:
            self._wake.wait()
            self._wake.clear()
            if self._job is None:
                return
            team, move, seed = self._job
            self._lib.fs_planner_ponder(self._handle, team, move, self._early, seed, self.prepared)
            self._idle.set()

    def prepare(self, team, move):
        """Start looking for plans for the decision after this one, in the background. Any other call here ends it."""
        if self._early is None:
            return
        self._settle()
        self._job = (int(team), int(move), self.thoughts + 1_000_000_007)
        self._idle.clear()
        self._wake.set()

    def _settle(self):
        if not self._idle.is_set():
            self._lib.fs_planner_stop(self._handle, 1)
            self._idle.wait()
            self._lib.fs_planner_stop(self._handle, 0)

    def put(self, state=None):
        self._settle()
        state = self.state if state is None else state
        self._check(self._lib.fs_planner_put(self._handle, state))
        self._check(self._lib.fs_planner_ahead(self._handle, 1))  # (works out what the wheels carry over from tick to tick)
        self._check(self._lib.fs_planner_put(self._handle, state))

    def play_on(self, ticks):
        """Play the situation on for some 1/120 s ticks with the buttons both cars are holding."""
        self._check(self._lib.fs_planner_ahead(self._handle, int(ticks)))

    def view(self, team):
        obs = np.zeros(98, np.float32)
        self._check(self._lib.fs_planner_view(self._handle, int(team), obs))
        return obs

    def think(self, team):
        """The move (0-89) to make in the situation now, for the blue (0) or orange (1) car."""
        self._settle()
        self.thoughts += 1
        move = self._lib.fs_planner_plan2(self._handle, int(team), self._now, self.thoughts, self.moves, self.values, self.info)
        if move < 0:
            raise RuntimeError(self._lib.fs_last_error().decode(errors="replace"))
        return move

    def forget(self):
        """The plan it had in mind no longer applies (a new round, or a move was missed)."""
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
    others = [(k, c) for k, c in game.cars.items() if c.team_num != me.team_num]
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
        self.total = collections.Counter()
        self.waiting = self.last = None

    def pressed(self, frame, buttons):
        """New buttons were sent, as the answer to the packet of this frame."""
        buttons = np.array(buttons, dtype=np.float32)
        if self.last is None or np.abs(buttons - self.last).max() > 0.02:
            self.waiting = (frame, buttons)
        self.last = buttons

    def note(self, frame, reported):
        """What the game says our buttons were in the frame before this packet."""
        if self.waiting is None:
            return
        reported = np.array(reported, dtype=np.float32)
        late = frame - self.waiting[0] - 1
        if late < 0 or late > 7:
            self.waiting = None
        elif np.abs(reported - self.waiting[1]).max() <= 0.02:
            self.waiting = None
            self.seen.append(late)
            self.total[late] += 1
            if len(self.seen) >= 9:
                self.frames = int(min(self.most, np.median(self.seen)))

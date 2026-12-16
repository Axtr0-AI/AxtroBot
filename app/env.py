"""Builds the practice environment. Shared by training, the viewer and the in-game bot."""
import numpy as np
from rlgym.rocket_league import common_values as cv
from rlgym.rocket_league.obs_builders import DefaultObs

import config

AIR_TIME_INDEX = 51  # position of "time since the jump ended" in the observation


class BotObs(DefaultObs):
    """What the bot 'sees' each decision: RLGym's standard observation with one fix.

    The simulator's "time since the jump ended" keeps counting for as long as the car is
    airborne, but it stops mattering after 1.25 s (the flip is gone) and the real game does
    not report it past that point. Capping it keeps training and the real game identical.
    """

    def _build_obs(self, agent, state, shared_info):
        obs = super()._build_obs(agent, state, shared_info)
        obs[AIR_TIME_INDEX] = min(obs[AIR_TIME_INDEX], cv.DOUBLEJUMP_MAX_DELAY)
        return obs


def build_obs_builder():
    """Must be identical in training and in the real game."""
    return BotObs(
        zero_padding=config.TEAM_SIZE,
        pos_coef=np.asarray([1 / cv.SIDE_WALL_X, 1 / cv.BACK_NET_Y, 1 / cv.CEILING_Z]),
        ang_coef=1 / np.pi,
        lin_vel_coef=1 / cv.CAR_MAX_SPEED,
        ang_vel_coef=1 / cv.CAR_MAX_ANG_VEL,
        boost_coef=1 / 100.0,
    )

"""Offline and LAN launcher for AxtroBot Freestyle."""
import os
import sys
from pathlib import Path
from time import monotonic, sleep
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # (this folder's files, not those of the other AxtroBot)

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import psutil
from rlbot import flat
from rlbot.config import load_match_config
from rlbot.managers import MatchManager
from bot import AGENT_ID, TrainedBot
from config import STEPS
from rlgym.rocket_league import common_values as cv

BASE = Path(__file__).resolve().parent
INSTALL = "https://github.com/RLBot/launcher/releases/latest"

def validate():
    for name in ("Epic", "Steam", "LAN"):
        match = load_match_config(BASE / (name + ".toml"))
        players = match.player_configurations
        car = players[-1]
        if car.team != 1 or car.variety.agent_id != AGENT_ID:
            raise ValueError("Orange bot setup is incomplete.")
        if not (Path(car.variety.root_dir) / car.variety.run_command.split()[0]).is_file():
            raise FileNotFoundError("Missing bundled Python. Extract the whole ZIP first.")
        if name == "LAN":
            if not (len(players)==1 and match.launcher==flat.Launcher.NoLaunch and
                    match.existing_match_behavior==flat.ExistingMatchBehavior.ContinueAndSpawn):
                raise ValueError("LAN settings changed. Please extract a fresh copy.")
        else:
            if not (len(players)==2 and players[0].team==0 and isinstance(players[0].variety,flat.Human)
                    and match.launcher==getattr(flat.Launcher,name)):
                raise ValueError("Offline match settings changed.")
    player = TrainedBot(AGENT_ID)
    player.player_id = 20
    player.team = 1
    player.field_info = flat.FieldInfo(boost_pads=[
        flat.BoostPad(location=flat.Vector3(*map(float,p)), is_full_boost=bool(p[2]>71))
        for p in cv.BOOST_LOCATIONS])
    player.match_config = load_match_config(BASE / "Epic.toml")
    player.initialize()
    for frame in range(10, 27):  # two moves and a bit: the second, its middle and the third are thought about
        command = player.get_output(flat.GamePacket(
            players=[flat.PlayerInfo(player_id=10+10*i, team=i, boost=33.0,
                        demolished_timeout=-1.0, dodge_timeout=-1.0,
                        physics=flat.Physics(location=flat.Vector3(0., (-4608.,4608.)[i],17.),
                                     rotation=flat.Rotator(0.,(1.570796,-1.570796)[i],0.)))
                     for i in (0,1)],
            boost_pads=[flat.BoostPadState(is_active=True) for _ in cv.BOOST_LOCATIONS],
            balls=[flat.BallInfo(physics=flat.Physics(location=flat.Vector3(0.,0.,93.15)))],
            match_info=flat.MatchInfo(match_phase=flat.MatchPhase.Kickoff, frame_num=frame)))
    if not isinstance(command, flat.ControllerState) or player.last_decision_frame!=26:
        raise RuntimeError("The bot failed its kickoff check.")
    if player.ahead is None:
        return "  Look-ahead: OFF on this PC. The bot still plays, but weaker."
    if player.failures or player.count["looked ahead"]!=2 or player.count["halves"]!=1:
        raise RuntimeError("The look-ahead failed its check.")
    speed = "full speed" if player.ahead.small else "on (fewer lines per move on this processor)"
    player.retire()
    return f"  Look-ahead: {speed}."

def game_open():
    return any((proc.info["name"] or "").lower()=="rocketleague.exe"
               for proc in psutil.process_iter(["name"], ad_value=""))

def main():
    print(f"\n  AxtroBot Freestyle    |    1 v 1    |    {STEPS:,} steps\n")
    look_ahead = validate()
    print("  Model and match files checked.")
    print(look_ahead)
    if "--check" in sys.argv:
        return 0
    print("""
  1   Play locally on Epic Games
  2   Play locally on Steam
  3   Add the bot to my existing LAN game (host only)
  Q   Quit

  RLBot v5 is required. See START HERE.txt before hosting.
  For local play, close Rocket League first.
""")
    mode = input("  Choose 1, 2, 3 or Q > ").strip()
    if mode not in ("1", "2", "3"):
        return 0
    lan=mode=="3"
    if lan and not game_open():
        print("Start Rocket League through RLBot, then host your LAN game first.")
        return 1
    if not lan and game_open():
        print("Close Rocket League, then run this launcher again.")
        return 1
    if lan:
        print("Use only in your own LAN game launched through RLBot. This updates the bot roster.")
        if input("Is your LAN match open and your friend connected? [y/N] ").strip().lower()!="y":
            return 0
    name = {"1":"Epic","2":"Steam","3":"LAN"}[mode]
    print("Requesting AxtroBot Freestyle on Orange. Leave this window open.")
    with MatchManager() as manager:
        try:
            manager.start_match(BASE / (name+".toml"), wait_for_start=False)
            deadline = monotonic() + 150
            while manager.packet is None or manager.packet.match_info.match_phase in (
                flat.MatchPhase.Inactive,flat.MatchPhase.Ended):
                if monotonic() > deadline:
                    print("No active match detected. Check RLBot v5 and the launcher in START HERE.txt.")
                    return 1
                sleep(.25)
            print("Match detected. Your opponent is on Orange. Press Ctrl+C to leave the launcher.")
            while manager.packet is not None and manager.packet.match_info.match_phase!=flat.MatchPhase.Ended:
                if not manager.rlbot_interface.is_connected:
                    break
                sleep(.5)
        except FileNotFoundError as exc:
            print("Install RLBot v5, open it once to finish setup, then try again.")
            print(INSTALL)
            print(exc)
            return 1
        except KeyboardInterrupt:
            print("\nLeaving the launcher. Close Rocket League when you finish.")
    return 0

if __name__=="__main__":
    sys.exit(main())

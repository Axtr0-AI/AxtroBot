# AxtroBot

AxtroBot is a 1v1 Rocket League bot that learned the game in simulation, over **37,650,934,208 training steps**.
Before every move it also **looks ahead**: it tries out a couple of dozen plans in its own copy of the match and
picks the one that ends best, 30 times a second.

There are two bots in the download. **AxtroBot** plays to win. **AxtroBot Freestyle** would rather score with a trick.

They play **offline matches only**, through [RLBot v5](https://github.com/RLBot/launcher/releases/latest).
They cannot be used in online matches.

## Download

**[Download AxtroBot for Windows](https://github.com/Axtr0-AI/AxtroBot/releases/latest/download/AxtroBot-Windows.zip)**

You can also use the green **Code** button and choose **Download ZIP**.

The ZIP includes the model and Python runtime. The bot runs on the processor, not the graphics card.
Playing matches leaves the model unchanged.

## What you need

- A 64-bit Windows PC. The look-ahead needs a processor with AVX2 (nearly every PC since 2015) and works best with 6 or
  more cores. Processors with AVX-512, such as AMD's Ryzen 7000 and 9000, let it try more plans per move. Without AVX2
  the bot still plays, but weaker
- Rocket League, installed through Epic Games or Steam
- RLBot v5. Install it with the Windows installer from
  [the RLBot launcher releases](https://github.com/RLBot/launcher/releases/latest) and open it once

## Play against it

1. Extract the **whole** zip to a short path, for example `C:\Games`. You get a folder called
   `AxtroBot-main`.
2. Close Rocket League if it is open.
3. Open the `AxtroBot-main` folder and double-click **Play AxtroBot.bat**.
4. Type `1` if you have the game on Epic Games or `2` for Steam, and press Enter.
5. Rocket League opens by itself. You are Blue, AxtroBot is Orange. It can take up to half a
   minute for the bot to show up.
6. Leave the black window open while you play, and close it when you are done.

Windows may ask you to confirm before it runs the file, because it came from the internet.

`START HERE.txt` has more detail, including how to host a LAN match so a friend can join your
game and play the bot.

## AxtroBot Freestyle

Double-click **Play AxtroBot Freestyle.bat** instead and do the rest the same way. This one goes for air dribbles, double
taps and flip resets instead of the safe goal. It has its own model, trained for **51,100,529,600 steps**, and looks ahead
like the regular one. The regular AxtroBot is the better of the two at winning.

## What's new

**28 December 2026: AxtroBot Freestyle.** A second bot that would rather score with a trick. See above.

**28 December 2026: a stronger AxtroBot.**

- **It watches for your car.** It now reckons with somebody who drives straight at it to demolish or bump it.
- **It tries unusual ideas.** Some of its plans are moves it would not think of by itself, and two more brains suggest plans too.
- **It can change its mind.** It checks its plan again halfway through a move, so it decides 30 times a second instead of 15.
- **It judges better** which situations end in a goal.

In 10 minutes of simulated play, with settings that imitate a slower PC, it beat the version of 27 December **55-3**.
That is the bot against an older version of itself, not against people. It has not been tested on many PCs yet.

**27 December 2026: its copy of the match fits the real game.** Four mistakes in how the bot followed the real game were
fixed: boost pad timers, the timing of its moves, wheel forces, and getting its jump back on landings and flip resets.
In simulated matches it beat the version of 22 December 83-41 in 40 minutes.

**22 December 2026: look-ahead.**

- **It looks ahead.** For each plan it plays the next half second forward in its own simulator, against several ways the
  other car could answer, and keeps the best one. While it is making one move it already thinks about the next.
- **A stronger brain**, trained almost twice as long as the version before.
- **No scripted moves.** The hand-written kickoff and defense tricks of the version before are gone. Everything it does
  now is its own play.

That version beat the one before it (19.09B steps) 43-2 in 8 minutes of simulated play on a fast PC, and 34-3 in
6 minutes with settings that imitate a slower PC.

These were short tests against one opponent. The bot has no verified human rank.

## Good to know

- The bot plays 1v1 in a standard arena, in an Octane.
- Aim for a steady 120 FPS or more. Stutters can affect kickoff timing.
- It keeps several processor cores busy during a match. If the game stutters, close other heavy programs.
- To see how well the look-ahead runs on your PC, start the bot and read the line that begins with `Look-ahead:`.
- The same ZIP works for Epic and Steam.

## What is in here

| Item | What it is |
|---|---|
| `Play AxtroBot.bat` | The file you double-click to play AxtroBot. |
| `Play AxtroBot Freestyle.bat` | The same for AxtroBot Freestyle. |
| `app` | AxtroBot: the playing code, trained model, look-ahead and match settings. |
| `app_freestyle` | The same for AxtroBot Freestyle. |
| `runtime` | A copy of Python 3.12 and the libraries the bot uses, so nothing has to be installed. |
| `START HERE.txt` | Longer instructions, including LAN play. |
| `Third-party notices.txt` | The licences of the bundled open-source software. |

## Built with

- [RLBot v5](https://github.com/RLBot), which lets bots play in the real game
- [RLGym](https://rlgym.org/), for reading the game the way the bot expects
- [RocketSim](https://github.com/ZealanL/RocketSim), the simulator the look-ahead thinks in
- Python 3.12, NumPy and psutil
- Public replays of high-level 1v1 matches (Kaggle's "High-Level Rocket League Replay Dataset"), which parts of the bots
  learned from. No replay is included here

AxtroBot is a fan project. It is not affiliated with or endorsed by Psyonix or Epic Games.

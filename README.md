# AxtroBot

AxtroBot is a 1v1 Rocket League bot trained in simulation. One player handles
kickoffs, open play, aerial carries and defense. This build combines five
open-play checkpoints through **19,087,923,104 training steps**.

It plays **offline matches only**, through [RLBot v5](https://github.com/RLBot/launcher/releases/latest).
It cannot be used in online matches.

## Download

**[Download AxtroBot for Windows](https://github.com/Axtr0-AI/AxtroBot/releases/latest/download/AxtroBot-Windows.zip)**

You can also use the green **Code** button and choose **Download ZIP**.

The ZIP includes the model and Python runtime. The bot runs on the CPU.
Playing matches leaves the model unchanged.

## What you need

- A 64-bit Windows PC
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

## What's new in 19.09B

- **Kickoffs**. On either diagonal, AxtroBot checks its angle as the speed flip
  ends and corrects its line if the opponent is rushing. From deeper starts,
  it checks again on landing and can slow down when the other player backs off.
- **Aerial defense**. AxtroBot turns toward goal earlier on wall attacks. On
  the way back, it accounts for its turning speed and the attacker's movement
  when deciding where to jump for a backboard rebound.
- **Goal-line defense**. AxtroBot can change how it challenges a low carry
  or saves a fast ground shot. When an attacker runs ahead of a rolling shot,
  it can hop and turn back toward the ball or dodge sideways.

Late kickoff fakes, fast double taps and bumps in front of goal can still beat
it. The bot has been tested in simulation. It has no verified human rank.

## Good to know

- The bot plays 1v1 in a standard arena, in an Octane.
- Aim for a steady 120 FPS or more. Stutters can affect kickoff timing.
- The bot chooses controls every eight physics ticks. The same ZIP works for Epic and Steam.
- The bot can wave dash on low landings. Sustained chain dashes remain a weakness.

## What is in here

| Item | What it is |
|---|---|
| `Play AxtroBot.bat` | The file you double-click. |
| `app` | The playing code, trained model and match settings. |
| `runtime` | A copy of Python 3.12 and the libraries the bot uses, so nothing has to be installed. |
| `START HERE.txt` | Longer instructions, including LAN play. |
| `Third-party notices.txt` | The licences of the bundled open-source software. |

## Built with

- [RLBot v5](https://github.com/RLBot), which lets bots play in the real game
- [RLGym](https://rlgym.org/), for reading the game the way the bot expects
- Python 3.12, NumPy and psutil

AxtroBot is a fan project. It is not affiliated with or endorsed by Psyonix or Epic Games.

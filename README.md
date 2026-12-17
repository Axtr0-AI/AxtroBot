# AxtroBot

AxtroBot is a 1v1 Rocket League bot trained in simulation. One player handles
kickoffs, open play, aerial carries and defense. This build combines five
open-play checkpoints through **14,082,788,816 training steps**.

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

## Good to know

- The bot plays 1v1 in a standard arena, in an Octane.
- Aim for a steady 120 FPS or more. Stutters can affect kickoff timing.
- The bot chooses controls every eight physics ticks. The same ZIP works for Epic and Steam.
- When the opponent waits, the bot takes a softer first touch from the three deeper
  kickoff positions. It keeps the previous approach against a rushing opponent.
- The bot times wave dashes on low landings and reads high backboard rebounds earlier.
  It still struggles with fast double taps. It can also hop over an attacker trying
  to demo it on a low shot, though the dodge can miss.

## What is in here

| Item | What it is |
|---|---|
| `Play AxtroBot.bat` | The file you double-click. |
| `app` | The bot: its playing code, its trained model and the match settings. |
| `runtime` | A copy of Python 3.12 and the libraries the bot uses, so nothing has to be installed. |
| `START HERE.txt` | Longer instructions, including LAN play. |
| `Third-party notices.txt` | The licences of the bundled open-source software. |

## Built with

- [RLBot v5](https://github.com/RLBot), which lets bots play in the real game
- [RLGym](https://rlgym.org/), for reading the game the way the bot expects
- Python 3.12, NumPy and psutil

AxtroBot is a fan project. It is not affiliated with or endorsed by Psyonix or Epic Games.

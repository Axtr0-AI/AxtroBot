# AxtroBot

A 1v1 Rocket League bot that learned the game from scratch by playing against itself, over
billions of steps of practice. Everything it knows, it worked out on its own.

It plays **offline matches only**, through [RLBot v5](https://github.com/RLBot/launcher/releases/latest).
It cannot be used in online matches.

## Download and play

**[Download AxtroBot-Windows.zip](https://github.com/Axtr0-AI/AxtroBot/raw/main/AxtroBot-Windows.zip)** (about 33 MB)

The same file is in the file list at the top of this page: click `AxtroBot-Windows.zip`, then
the download button. It is also on the [Releases page](https://github.com/Axtr0-AI/AxtroBot/releases).

The zip has everything the bot needs. You do not need Python, a graphics card or anything else.
It is a fixed version of the bot; newer versions replace it as they are posted.

### What you need

- A 64-bit Windows PC
- Rocket League, installed through Epic Games or Steam
- RLBot v5: install it with the Windows installer from
  [the RLBot launcher releases](https://github.com/RLBot/launcher/releases/latest) and open it once

### Play against it

1. Extract the **whole** zip to a short path, for example `C:\Games\AxtroBot`.
2. Close Rocket League if it is open.
3. Double-click **Play AxtroBot.bat**.
4. Type `1` if you have the game on Epic Games or `2` for Steam, and press Enter.
5. Rocket League opens by itself. You are Blue, AxtroBot is Orange. It can take up to half a
   minute for the bot to show up.
6. Leave the black window open while you play, and close it when you are done.

Windows may ask you to confirm before it runs the file, because it came from the internet.

`START HERE.txt` inside the zip has more detail, including how to host a LAN match so a friend
can join your game and play the bot.

### Good to know

- The bot plays 1v1 in a standard arena, in an Octane.
- Aim for a steady 120 FPS or more; the bot plays worse if the game stutters.

## What is in this repository

- `AxtroBot-Windows.zip` is the download: the bot, its trained model and everything it needs to run.
- [`player/`](player) shows the code inside that zip: the launcher and the bot that plays in the
  real game. On its own it is not enough to play; use the zip.

## Built with

- [RLBot v5](https://github.com/RLBot), which lets bots play in the real game
- [RLGym](https://rlgym.org/), for reading the game the way the bot expects
- The download also includes Python 3.12, NumPy and psutil. Their licences are listed in
  `Third-party notices.txt` inside the zip.

AxtroBot is a fan project. It is not affiliated with or endorsed by Psyonix or Epic Games.

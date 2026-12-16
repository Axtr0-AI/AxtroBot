# The player

This is the code inside `AxtroBot-Windows.zip`: the launcher and the bot that plays in the
real game.

Two parts of the zip are not stored here:

- `runtime/` - a copy of Python 3.12 with NumPy, RLBot, RLGym and psutil, so nothing has to be
  installed
- `app/AxtroBot.npz` - the trained model

To play, download `AxtroBot-Windows.zip` from the top of this repository or from the
[Releases page](https://github.com/Axtr0-AI/AxtroBot/releases) instead of this folder.

| File | What it does |
|---|---|
| `Play AxtroBot.bat` | Starts the launcher. |
| `app/play.py` | The launcher: checks the model, then starts an offline match through RLBot v5 or adds the bot to a LAN game you are hosting. |
| `app/bot.py` | The bot. Turns what the game reports into the same view the bot trained on, and presses buttons 15 times a second. |
| `app/policy.py` | Runs the trained model with NumPy only. |
| `app/env.py`, `app/config.py` | The observation layout and settings, matching training. |
| `app/*.toml` | Match and bot settings for Epic Games, Steam and LAN. |

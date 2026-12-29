# Bills Bot

Commands: `/add`, `/income`, `/balance`, `/summary`, `/undo`. Replies are visible only to you.

## Setup
1. Create a **private** GitHub repo and upload these files, keeping the `data` folder.
2. Create the bot in the Discord Developer Portal, copy its token, and invite it with the
   `bot` and `applications.commands` scopes.
3. In Discord, turn on Settings > Advanced > Developer Mode. Right-click your server to copy
   its ID, and each allowed person to copy their user ID.
4. Create a GitHub fine-grained token limited to this repo, with **Contents: Read and write**.
5. Copy `.env.example` to `.env` and fill it in. Never upload `.env`.
6. Run (Python 3.9+):

       pip install -r requirements.txt
       python bot.py

The bot is online only while this is running.

## Imported data
Your sheet had monthly totals only, so imported entries are dated the 1st of each month.
The first November is assumed to be 2025. Check this before relying on monthly summaries.

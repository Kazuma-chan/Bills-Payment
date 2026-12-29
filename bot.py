import asyncio
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import discord
from discord import app_commands
from dotenv import load_dotenv

import storage

load_dotenv()
PH = timezone(timedelta(hours=8))
ALLOWED = {int(x) for x in os.getenv("ALLOWED_USER_IDS", "").split(",") if x.strip()}
CATEGORIES = ["Grocery", "Bills (Mama)", "Bills (Papa)", "Shopee",
              "Aeron (Allowance)", "Cash Given", "Others"]
CHOICES = [app_commands.Choice(name=c, value=c) for c in CATEGORIES]
Amount = app_commands.Range[float, 0.01, 10_000_000.0]
lock = asyncio.Lock()


def peso(value):
    return f"-₱{-value:,.2f}" if value < 0 else f"₱{value:,.2f}"


class Tree(app_commands.CommandTree):
    async def interaction_check(self, interaction):
        if interaction.user.id in ALLOWED:
            return True
        await interaction.response.send_message("You're not allowed to use this bot.", ephemeral=True)
        return False


class BillsBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = Tree(self)

    async def setup_hook(self):
        guild = discord.Object(id=int(os.environ["GUILD_ID"]))
        self.tree.copy_global_to(guild=guild)
        await self.tree.sync(guild=guild)


bot = BillsBot()


async def reply(interaction, work):
    """Run a ledger task off the event loop, one at a time, and send the result privately."""
    await interaction.response.defer(ephemeral=True)
    try:
        async with lock:
            text = await asyncio.to_thread(work)
    except Exception as error:
        print(repr(error))
        text = "Something went wrong. Check /summary before trying again, and see the bot's log."
    await interaction.followup.send(text, ephemeral=True)


def record(kind, category, amount, note):
    def work():
        rows, sha = storage.load()
        value = Decimal(str(amount)).quantize(Decimal("0.01"))
        rows.append({"date": datetime.now(PH).date().isoformat(), "type": kind,
                     "category": category, "amount": str(value), "note": note})
        storage.save(rows, sha, f"Add {kind}: {category}")
        return f"Saved {category} {peso(value)}\nBalance: **{peso(storage.balance(rows))}**"
    return work


@bot.tree.command(description="Add an expense")
@app_commands.choices(category=CHOICES)
async def add(interaction: discord.Interaction, category: str, amount: Amount, note: str = ""):
    await reply(interaction, record("expense", category, amount, note))


@bot.tree.command(description="Add a cut-off or other income")
async def income(interaction: discord.Interaction, amount: Amount, note: str = "Cut off"):
    await reply(interaction, record("income", "Cut off", amount, note))


@bot.tree.command(description="Show the running balance")
async def balance(interaction: discord.Interaction):
    await reply(interaction, lambda: f"Balance: **{peso(storage.balance(storage.load()[0]))}**")


@bot.tree.command(description="Monthly summary (month as YYYY-MM)")
async def summary(interaction: discord.Interaction, month: str = ""):
    def work():
        wanted = month or datetime.now(PH).strftime("%Y-%m")
        try:
            datetime.strptime(wanted, "%Y-%m")
        except ValueError:
            return "Write the month as YYYY-MM, for example 2026-12."
        rows = storage.load()[0]
        totals, earned = defaultdict(Decimal), Decimal(0)
        for r in rows:
            if r["date"].startswith(wanted):
                if r["type"] == "income":
                    earned += Decimal(r["amount"])
                else:
                    totals[r["category"]] += Decimal(r["amount"])
        lines = [f"**{wanted}**", f"Income: {peso(earned)}"]
        lines += [f"• {name}: {peso(total)}" for name, total in totals.items()]
        lines += [f"Spent: {peso(sum(totals.values(), Decimal(0)))}",
                  f"Balance at month end: **{peso(storage.balance(rows, wanted))}**"]
        return "\n".join(lines)
    await reply(interaction, work)


@bot.tree.command(description="Remove the last entry")
async def undo(interaction: discord.Interaction):
    def work():
        rows, sha = storage.load()
        if not rows:
            return "Nothing to remove."
        last = rows.pop()
        storage.save(rows, sha, "Undo last entry")
        return (f"Removed {last['date']} {last['category']} {peso(Decimal(last['amount']))}\n"
                f"Balance: **{peso(storage.balance(rows))}**")
    await reply(interaction, work)


if __name__ == "__main__":
    if not ALLOWED:
        raise SystemExit("Set ALLOWED_USER_IDS in .env first.")
    bot.run(os.environ["DISCORD_TOKEN"])

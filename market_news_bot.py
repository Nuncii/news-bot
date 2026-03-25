import discord
from discord.ext import tasks, commands
import requests
import json
import os
from datetime import datetime
import yfinance as yf
import asyncio

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ========================= CONFIG =========================
FINNHUB_KEY = os.getenv("FINNHUB_KEY", "d70vibhr01ql6rg0q8l0d70vibhr01ql6rg0q8lg")
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "MTQ4NTgyNzE3MTIzMzgyNDg0OA.GYSPJf.HQfwzzYidVetSqzYl8wEzDLHXaXZRpF6-06TCs")

DATA_FILE = "bot_data.json"

DEFAULT_KEYWORDS = [
    "fed", "fomc", "cpi", "inflation", "rate cut", "rate hike", "powell",
    "earnings", "beat", "miss", "guidance", "recession", "gdp", "nfp",
    "oil", "crude", "geopolitical", "tariff", "war", "trump", "ecb", "boe"
]

FUTURES = {
    "S&P 500": "ES=F", "Nasdaq": "NQ=F", "Dow": "YM=F",
    "Crude Oil": "CL=F", "Gold": "GC=F", "Silver": "SI=F", "Bitcoin": "BTC=F"
}

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {"news_channel": None, "last_id": 0, "keywords": DEFAULT_KEYWORDS}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

data = load_data()

@tasks.loop(minutes=2)
async def news_poster():
    if not data["news_channel"]:
        return
    channel = bot.get_channel(data["news_channel"])
    if not channel:
        print("⚠️ News channel not found!")
        return

    print(f"🔍 Checking for new market news at {datetime.now().strftime('%H:%M:%S')} UTC")
    try:
        url = f"https://finnhub.io/api/v1/news?category=general&minId={data['last_id']}&token={FINNHUB_KEY}"
        resp = requests.get(url, timeout=15)
        news_list = resp.json()

        if not isinstance(news_list, list) or not news_list:
            print("✅ No new news found")
            return

        new_max_id = data["last_id"]
        posted_count = 0

        for item in news_list:
            news_id = item.get("id", 0)
            headline = item.get("headline", "").lower()
            summary = item.get("summary", "").lower()

            if any(kw in headline or kw in summary for kw in data["keywords"]):
                embed = discord.Embed(
                    title=item.get("headline", "Market News")[:256],
                    url=item.get("url"),
                    description=item.get("summary", "No summary available")[:4096],
                    color=0x00ff00,
                    timestamp=datetime.fromtimestamp(item.get("datetime", 0))
                )
                embed.add_field(name="Source", value=item.get("source", "Unknown"), inline=True)
                if item.get("image"):
                    embed.set_thumbnail(url=item["image"])

                await channel.send(embed=embed)
                posted_count += 1

            if news_id > new_max_id:
                new_max_id = news_id

        if new_max_id > data["last_id"]:
            data["last_id"] = new_max_id
            save_data(data)

        print(f"✅ Posted {posted_count} market-moving news items")

    except Exception as e:
        print(f"❌ News check error: {e}")

@bot.tree.command(name="set_news_channel", description="Set the channel for auto market news (Admin only)")
@commands.has_permissions(administrator=True)
async def set_news_channel(interaction: discord.Interaction, channel: discord.TextChannel):
    data["news_channel"] = channel.id
    save_data(data)
    await interaction.response.send_message(f"✅ Auto news will now post in {channel.mention}", ephemeral=True)

@bot.tree.command(name="news", description="Manually check and post latest market news now")
async def manual_news(interaction: discord.Interaction):
    await interaction.response.send_message("🔍 Checking for new news right now...", ephemeral=True)
    await news_poster()
    await interaction.followup.send("✅ Manual news check completed!", ephemeral=True)

@bot.tree.command(name="futures", description="Live major futures prices")
async def futures(interaction: discord.Interaction):
    await interaction.response.defer()
    embed = discord.Embed(title="🚀 Live Futures Market", color=0x00ff00, timestamp=datetime.now())
    for name, symbol in FUTURES.items():
        try:
            ticker = yf.Ticker(symbol)
            price = ticker.history(period="1d")["Close"].iloc[-1]
            change = ticker.info.get("regularMarketChangePercent", 0)
            embed.add_field(name=name, value=f"`{price:,.2f}` ({change:+.2f}%)", inline=True)
        except:
            embed.add_field(name=name, value="N/A", inline=True)
    await interaction.followup.send(embed=embed)

@bot.tree.command(name="status", description="Show bot status")
async def status(interaction: discord.Interaction):
    channel = bot.get_channel(data["news_channel"])
    await interaction.response.send_message(
        f"**Market News Bot Status**\n"
        f"📡 Online: ✅\n"
        f"📰 News channel: {channel.mention if channel else 'Not set'}\n"
        f"🔑 Keywords: {len(data['keywords'])}\n"
        f"⏰ Checking every 2 minutes\n"
        f"🔄 Auto-posting: {'✅ ON' if data['news_channel'] else '❌ OFF'}",
        ephemeral=True
    )

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"✅ {bot.user} is online and watching the markets!")
    print(f"📢 News channel set to ID: {data['news_channel']}")
    # Start the news task
    if not news_poster.is_running():
        news_poster.start()

bot.run(DISCORD_TOKEN)
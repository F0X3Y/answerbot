import os
import sys
import json
import random
import sqlite3
import asyncio
import atexit
import aiohttp
import requests
from pathlib import Path
from datetime import datetime

import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / "codes.env")

TOKEN = os.getenv("TOKEN")
STATUS_WEBHOOK = os.getenv("STATUS_WEBHOOK")
FACT_WEBHOOK = os.getenv("FACT_WEBHOOK")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
SUPERUSER_ID = int(os.getenv("SUPERUSER_ID", "853970883960635392"))
FFMPEG_PATH = os.getenv("FFMPEG_PATH", r"C:\ffmpeg\bin\ffmpeg.exe")
DB_PATH = BASE_DIR / "bot.db"

# -------------------------
# CONNECTION
# -------------------------

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS guild_config (
        guild_id INTEGER PRIMARY KEY,
        radio_settings TEXT,
        staff_roles TEXT,
        status_channel_settings TEXT,
        log_settings TEXT,
        passphrase_settings TEXT,
        command_settings TEXT,
        response_settings TEXT
    )
    """
)
conn.commit()


# -------------------------
# DEFAULT CONFIG
# -------------------------

def default_config():
    return {
        "radioSettings": {
            "radioChannels": {"Radio 1": "https://icast.connectmedia.hu/5201/live.mp3"},
            "defaultRadioChannelID": None,
        },
        "staffRoles": [],
        "statusChannelSettings": {"feature": False, "statusChannelID": None},
        "logSettings": {
            "feature": False,
            "logChannel": None,
            "logTypes": {
                "joinLeave": False,
                "messageDelete": False,
                "messageEdit": False,
                "voiceStateUpdate": False,
            },
        },
        "passPhraseSettings": {"feature": False, "passPhrase": ""},
        "commandSettings": {
            "sayCommand": {"feature": True, "modonly": False},
            "csayCommand": {"feature": True, "modonly": True},
            "funfactCommand": {"feature": True, "modonly": True},
            "infoCommand": {"feature": True, "modonly": False},
            "ping": {"feature": True, "modonly": False},
            "wordletCommand": {"feature": True, "modonly": False},
        },
        "responseSettings": {"feature": True, "responses": {}},
    }


# -------------------------
# INSERT / UPDATE (UPSERT)
# -------------------------

def save_guild_config(guild_id: int, config: dict):
    cursor.execute(
        """
        INSERT INTO guild_config (
            guild_id, radio_settings, staff_roles, status_channel_settings,
            log_settings, passphrase_settings, command_settings, response_settings
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(guild_id) DO UPDATE SET
            radio_settings=excluded.radio_settings,
            staff_roles=excluded.staff_roles,
            status_channel_settings=excluded.status_channel_settings,
            log_settings=excluded.log_settings,
            passphrase_settings=excluded.passphrase_settings,
            command_settings=excluded.command_settings,
            response_settings=excluded.response_settings
        """,
        (
            guild_id,
            json.dumps(config.get("radioSettings", {})),
            json.dumps(config.get("staffRoles", [])),
            json.dumps(config.get("statusChannelSettings", {})),
            json.dumps(config.get("logSettings", {})),
            json.dumps(config.get("passPhraseSettings", {})),
            json.dumps(config.get("commandSettings", {})),
            json.dumps(config.get("responseSettings", {})),
        ),
    )
    conn.commit()


# -------------------------
# GET CONFIG
# -------------------------

def get_guild_config(guild_id: int):
    cursor.execute("SELECT * FROM guild_config WHERE guild_id = ?", (guild_id,))
    row = cursor.fetchone()
    if not row:
        config = default_config()
        save_guild_config(guild_id, config)
        return config

    return {
        "guild_id": row[0],
        "radioSettings": json.loads(row[1]),
        "staffRoles": json.loads(row[2]),
        "statusChannelSettings": json.loads(row[3]),
        "logSettings": json.loads(row[4]),
        "passPhraseSettings": json.loads(row[5]),
        "commandSettings": json.loads(row[6]),
        "responseSettings": json.loads(row[7]),
    }


def ensure_guild_config(guild_id: int):
    return get_guild_config(guild_id)


# -------------------------
# DELETE GUILD
# -------------------------

def delete_guild_config(guild_id: int):
    cursor.execute("DELETE FROM guild_config WHERE guild_id = ?", (guild_id,))
    conn.commit()


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

voice_clients = {}
wordle_sessions = {}

with open(BASE_DIR / "valid-words.txt", "r", encoding="utf-8") as handle:
    validW = [line.strip().lower() for line in handle]

with open(BASE_DIR / "5-letter-words.txt", "r", encoding="utf-8") as handle:
    possibleW = [line.strip().lower() for line in handle]

# Fun Facts pictures
pictures = {
    "1": "https://images.stockcake.com/public/8/7/8/878e25d9-4adf-4a1e-88cd-7896c7513265_large/pixelated-paradise-sunset-stockcake.jpg",
    "2": "https://images3.alphacoders.com/921/921277.jpg",
    "3": "https://img.itch.zone/aW1nLzE0MTQ4MDkxLnBuZw==/original/47F2s0.png",
}

WordleMD = "🎮 WORDLE TRAINING \n\n"


def goodbye():
    try:
        if STATUS_WEBHOOK:
            requests.post(STATUS_WEBHOOK, json={"content": "Response Bot is going offline."}, timeout=5)
    except Exception as exc:
        print(f"Failed to send shutdown message: {exc}")


atexit.register(goodbye)


# vowel (long to short)
def rsz(text: str) -> str:
    table = str.maketrans({
        "á": "a",
        "é": "e",
        "ó": "o",
        "ö": "o",
        "ő": "o",
        "í": "i",
        "ű": "u",
        "ü": "u",
    })
    return text.translate(table)


# word meaning get
async def get_meaning(word):
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}") as response:
                if response.status != 200:
                    return "No definition found."
                data = await response.json()
                return data[0]["meanings"][0]["definitions"][0]["definition"]
    except Exception as exc:
        print(exc)
        return "No definition found."


# wordlet guess format
def format_guess(guess: str) -> str:
    letters = list(guess.upper())
    return "  " + "    ".join(letters)


# wordlet edit
def check_word(guess, target):
    result = ["⬛"] * 5
    target_list = list(target)
    for i in range(5):
        if guess[i] == target[i]:
            result[i] = "🟩"
            target_list[i] = None
    for i in range(5):
        if result[i] == "🟩":
            continue
        if guess[i] in target_list:
            result[i] = "🟨"
            target_list[target_list.index(guess[i])] = None
    return "".join(result)


# temp message
async def temp_msg(channel, text: str, delay: int = 3):
    msg = await channel.send(text)
    if delay != 0:
        await asyncio.sleep(delay)
        await msg.delete()


# get random fact
async def get_fact():
    async with aiohttp.ClientSession() as session:
        async with session.get("https://uselessfacts.jsph.pl/random.json?language=en") as response:
            return await response.json()


# serpapi image
async def img(query):
    if not SERPAPI_KEY:
        return ""
    async with aiohttp.ClientSession() as session:
        async with session.get("https://serpapi.com/search", params={"q": query, "tbm": "isch", "api_key": SERPAPI_KEY}) as response:
            if response.status != 200:
                return ""
            data = await response.json()
            images = data.get("images_results", [])
            return random.choice(images)["original"] if images else ""


# send fact
async def send_fact(send_image: bool):
    fact = await get_fact()
    image = ""
    if send_image:
        image = await img(fact["text"])

    data = {
        "username": "Fun Facts",
        "embeds": [
            {
                "title": "Today's useless fact:",
                "description": fact["text"],
                "color": 16569437,
                "image": {"url": image},
                "thumbnail": {"url": random.choice(list(pictures.values()))},
                "fields": [{"name": "**Source**", "value": f"[link]({fact['source_url']})"}],
            }
        ],
    }

    if FACT_WEBHOOK:
        async with aiohttp.ClientSession() as session:
            await session.post(FACT_WEBHOOK, json=data)


# -------------------------
# CHANGELOG & STARTUP MESSAGE
# -------------------------

async def send_log(guild_id: int, log_message: str):
    config = get_guild_config(guild_id)
    if not config.get("logSettings", {}).get("feature", False):
        return
    channel_id = config.get("logSettings", {}).get("logChannel")
    if not channel_id:
        return
    channel = bot.get_channel(channel_id)
    if channel is not None:
        await channel.send(log_message)
    print("Log:", log_message)

#feature checks
def user_has_staff_role(user, guild_id: int) -> bool:
    config = get_guild_config(guild_id)
    staff_ids = set(config.get("staffRoles", []))
    return any(role.id in staff_ids for role in user.roles)


def command_enabled(guild_id: int, command_name: str) -> bool:
    config = get_guild_config(guild_id)
    return bool(config.get("commandSettings", {}).get(command_name, {}).get("feature", True))


def command_mod_only(guild_id: int, command_name: str) -> bool:
    config = get_guild_config(guild_id)
    return bool(config.get("commandSettings", {}).get(command_name, {}).get("modonly", False))


def create_audio_source(stream_url: str):
    return discord.FFmpegPCMAudio(
        stream_url,
        executable=FFMPEG_PATH,
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
        options="-vn",
    )


async def ensure_connected(target_channel: discord.VoiceChannel):
    guild_obj = target_channel.guild
    current_vc = guild_obj.voice_client
    if current_vc is None or not current_vc.is_connected():
        voice_client = await target_channel.connect(reconnect=True)
    else:
        voice_client = current_vc
        if current_vc.channel.id != target_channel.id:
            await current_vc.move_to(target_channel)
    voice_clients[guild_obj.id] = voice_client
    return voice_client


async def start_stream(guild_id: int, vc: discord.VoiceClient, stream_url: str):
    if vc.is_playing():
        vc.stop()
    vc.play(create_audio_source(stream_url))
    voice_clients[guild_id] = vc


async def join_default_voice_channel(guild_id: int):
    config = get_guild_config(guild_id)
    target_channel_id = config.get("radioSettings", {}).get("defaultRadioChannelID")
    if not target_channel_id:
        return None

    guild = bot.get_guild(guild_id)
    if guild is None:
        return None

    target_channel = guild.get_channel(target_channel_id)
    if not isinstance(target_channel, discord.VoiceChannel):
        return None

    return await ensure_connected(target_channel)


async def stop_radio(guild_id: int):
    vc = voice_clients.get(guild_id)
    if vc:
        if vc.is_playing():
            vc.stop()
        if vc.is_connected():
            await vc.disconnect()
    voice_clients.pop(guild_id, None)
    await join_default_voice_channel(guild_id)


async def send_startup_status_message():
    if not sys.stdin.isatty():
        return

    try:
        if send_activation != 1: return
        for guild in bot.guilds:
            config = get_guild_config(guild.id)
            status_settings = config.get("statusChannelSettings", {})
            if status_settings.get("feature", False) and status_settings.get("statusChannelID"):
                channel = bot.get_channel(status_settings["statusChannelID"])
                if channel is not None:
                    content = f"The bot is online.{chr(10)+chr(10)+changelog_text if changelog_text else ''}"
                    await channel.send(content)
    except EOFError:
        return

global changelog_text
global send_activation
global add_changelog

send_activation = int(input("Send activation? (1: True 0: False) "))
if send_activation == 1:
    
    changelog_text = ""
    add_changelog = int(input("Add changelog? (1: True 0: False) "))
    if add_changelog == 1:
        lines = []
        while True:
            line = input(f"{len(lines) + 1}.")
            if line == "endl":
                break
            lines.append(f"- {line}")
        changelog_text = "**Changelog:**\n>>> " + "\n".join(lines)


#### ON READY HEREEEEEEEEE
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="your server"))

    for guild in bot.guilds:
        ensure_guild_config(guild.id)
        try:
            await bot.tree.sync(guild=guild)
        except Exception as exc:
            print(f"Sync failed for guild {guild.id}: {exc}")

    try:
        await bot.tree.sync()
    except Exception as exc:
        print(f"Global sync failed: {exc}")

    if not daily_fact.is_running():
        daily_fact.start()

    for guild in bot.guilds:
        try:
            await join_default_voice_channel(guild.id)
        except Exception as exc:
            print(f"Default voice join failed for guild {guild.id}: {exc}")

    await send_startup_status_message()


@bot.event
async def on_guild_join(guild):
    ensure_guild_config(guild.id)


@bot.event
async def on_guild_remove(guild):
    delete_guild_config(guild.id)


# -------------------------
# LOGS
# -------------------------

# -- Join --
@bot.event
async def on_member_join(member):
    config = get_guild_config(member.guild.id)
    if config.get("logSettings", {}).get("logTypes", {}).get("joinLeave", False):
        await send_log(member.guild.id, f"➡️ **{member.mention}** joined the server.")


# -- Leave --
@bot.event
async def on_member_remove(member):
    config = get_guild_config(member.guild.id)
    if config.get("logSettings", {}).get("logTypes", {}).get("joinLeave", False):
        await send_log(member.guild.id, f"⬅️ **{member}** left the server.")


# -- Ban --
@bot.event
async def on_member_ban(guild, user):
    config = get_guild_config(guild.id)
    if config.get("logSettings", {}).get("logTypes", {}).get("joinLeave", False):
        await send_log(guild.id, f"📛 **{user}** was banned.")


# -- Voice logs --
@bot.event
async def on_voice_state_update(member, before, after):
    config = get_guild_config(member.guild.id)
    if not config.get("logSettings", {}).get("logTypes", {}).get("voiceStateUpdate", False):
        return
    if before.channel is None and after.channel is not None:
        await send_log(member.guild.id, f"🔊🔼 {member.mention} joined: {after.channel}")
    elif before.channel is not None and after.channel is None:
        await send_log(member.guild.id, f"🔊🔽 {member.mention} left: {before.channel}")
    elif before.channel != after.channel:
        await send_log(member.guild.id, f"⏩ **{member.mention}** moved channels: {before.channel} --> {after.channel}")
    if before.mute != after.mute:
        await send_log(member.guild.id, f"🔇 **{member.mention}** mute state change: {after.mute}")
    if before.deaf != after.deaf:
        await send_log(member.guild.id, f"🔇 **{member.mention}** deafen state change: {after.deaf}")


# -- Message delete --
@bot.event
async def on_message_delete(message):
    if not message.guild:
        return
    config = get_guild_config(message.guild.id)
    if not config.get("logSettings", {}).get("logTypes", {}).get("messageDelete", False):
        return
    attachments = "\n".join(a.url for a in message.attachments)
    await send_log(message.guild.id, f"🗑 Message deleted!\n👤 {message.author.mention}\n📌 #{message.channel.mention}\n💬 {message.content}\n📁 Files: \n{attachments if attachments else 'none'}")


# -- Message edit --
@bot.event
async def on_message_edit(before, after):
    if not before.guild or before.content == after.content:
        return
    config = get_guild_config(before.guild.id)
    if not config.get("logSettings", {}).get("logTypes", {}).get("messageEdit", False):
        return
    await send_log(before.guild.id, f"✏️ Message edited!\n👤 {before.author.mention}\n📌 {before.channel.mention}\n💬 **Old:** {before.content}\n💬 **New:** {after.content}")


# -------------------------
# COMMANDS
# -------------------------

# /funfact description
@app_commands.describe(send_image="Whether to try to send an image with the fact. (uses credits)")
# FUNFACT command
@bot.tree.command(name="funfact", description="Sends a fun fact to the current channel.")
async def funfact(interaction: discord.Interaction, send_image: bool = False):
    guild_id = interaction.guild_id
    if not guild_id:
        return
    if not command_enabled(guild_id, "funfactCommand"):
        await interaction.response.send_message("This command is disabled here.", ephemeral=True)
        return
    if command_mod_only(guild_id, "funfactCommand") and not user_has_staff_role(interaction.user, guild_id):
        await interaction.response.send_message("You need a configured staff role to use this command.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    await send_fact(send_image)
    await interaction.followup.send(f"Funfact sent {'with' if send_image else 'without'} picture.", ephemeral=True)


# info command
@bot.tree.command(name="info", description="Some information about this server.")
async def info(interaction: discord.Interaction):
    guild_id = interaction.guild_id
    if not guild_id or not command_enabled(guild_id, "infoCommand"):
        await interaction.response.send_message("This command is disabled here.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    embed = discord.Embed.from_dict({
        "author": {"icon_url": "https://i.ibb.co/h1y2c00s/1000072351.png", "name": "Skorpio48"},
        "title": "Informations about this server:",
        "description": "This is the class server for Class B of Vajda János Gimnázium, graduating in 2028.",
        "fields": [
            {"name": "**Why am I here?**", "value": "Everyone is welcome here.", "inline": False},
            {"name": "**What can I do here?**", "value": "**Anything!**\nthat's not against the rules.", "inline": False},
        ],
        "thumbnail": {"url": "https://i.ibb.co/XfVjX965/1000080951.jpg"},
        "image": {"url": "https://i.ibb.co/pjFd3LP7/1000055618.gif"},
        "footer": {"icon_url": "https://i.ibb.co/9kPkwm9n/1000080952.jpg", "text": "Oláh Kettes Család"},
        "color": 3700658,
    })
    await interaction.followup.send(embed=embed, ephemeral=True)


# PING command
@bot.tree.command(name="ping", description="Pingipong!")
async def ping(interaction: discord.Interaction):
    guild_id = interaction.guild_id
    if not guild_id or not command_enabled(guild_id, "ping"):
        await interaction.response.send_message("This command is disabled here.", ephemeral=True)
        return
    await interaction.response.send_message(f":ping_pong: Pong!\nMy latency: **{round(bot.latency * 1000)} ms**")


# /csay description
@app_commands.describe(text="Text to say with someone", name="Name of the user", pfp="The profile picture")
# CSAY command
@bot.tree.command(name="csay", description="Custom variation of the /say command.")
async def csay(interaction: discord.Interaction, text: str, name: str, pfp: str = "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTNt6o1HkBybDyHcmd3UlFVaqdW8q9MADWVtNvYeSYYOQ&s=10"):
    guild_id = interaction.guild_id
    if not guild_id or not command_enabled(guild_id, "csayCommand"):
        await interaction.response.send_message("This command is disabled here.", ephemeral=True)
        return
    if command_mod_only(guild_id, "csayCommand") and not user_has_staff_role(interaction.user, guild_id):
        await interaction.response.send_message("You need a configured staff role to use this command.", ephemeral=True)
        return
    if interaction.user.id != SUPERUSER_ID:
        await interaction.response.send_message("You can't use this command.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    channel = interaction.channel
    if channel is None:
        return
    webhooks = await channel.webhooks()
    webhook = discord.utils.get(webhooks, name="say-webhook")
    if webhook is None:
        webhook = await channel.create_webhook(name="say-webhook")
    await webhook.send(content=text, username=name, avatar_url=pfp)
    await webhook.delete()
    await interaction.followup.send(f"Sent in the name of **{name}**", ephemeral=True)


# /say description
@app_commands.describe(text="Text to say with someone", user="To say the text with", bot_fooler="Whether to set the name of the webhook as the user name or the display name.")
# SAY command
@bot.tree.command(name="say", description="Say something with someone!")
async def say(interaction: discord.Interaction, user: discord.Member, text: str, bot_fooler: bool = False):
    guild_id = interaction.guild_id
    if not guild_id or not command_enabled(guild_id, "sayCommand"):
        await interaction.response.send_message("This command is disabled here.", ephemeral=True)
        return
    if command_mod_only(guild_id, "sayCommand") and not user_has_staff_role(interaction.user, guild_id):
        await interaction.response.send_message("You need a configured staff role to use this command.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    channel = interaction.channel
    if channel is None:
        return
    webhooks = await channel.webhooks()
    webhook = discord.utils.get(webhooks, name="say-webhook")
    if webhook is None:
        webhook = await channel.create_webhook(name="say-webhook")
    fake_username = user.display_name if not bot_fooler else user.name
    await webhook.send(content=text, username=fake_username, avatar_url=user.display_avatar.url)
    await webhook.delete()
    await interaction.followup.send(f"Sent in the name of **{user.display_name}** ({fake_username})", ephemeral=True)


# /wordlet description
@app_commands.describe(include_word="Show the word as a spoiler if you want to have a peek.", show_hint="Shows a vowel and a consonant.")
# WORDLE command
@bot.tree.command(name="wordlet", description="Wordle Training")
async def wordlet(interaction: discord.Interaction, include_word: bool = False, show_hint: bool = False):
    guild_id = interaction.guild_id
    if not guild_id or not command_enabled(guild_id, "wordletCommand"):
        await interaction.response.send_message("This command is disabled here.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    user_id = interaction.user.id
    target = random.choice(possibleW).lower()
    vowel, consonant = "No vowel.", "No consonant."
    vowels = ["a", "á", "e", "é", "i", "í", "o", "ó", "ö", "ő", "u", "ú", "ü", "ű", "y"]
    for letter in target:
        if letter in vowels and vowel == "No vowel.":
            vowel = letter
        elif consonant == "No consonant.":
            consonant = letter
    extra = ""
    if show_hint:
        extra += f"\n\nA vowel: || {vowel} || \nA consonant: || {consonant} ||"
    if include_word:
        extra += f"\n\nThe word: || {target} ||"
    definition = f"\n\nSolution: **{target.upper()}**\n```yaml\n{await get_meaning(target)}```"
    grid = ["1.: ⬜⬜⬜⬜⬜", "2.: ⬜⬜⬜⬜⬜", "3.: ⬜⬜⬜⬜⬜", "4.: ⬜⬜⬜⬜⬜", "5.: ⬜⬜⬜⬜⬜", "6.: ⬜⬜⬜⬜⬜"]
    msg = await interaction.channel.send(WordleMD + "\n".join(grid) + extra)
    wordle_sessions[(guild_id, user_id)] = {"msg": msg, "target": target, "grid": grid, "try": 0, "done": False, "extra": extra, "definition": definition}
    await interaction.followup.send("""Start! Írj 5 betűs szót!.
> This is a wordle trainer!
> `stop` to stop the game.
> You have 6 guesses!""", ephemeral=True)

# JOIN command
@bot.tree.command(name="join", description="Make the bot join your current voice channel.")
async def join_command(interaction: discord.Interaction):
    if not interaction.guild:
        return
    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.response.send_message("Join a voice channel first.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    target_channel = interaction.user.voice.channel
    vc = await ensure_connected(target_channel)
    voice_clients[interaction.guild.id] = vc
    await interaction.followup.send(f"Joined **{target_channel.name}**.", ephemeral=True)


# /radio description
@app_commands.describe(channel_name="Optional radio station name from the configured list.", voice_channel="Optional voice channel to use for the radio.")
# RADIO command
@bot.tree.command(name="radio", description="Join a configured voice channel and play a radio stream.")
async def radio(interaction: discord.Interaction, channel_name: str = "", voice_channel: discord.VoiceChannel | None = None):
    if not interaction.guild:
        return
    guild_id = interaction.guild.id
    config = get_guild_config(guild_id)
    radio_channels = config.get("radioSettings", {}).get("radioChannels", {})
    if not radio_channels:
        await interaction.response.send_message("No radio channels are configured for this server.", ephemeral=True)
        return

    if voice_channel is not None:
        config["radioSettings"]["defaultRadioChannelID"] = voice_channel.id
        save_guild_config(guild_id, config)

    selected_name = channel_name or next(iter(radio_channels))
    if selected_name not in radio_channels:
        await interaction.response.send_message("That radio station is not configured.", ephemeral=True)
        return

    target_channel_id = config.get("radioSettings", {}).get("defaultRadioChannelID")
    target_channel = None
    if target_channel_id:
        target_channel = interaction.guild.get_channel(target_channel_id)
    if target_channel is None or not isinstance(target_channel, discord.VoiceChannel):
        await interaction.response.send_message("Please configure a default radio voice channel for this server.", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    vc = await ensure_connected(target_channel)
    await start_stream(guild_id, vc, radio_channels[selected_name])
    await interaction.followup.send(f"Playing radio station **{selected_name}** in **{target_channel.name}**.", ephemeral=True)


# STOP command
@bot.tree.command(name="stop", description="Stop the radio stream and return to the default voice channel.")
async def stop(interaction: discord.Interaction):
    if not interaction.guild:
        return
    guild_id = interaction.guild.id
    await interaction.response.defer(ephemeral=True)
    await stop_radio(guild_id)
    await interaction.followup.send("Radio stopped and the bot returned to the default voice channel if one is configured.", ephemeral=True)


@bot.command()
async def sync(ctx):
    if ctx.author.id == SUPERUSER_ID:
        await bot.tree.sync()
        await ctx.send("Commands synced!")


@tasks.loop(hours=1)
async def daily_fact():
    now = datetime.now()
    if now.hour != 12:
        return
    await send_fact(True)


@bot.event
async def on_message(msg):
    if msg.author.bot or not msg.guild:
        return
    content = rsz(msg.content.lower())
    guild_id = msg.guild.id
    user_id = msg.author.id
    session_key = (guild_id, user_id)

    if session_key in wordle_sessions:
        session = wordle_sessions[session_key]
        if session["done"]:
            return
        guess = msg.content.lower()
        if guess == "stop":
            try:
                await msg.delete()
            except Exception:
                pass
            del wordle_sessions[session_key]
            await session["msg"].edit(content=WordleMD + "\n".join(session["grid"]) + session["extra"] + f"\n\n# 🛑 Wordle stopped!{session['definition']}" )
            return
        if not (guess in validW or guess in possibleW):
            if len(guess) == 5:
                try:
                    await msg.delete()
                except Exception:
                    pass
            await temp_msg(msg.channel, "❌ Not a valid 5 letter word!")
            return
        try:
            await msg.delete()
        except Exception:
            pass
        target = session["target"]
        emoji = check_word(guess, target)
        guess_index = session["try"]
        session["grid"][guess_index] = f"{guess_index + 1}.: {emoji}\n> {format_guess(guess)}"
        session["try"] += 1
        await session["msg"].edit(content=WordleMD + "\n".join(session["grid"]) + session["extra"])
        if guess == target:
            session["done"] = True
            await session["msg"].edit(content=WordleMD + "\n".join(session["grid"]) + session["extra"] + f"\n\n# You won!\n({session['try']}/6){session['definition']}" )
            del wordle_sessions[session_key]
            return
        if session["try"] >= 6:
            session["done"] = True
            await session["msg"].edit(content=WordleMD + "\n".join(session["grid"]) + session["extra"] + f"\n\n# You lost!{session['definition']}" )
            await temp_msg(msg.channel, f"💀 You lost!{session['definition']}", 5)
            del wordle_sessions[session_key]
            return
        return

    config = get_guild_config(guild_id)
    response_settings = config.get("responseSettings", {})
    if response_settings.get("feature", True):
        responses = response_settings.get("responses", {})
        if content in responses:
            text = random.choice(responses[content])
            if "{user}" in text:
                text = text.replace("{user}", msg.author.mention)
            print(f"@{msg.author} used auto response.\n| Cause: {msg.content}\n| Response: {text}")
            await msg.channel.send(text)

    await bot.process_commands(msg)


if __name__ == "__main__":
    bot.run(TOKEN)

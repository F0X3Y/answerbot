import os
import sys
import json
import random
import sqlite3
import asyncio
import re
import aiohttp
import requests
from collections.abc import Awaitable, Callable
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict, deque
import discord
from discord.ext import commands
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"
if not ENV_PATH.exists():
    ENV_PATH = BASE_DIR / "old dc bot version" / "codes.env"
load_dotenv(ENV_PATH)

TOKEN = os.getenv("TOKEN")
STATUS_WEBHOOK = os.getenv("STATUS_WEBHOOK")
FACT_WEBHOOK = os.getenv("FACT_WEBHOOK")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
SUPERUSER_ID = int(os.getenv("SUPERUSER_ID", "853970883960635392"))
FFMPEG_PATH = os.getenv("FFMPEG_PATH", r"C:\ffmpeg\bin\ffmpeg.exe")
DB_PATH = BASE_DIR / "data" / "bot.db"

conn = sqlite3.connect(
    DB_PATH,
    check_same_thread=False
)
cursor = conn.cursor()
conn.commit()
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS word_counter (
        guild_id INTEGER PRIMARY KEY,

        word TEXT NOT NULL,
        message TEXT NOT NULL,

        case_sensitive INTEGER DEFAULT 0,
        regex INTEGER DEFAULT 0,

        count INTEGER DEFAULT 0
    )
    """
)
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
        response_settings TEXT,
        automod_settings TEXT,
        info_settings TEXT,
        feature_settings TEXT
    )
    """
)
guild_config_columns = {
    row[1] for row in cursor.execute("PRAGMA table_info(guild_config)")
}
if "info_settings" not in guild_config_columns:
    cursor.execute("ALTER TABLE guild_config ADD COLUMN info_settings TEXT")
if "feature_settings" not in guild_config_columns:
    cursor.execute("ALTER TABLE guild_config ADD COLUMN feature_settings TEXT")
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS reaction_roles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        guild_id INTEGER NOT NULL,
        channel_id INTEGER NOT NULL,
        message_id INTEGER NOT NULL,

        emoji TEXT NOT NULL,
        role_id INTEGER NOT NULL,

        UNIQUE(
            guild_id,
            message_id,
            emoji
        )
    )
    """
)
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS data_migrations (
        migration_key TEXT PRIMARY KEY
    )
    """
)
conn.commit()
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True
bot = commands.Bot(
    command_prefix="!",
    intents=intents
)
send_activation = 0
changelog_text = ""
if sys.stdin.isatty():
    try:
        send_activation = int(
            input("Send activation message? (1=True 0=False): ")
        )
        if send_activation == 1:
            add_changelog = int(input("Add changelog? (1=True 0=False): "))
            if add_changelog == 1:
                lines = []
                print("Write changelog lines. Type 'endl' to finish.")
                while True:
                    line = input(f"{len(lines) + 1}. ")
                    if line == "endl":
                        break
                    lines.append(f"- {line}")
                changelog_text = "**Changelog:**\n>>> " + "\n".join(lines)
    except Exception:
        send_activation = 0
voice_clients = {}
wordle_sessions = {}
reaction_role_cache = {}
spam_tracker = defaultdict(
    lambda:
    defaultdict(
        deque
    )
)
MESSAGE_LINK_REGEX = re.compile(
    r"https://discord.com/channels/(\d+)/(\d+)/(\d+)"
)

def default_config():

    return {

        "radioSettings": {

            "feature": True,

            "radioChannels": {
                "Radio 1":"https://icast.connectmedia.hu/5201/live.mp3",
                "Retro Radio":"https://stream.retroradio.hu/mid.mp3",
                "Petofi Radio":"https://mr-stream.mediaconnect.hu/4738/mr1.mp3"

                
            },

            "defaultRadioChannelID": None
        },


        "staffRoles": [],



        "statusChannelSettings": {

            "feature": False,

            "statusChannelID": None
        },



        "logSettings": {

            "feature": False,

            "logChannel": None,

            "logTypes": {

                "joinLeave": False,

                "messageDelete": False,

                "messageEdit": False,

                "voiceStateUpdate": False
            }
        },



        "passPhraseSettings": {

            "feature": False,

            "channelID": None,

            "passPhrase": "",

            "verifiedRoleID": None,

            "embedTitle":
                "Verification",

            "embedText":
                "Írd be a passphrase-t."
        },



        "commandSettings": {

            "sayCommand": {
                "feature": True,
                "modonly": False
            },

            "csayCommand": {
                "feature": True,
                "modonly": True
            },

            "funfactCommand": {
                "feature": True,
                "modonly": True
            },

            "infoCommand": {
                "feature": True,
                "modonly": False
            },

            "ping": {
                "feature": True,
                "modonly": False
            },

            "wordletCommand": {
                "feature": True,
                "modonly": False
            }
        },



        "responseSettings": {

            "feature": True,

            "responses": {}
        },

        "infoSettings": {
            "title": "Server information",
            "description": "Information about this server.",
            "color": 0x5865F2,
            "footerText": "",
            "footerIconURL": "",
            "authorName": "",
            "authorIconURL": "",
            "imageURL": "",
            "thumbnailURL": "",
            "field1Title": "Why am I here?",
            "field1Text": "Everyone is welcome here.",
            "field2Title": "What can I do here?",
            "field2Text": "Anything that's not against the rules.",
        },

        "featureSettings": {
            "wordCounter": True,
            "reactionRoles": True,
        },


        "autoModSettings": {

            "feature": False,

            "spamFeature": True,

            "spamCount": 5,

            "spamSeconds": 8,

            "timeoutMinutes": 10,

            "deleteMessage": True,

            "warnUser": True,

            "inviteLinks": True,

            "blockedWords": [],

            "exemptStaff": True
        }

    }
def save_guild_config(
    guild_id:int,
    config:dict
):

    cursor.execute(
        """

        INSERT INTO guild_config

        (

        guild_id,

        radio_settings,
        staff_roles,

        status_channel_settings,

        log_settings,

        passphrase_settings,

        command_settings,

        response_settings,

        automod_settings,

        info_settings,

        feature_settings

        )

        VALUES (?,?,?,?,?,?,?,?,?,?,?)


        ON CONFLICT(guild_id)

        DO UPDATE SET


        radio_settings=excluded.radio_settings,

        staff_roles=excluded.staff_roles,

        status_channel_settings=
        excluded.status_channel_settings,

        log_settings=
        excluded.log_settings,

        passphrase_settings=
        excluded.passphrase_settings,

        command_settings=
        excluded.command_settings,

        response_settings=
        excluded.response_settings,

        automod_settings=
        excluded.automod_settings,

        info_settings=
        excluded.info_settings,

        feature_settings=
        excluded.feature_settings

        """,

        (

            guild_id,

            json.dumps(
                config.get(
                    "radioSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "staffRoles",
                    []
                )
            ),

            json.dumps(
                config.get(
                    "statusChannelSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "logSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "passPhraseSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "commandSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "responseSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "autoModSettings",
                    {}
                )
            ),

            json.dumps(
                config.get(
                    "infoSettings",
                    default_config()["infoSettings"]
                )
            ),

            json.dumps(
                config.get(
                    "featureSettings",
                    default_config()["featureSettings"]
                )
            )

        )
    )


    conn.commit()
def get_word_counter(guild_id:int):

    cursor.execute(
        """
        SELECT
            word,
            message,
            case_sensitive,
            regex,
            count

        FROM word_counter

        WHERE guild_id=?
        """,
        (guild_id,)
    )


    row = cursor.fetchone()


    if not row:
        return None


    return {

        "word": row[0],

        "message": row[1],

        "caseSensitive": bool(row[2]),

        "regex": bool(row[3]),

        "count": row[4]
    }
def save_word_counter(
    guild_id:int,
    data:dict
):

    cursor.execute(
        """
        INSERT INTO word_counter

        (
            guild_id,
            word,
            message,
            case_sensitive,
            regex,
            count
        )

        VALUES (?,?,?,?,?,?)

        ON CONFLICT(guild_id)

        DO UPDATE SET

            word=excluded.word,

            message=excluded.message,

            case_sensitive=excluded.case_sensitive,

            regex=excluded.regex,

            count=excluded.count

        """,

        (

            guild_id,

            data["word"],

            data["message"],

            int(data["caseSensitive"]),

            int(data["regex"]),

            data.get("count",0)

        )
    )


    conn.commit()
def delete_word_counter(
    guild_id:int
):

    cursor.execute(
        """
        DELETE FROM word_counter

        WHERE guild_id=?

        """,

        (guild_id,)
    )


    conn.commit()
def get_guild_config(
    guild_id:int
):

    cursor.execute(
        """
        SELECT
            guild_id,
            radio_settings,
            staff_roles,
            status_channel_settings,
            log_settings,
            passphrase_settings,
            command_settings,
            response_settings,
            automod_settings,
            info_settings,
            feature_settings

        FROM guild_config

        WHERE guild_id=?

        """,

        (guild_id,)
    )


    row = cursor.fetchone()


    if not row:

        config = default_config()

        save_guild_config(
            guild_id,
            config
        )

        return config



    defaults = default_config()
    radio_settings = defaults["radioSettings"]
    radio_settings.update(json.loads(row[1] or "{}"))
    info_settings = defaults["infoSettings"]
    info_settings.update(json.loads(row[9] or "{}"))
    feature_settings = defaults["featureSettings"]
    feature_settings.update(json.loads(row[10] or "{}"))

    return {
        "guild_id": row[0],
        "radioSettings": radio_settings,
        "staffRoles": json.loads(row[2] or "[]"),
        "statusChannelSettings": json.loads(row[3] or "{}"),
        "logSettings": json.loads(row[4] or "{}"),
        "passPhraseSettings": json.loads(row[5] or "{}"),
        "commandSettings": json.loads(row[6] or "{}"),
        "responseSettings": json.loads(row[7] or "{}"),
        "autoModSettings": json.loads(row[8] or "{}"),
        "infoSettings": info_settings,
        "featureSettings": feature_settings,
    }


def import_legacy_responses():
    migration_key = "legacy_responses_from_bot2_data_json_v3"
    cursor.execute(
        "SELECT 1 FROM data_migrations WHERE migration_key=?",
        (migration_key,),
    )
    if cursor.fetchone():
        return

    legacy_path = BASE_DIR.parent / "bot2" / "data.json"
    if not legacy_path.exists():
        legacy_path = BASE_DIR / "old dc bot version" / "data.json"
        if not legacy_path.exists():
            return

    with legacy_path.open("r", encoding="utf-8") as legacy_file:
        legacy_guilds = json.load(legacy_file)

    unsafe_response_pattern = re.compile(
        r"\b(?:kys|keep yourself safe|kill yourself|end it|suicide|"
        r"retard\w*|autis\w*|fogyaték\w*|cig[aá]ny\w*|"
        r"buzi\w*|faggot\w*|nigg\w*|cotton picker|"
        r"porn|hentai|szex\w*|basz\w*|szop\w*|fasz\w*|"
        r"geci\w*|kurva\w*|hülye\w*|idiot\w*|stupid\w*|"
        r"no friends|no bitches|nincsenek barátaid|"
        r"szerezz barátokat|bántalmaz\w*|megöl\w*|"
        r"öld meg|veri|any[aá]d\w*|anyj\w*|goly[oó]i?\w*|"
        r"elvez\w*|berak\w*|lankad\w*|durran\w*|"
        r"unokates\w*|vizes[ií]t\w*|dick\w*|cock\w*|"
        r"penis\w*|sperm\w*|cum\w*|erika)\b|"
        r"falnak vágott|https?://\S*(?:pornhub|xvideos)\S*|"
        r"@(?:everyone|here)\b",
        re.IGNORECASE,
    )

    for guild_id_text, guild_data in legacy_guilds.items():
        legacy_settings = guild_data.get("responseSettings", {})
        legacy_responses = legacy_settings.get("responses", {})
        if not isinstance(legacy_responses, dict):
            continue

        imported_responses = {}
        for trigger, replies in legacy_responses.items():
            if not isinstance(trigger, str) or not isinstance(replies, list):
                continue
            safe_replies = [
                reply
                for reply in replies
                if isinstance(reply, str)
                and not unsafe_response_pattern.search(reply)
            ]
            if safe_replies:
                imported_responses[rsz(trigger.lower())] = safe_replies

        guild_id = int(guild_id_text)
        config = get_guild_config(guild_id)
        current_settings = config.get("responseSettings", {})
        current_responses = current_settings.get("responses", {})
        if not isinstance(current_responses, dict):
            current_responses = {}

        merged_responses = dict(imported_responses)
        for trigger, replies in current_responses.items():
            if not isinstance(trigger, str) or not isinstance(replies, list):
                continue
            safe_replies = [
                reply
                for reply in replies
                if isinstance(reply, str)
                and not unsafe_response_pattern.search(reply)
            ]
            if safe_replies:
                merged_responses[trigger] = safe_replies
        config["responseSettings"] = {
            "feature": current_settings.get(
                "feature",
                legacy_settings.get("feature", True),
            ),
            "responses": merged_responses,
        }
        save_guild_config(guild_id, config)

    cursor.execute(
        "INSERT OR IGNORE INTO data_migrations (migration_key) VALUES (?)",
        (migration_key,),
    )
    conn.commit()
def ensure_guild_config(
    guild_id:int
):

    return get_guild_config(
        guild_id
    )
async def send_startup_status_message():
    text = "✅ Response Bot is online."
    if send_activation == 1 and changelog_text:
        text += "\n\n" + changelog_text

    if send_activation == 1 and STATUS_WEBHOOK:
        async with aiohttp.ClientSession() as session:
            await session.post(STATUS_WEBHOOK, json={"content": text})

    for guild in bot.guilds:
        settings = get_guild_config(guild.id).get(
            "statusChannelSettings",
            {},
        )
        channel_id = settings.get("statusChannelID")
        if not settings.get("feature", False) or not channel_id:
            continue

        channel = guild.get_channel(int(channel_id))
        if channel is not None:
            await channel.send(text)
def rsz(text:str):

    return text.translate(
        str.maketrans(
            {
                "á":"a",
                "é":"e",
                "í":"i",
                "ó":"o",
                "ö":"o",
                "ő":"o",
                "ü":"u",
                "ű":"u"
            }
        )
    )
def user_has_staff_role(
    user,
    guild_id:int
):

    config = get_guild_config(
        guild_id
    )


    roles = set(
        config.get(
            "staffRoles",
            []
        )
    )


    return any(
        role.id in roles
        for role in user.roles
    )
def command_enabled(
    guild_id:int,
    command_name:str
):

    config = get_guild_config(
        guild_id
    )


    return bool(
        config
        .get("commandSettings", {})
        .get(command_name, {})
        .get(
            "feature",
            True
        )
    )

def command_mod_only(
    guild_id: int,
    command_name: str
) -> bool:
    config = get_guild_config(guild_id)
    return bool(
        config
        .get("commandSettings", {})
        .get(command_name, {})
        .get("modonly", False)
    )

def get_radios(guild_id:int):

    config = get_guild_config(
        guild_id
    )

    return config.get(
        "radioSettings",
        {}
    ).get(
        "radioChannels",
        {}
    )

async def get_meaning(word: str) -> str:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
            ) as response:
                if response.status != 200:
                    return "No definition found."
                data = await response.json()
                return data[0]["meanings"][0]["definitions"][0]["definition"]
    except Exception as exc:
        print(f"Failed to look up word definition: {exc}")
        return "No definition found."

def format_guess(guess: str) -> str:
    return "  " + "    ".join(guess.upper())

async def temp_msg(channel, text: str, delay: int = 3):
    message = await channel.send(text)
    if delay != 0:
        await asyncio.sleep(delay)
        await message.delete()

async def get_fact():
    async with aiohttp.ClientSession() as session:
        async with session.get(
            "https://uselessfacts.jsph.pl/random.json?language=en"
        ) as response:
            return await response.json()

async def img(query: str) -> str:
    if not SERPAPI_KEY:
        return ""
    async with aiohttp.ClientSession() as session:
        async with session.get(
            "https://serpapi.com/search",
            params={"q": query, "tbm": "isch", "api_key": SERPAPI_KEY},
        ) as response:
            if response.status != 200:
                return ""
            data = await response.json()
            images = data.get("images_results", [])
            return random.choice(images)["original"] if images else ""

PICTURES = {
    "1": "https://images.stockcake.com/public/8/7/8/878e25d9-4adf-4a1e-88cd-7896c7513265_large/pixelated-paradise-sunset-stockcake.jpg",
    "2": "https://images3.alphacoders.com/921/921277.jpg",
    "3": "https://img.itch.zone/aW1nLzE0MTQ4MDkxLnBuZw==/original/47F2s0.png",
}

async def send_fact(
    send_image: bool,
    target_sender: Callable[..., Awaitable[object]] | None = None,
):
    fact = await get_fact()
    image = await img(fact["text"]) if send_image else ""
    thumbnail = random.choice(list(PICTURES.values()))
    embed = discord.Embed(
        title="Today's useless fact:",
        description=fact["text"],
        color=16569437,
    )
    if image:
        embed.set_image(url=image)
    embed.set_thumbnail(url=thumbnail)
    embed.add_field(
        name="**Source**",
        value=f"[link]({fact['source_url']})",
    )

    if target_sender is not None:
        await target_sender(embed=embed)
        return

    payload = {
        "username": "Fun Facts",
        "embeds": [{
            "title": "Today's useless fact:",
            "description": fact["text"],
            "color": 16569437,
            "image": {"url": image},
            "thumbnail": {"url": thumbnail},
            "fields": [{
                "name": "**Source**",
                "value": f"[link]({fact['source_url']})",
            }],
        }],
    }
    if FACT_WEBHOOK:
        async with aiohttp.ClientSession() as session:
            await session.post(FACT_WEBHOOK, json=payload)

def create_audio_source(stream_url: str):
    return discord.FFmpegPCMAudio(
        stream_url,
        executable=FFMPEG_PATH,
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
        options="-vn",
    )

async def ensure_connected(target_channel: discord.VoiceChannel):
    guild = target_channel.guild
    voice_client = guild.voice_client
    if voice_client is None or not voice_client.is_connected():
        voice_client = await target_channel.connect(reconnect=True)
    elif voice_client.channel.id != target_channel.id:
        await voice_client.move_to(target_channel)
    voice_clients[guild.id] = voice_client
    return voice_client

async def start_stream(
    guild_id: int,
    voice_client: discord.VoiceClient,
    stream_url: str,
):
    if voice_client.is_playing():
        voice_client.stop()
    voice_client.play(create_audio_source(stream_url))
    voice_clients[guild_id] = voice_client

async def join_default_voice_channel(guild_id: int):
    config = get_guild_config(guild_id)
    radio_settings = config.get("radioSettings", {})
    if not radio_settings.get("feature", True):
        return None
    channel_id = radio_settings.get("defaultRadioChannelID")
    if not channel_id:
        return None
    guild = bot.get_guild(guild_id)
    if guild is None:
        return None
    channel = guild.get_channel(int(channel_id))
    if not isinstance(channel, discord.VoiceChannel):
        return None
    return await ensure_connected(channel)

async def stop_radio(guild_id: int):
    voice_client = voice_clients.get(guild_id)
    guild = bot.get_guild(guild_id)
    if voice_client is None and guild is not None:
        voice_client = guild.voice_client
    if voice_client is not None:
        if voice_client.is_playing():
            voice_client.stop()
        if voice_client.is_connected():
            await voice_client.disconnect()
    voice_clients.pop(guild_id, None)
    return await join_default_voice_channel(guild_id)

def parse_message_link(
    link:str
):

    result = MESSAGE_LINK_REGEX.match(
        link
    )


    if not result:
        return None


    return {

        "guild":
            int(result.group(1)),

        "channel":
            int(result.group(2)),

        "message":
            int(result.group(3))

    }
async def automod_check(
    message: discord.Message
):

    if not message.guild:
        return False


    if message.author.bot:
        return False



    config = get_guild_config(
        message.guild.id
    )


    settings = config.get(
        "autoModSettings",
        {}
    )



    if not settings.get(
        "feature",
        False
    ):

        return False




    # Staff bypass

    if settings.get(
        "exemptStaff",
        True
    ):

        if (
            message.author.guild_permissions.administrator
            or message.author.guild_permissions.manage_messages
            or user_has_staff_role(
                message.author,
                message.guild.id
            )
        ):

            return False




    content = message.content.lower()


    reason = None



    # -------------------------
    # BLOCKED WORDS
    # -------------------------


    for word in settings.get(
        "blockedWords",
        []
    ):

        if word.lower() in content:

            reason = "Blocked word"

            break





    # -------------------------
    # INVITE LINKS
    # -------------------------


    if (
        reason is None
        and settings.get(
            "inviteLinks",
            True
        )
    ):


        if (
            "discord.gg/"
            in content

            or

            "discord.com/invite/"
            in content
        ):

            reason = "Discord invite"





    # -------------------------
    # SPAM
    # -------------------------


    if reason is None:

        now = datetime.utcnow().timestamp()


        user_queue = spam_tracker[

            message.guild.id

        ][

            message.author.id

        ]



        user_queue.append(
            (
                content,
                now
            )
        )



        while user_queue and now - user_queue[0][1] > settings.get(
            "spamSeconds",
            8
        ):

            user_queue.popleft()



        if len(user_queue) >= settings.get(
            "spamCount",
            5
        ):

            reason = "Spam"



        else:


            same = sum(

                1

                for msg, _

                in user_queue

                if msg == content

            )


            if same >= 3:

                reason = "Repeated messages"





    if reason is None:

        return False





    # -------------------------
    # ACTION
    # -------------------------


    if settings.get(
        "deleteMessage",
        True
    ):

        try:

            await message.delete()

        except:

            pass





    timeout = settings.get(
        "timeoutMinutes",
        10
    )


    try:

        await message.author.timeout(

            datetime.utcnow()
            +
            timedelta(
                minutes=timeout
            ),

            reason=f"AutoMod: {reason}"

        )


    except:

        pass





    if settings.get(
        "warnUser",
        True
    ):

        try:

            await message.channel.send(

                f"⚠️ {message.author.mention} "
                f"AutoMod triggered: **{reason}**",

                delete_after=5

            )


        except:

            pass




    return True
async def send_log(

    guild_id:int,

    text:str

):


    config = get_guild_config(

        guild_id

    )


    settings = config.get(

        "logSettings",

        {}

    )


    if not settings.get(

        "feature",

        False

    ):

        return



    channel_id = settings.get(

        "logChannel"

    )


    if not channel_id:

        return



    channel = bot.get_channel(

        channel_id

    )


    if channel:

        try:

            await channel.send(

                text

            )

        except:

            pass
def check_word(

    guess,

    target

):


    result = [

        "⬛"

    ]*5


    target = list(target)



    for i in range(5):

        if guess[i] == target[i]:

            result[i]="🟩"

            target[i]=None



    for i in range(5):

        if result[i]=="🟩":

            continue


        if guess[i] in target:

            result[i]="🟨"

            target[
                target.index(
                    guess[i]
                )
            ]=None



    return "".join(result)
async def check_count_word(
    message:discord.Message
):

    if not message.guild:
        return

    feature_settings = get_guild_config(message.guild.id).get(
        "featureSettings",
        {},
    )
    if not feature_settings.get("wordCounter", True):
        return

    config = get_word_counter(
        message.guild.id
    )


    if not config:
        return


    flags = 0


    if not config["caseSensitive"]:

        flags |= re.IGNORECASE



    pattern = config["word"]


    if not config["regex"]:

        pattern = re.escape(pattern)



    try:

        matched = re.search(
            pattern,
            message.content,
            flags
        )


    except re.error:

        return



    if not matched:
        return



    config["count"] += 1


    save_word_counter(
        message.guild.id,
        config
    )



    text = config["message"]


    text = text.replace(
        "{word}",
        config["word"]
    )


    text = text.replace(
        "{n}",
        str(config["count"])
    )



    await message.channel.send(
        text
    )
async def handle_reaction_role(

    payload,

    add=True

):


    if payload.guild_id is None:
        return

    feature_settings = get_guild_config(payload.guild_id).get(
        "featureSettings",
        {},
    )
    if not feature_settings.get("reactionRoles", True):
        return


    cursor.execute(

        """

        SELECT role_id

        FROM reaction_roles

        WHERE

        guild_id=?

        AND

        message_id=?

        AND

        emoji=?

        """,

        (

            payload.guild_id,

            payload.message_id,

            str(payload.emoji)

        )

    )


    result = cursor.fetchone()



    if not result:
        return



    guild = bot.get_guild(
        payload.guild_id
    )


    if guild is None:
        return



    role = guild.get_role(
        result[0]
    )


    if role is None:
        return



    member = guild.get_member(
        payload.user_id
    )


    if member is None:

        try:

            member = await guild.fetch_member(
                payload.user_id
            )

        except:

            return



    try:

        if add:

            await member.add_roles(
                role,
                reason="Reaction role"
            )

        else:

            await member.remove_roles(
                role,
                reason="Reaction role removed"
            )


    except:

        pass
def goodbye():

    try:

        if STATUS_WEBHOOK:

            requests.post(

                STATUS_WEBHOOK,

                json={
                    "content":
                    "Response Bot is offline."
                },

                timeout=5

            )

    except:

        pass

valid_words_path = BASE_DIR / "data" / "valid-words.txt"
possible_words_path = BASE_DIR / "data" / "5-letter-words.txt"
with open(valid_words_path, "r", encoding="utf-8") as f:
    validW = [x.strip().lower() for x in f]
with open(possible_words_path, "r", encoding="utf-8") as f:
    possibleW = [x.strip().lower() for x in f]

WORDLE_HEADER = "🎮 WORDLE TRAINING \n\n"

import_legacy_responses()

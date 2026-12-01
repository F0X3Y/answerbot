import os
import sys
import json
import random
import sqlite3
import asyncio
import atexit
import re

import aiohttp
import requests

from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict, deque

import discord
from discord import app_commands
from discord.ext import commands, tasks

from dotenv import load_dotenv


# ============================================================
# PATH / ENV
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / "codes.env")


TOKEN = os.getenv("TOKEN")

STATUS_WEBHOOK = os.getenv("STATUS_WEBHOOK")
FACT_WEBHOOK = os.getenv("FACT_WEBHOOK")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")

SUPERUSER_ID = int(
    os.getenv(
        "SUPERUSER_ID",
        "853970883960635392"
    )
)

FFMPEG_PATH = os.getenv(
    "FFMPEG_PATH",
    r"C:\ffmpeg\bin\ffmpeg.exe"
)


DB_PATH = BASE_DIR / "bot.db"


# ============================================================
# DATABASE
# ============================================================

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
        automod_settings TEXT
    )
    """
)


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


conn.commit()



# ============================================================
# DEFAULT CONFIG
# ============================================================


def default_config():

    return {

        "radioSettings": {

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



# ============================================================
# CONFIG SAVE / LOAD
# ============================================================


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

        automod_settings

        )

        VALUES (?,?,?,?,?,?,?,?,?)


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
        excluded.automod_settings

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
            )

        )
    )


    conn.commit()

    # ============================================================
# WORD COUNTER DATABASE
# ============================================================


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
        SELECT *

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



    return {

        "guild_id":
            row[0],


        "radioSettings":
            json.loads(row[1]),


        "staffRoles":
            json.loads(row[2]),


        "statusChannelSettings":
            json.loads(row[3]),


        "logSettings":
            json.loads(row[4]),


        "passPhraseSettings":
            json.loads(row[5]),


        "commandSettings":
            json.loads(row[6]),


        "responseSettings":
            json.loads(row[7]),


        "autoModSettings":
            json.loads(row[8])

    }



def ensure_guild_config(
    guild_id:int
):

    return get_guild_config(
        guild_id
    )



def delete_guild_config(
    guild_id:int
):

    cursor.execute(
        """
        DELETE FROM guild_config

        WHERE guild_id=?

        """,

        (guild_id,)
    )

    conn.commit()


async def send_startup_status_message():

    if send_activation != 1:
        return


    if not STATUS_WEBHOOK:
        return


    text = (
        "✅ Response Bot is online."
    )


    if changelog_text:

        text += "\n\n" + changelog_text



    async with aiohttp.ClientSession() as session:

        await session.post(

            STATUS_WEBHOOK,

            json={
                "content": text
            }

        )



# ============================================================
# BOT SETUP
# ============================================================


intents = discord.Intents.default()

intents.message_content = True
intents.members = True
intents.voice_states = True



bot = commands.Bot(
    command_prefix="!",
    intents=intents
)



# -------------------------
# STARTUP MESSAGE SETTINGS
# -------------------------

send_activation = 0
changelog_text = ""


if sys.stdin.isatty():

    try:
        send_activation = int(
            input("Send activation message? (1=True 0=False): ")
        )


        if send_activation == 1:

            add_changelog = int(
                input("Add changelog? (1=True 0=False): ")
            )


            if add_changelog == 1:

                lines = []

                print("Write changelog lines. Type 'endl' to finish.")

                while True:

                    line = input(
                        f"{len(lines)+1}. "
                    )

                    if line == "endl":
                        break

                    lines.append(
                        f"- {line}"
                    )


                changelog_text = (
                    "**Changelog:**\n>>> "
                    +
                    "\n".join(lines)
                )


    except Exception:

        send_activation = 0


        
# ============================================================
# GLOBAL STORAGE
# ============================================================


voice_clients = {}

wordle_sessions = {}


reaction_role_cache = {}


spam_tracker = defaultdict(
    lambda:
    defaultdict(
        deque
    )
)



# ============================================================
# WORD FILES
# ============================================================


with open(
    BASE_DIR / "valid-words.txt",
    "r",
    encoding="utf-8"
) as f:

    validW = [
        x.strip().lower()
        for x in f
    ]



with open(
    BASE_DIR / "5-letter-words.txt",
    "r",
    encoding="utf-8"
) as f:

    possibleW = [
        x.strip().lower()
        for x in f
    ]



# ============================================================
# BASIC HELPERS
# ============================================================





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
                "ú":"u",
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


# ============================================================
# PASSPHRASE VERIFICATION SYSTEM
# ============================================================


class PassphraseConfigView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=300)

        self.channel = None
        self.role = None


        self.add_item(
            ChannelSelectMenu(self)
        )

        self.add_item(
            RoleSelectMenu(self)
        )

        self.add_item(
            ContinueButton(self)
        )



class ChannelSelectMenu(discord.ui.ChannelSelect):

    def __init__(self, view):

        super().__init__(
            placeholder="Select verification channel",
            channel_types=[
                discord.ChannelType.text
            ]
        )

        self.config_view = view



    async def callback(
        self,
        interaction: discord.Interaction
    ):

        self.config_view.channel = self.values[0]

        await interaction.response.defer()





class RoleSelectMenu(discord.ui.RoleSelect):

    def __init__(self, view):

        super().__init__(
            placeholder="Select verified role"
        )

        self.config_view = view



    async def callback(
        self,
        interaction: discord.Interaction
    ):

        self.config_view.role = self.values[0]

        await interaction.response.defer()





class ContinueButton(discord.ui.Button):

    def __init__(self, view):

        super().__init__(
            label="Continue",
            style=discord.ButtonStyle.success
        )

        self.config_view = view



    async def callback(
        self,
        interaction: discord.Interaction
    ):


        if self.config_view.channel is None:

            await interaction.response.send_message(
                "❌ Select a channel first.",
                ephemeral=True
            )

            return



        if self.config_view.role is None:

            await interaction.response.send_message(
                "❌ Select a role first.",
                ephemeral=True
            )

            return



        await interaction.response.send_modal(
            PassphraseTextModal(
                self.config_view.channel.id,
                self.config_view.role.id
            )
        )





class PassphraseTextModal(
    discord.ui.Modal,
    title="Passphrase Configuration"
):


    passphrase = discord.ui.TextInput(
        label="Passphrase",
        placeholder="Secret code",
        required=True,
        max_length=100
    )


    embed_title = discord.ui.TextInput(
        label="Embed title",
        placeholder="Verification",
        required=False
    )


    embed_text = discord.ui.TextInput(
        label="Embed text",
        placeholder="Írd be a passphrase-t.",
        required=False,
        style=discord.TextStyle.paragraph
    )



    def __init__(
        self,
        channel_id,
        role_id
    ):

        super().__init__()

        self.channel_id = channel_id
        self.role_id = role_id



    async def on_submit(
        self,
        interaction: discord.Interaction
    ):


        guild = interaction.guild


        if guild is None:
            return



        config = get_guild_config(
            guild.id
        )


        config["passPhraseSettings"] = {

            "feature": True,

            "channelID":
                self.channel_id,

            "passPhrase":
                self.passphrase.value,

            "verifiedRoleID":
                self.role_id,


            "embedTitle":
                self.embed_title.value
                or
                "Verification",


            "embedText":
                self.embed_text.value
                or
                "Írd be a passphrase-t."

        }



        save_guild_config(
            guild.id,
            config
        )



        await send_passphrase_embed(
            guild
        )



        await interaction.response.send_message(
            "✅ Passphrase configured!",
            ephemeral=True
        )


class PassphraseModal(
    discord.ui.Modal,
    title="Passphrase Verification"
):

    answer = discord.ui.TextInput(
        label="Passphrase",
        placeholder="Írd be a kódot...",
        required=True,
        max_length=100
    )


    async def on_submit(
        self,
        interaction: discord.Interaction
    ):

        guild = interaction.guild

        if guild is None:
            await interaction.response.send_message(
                "This only works in servers.",
                ephemeral=True
            )
            return


        config = get_guild_config(
            guild.id
        )


        settings = config.get(
            "passPhraseSettings",
            {}
        )


        if not settings.get(
            "feature",
            False
        ):

            await interaction.response.send_message(
                "Verification is disabled.",
                ephemeral=True
            )

            return



        if self.answer.value.strip() != settings.get(
            "passPhrase",
            ""
        ):


            await interaction.response.send_message(
                "❌ Incorrect passphrase.",
                ephemeral=True
            )

            return



        role_id = settings.get(
            "verifiedRoleID"
        )


        if role_id:

            role = guild.get_role(
                role_id
            )


            if role:

                try:

                    await interaction.user.add_roles(
                        role,
                        reason="Passphrase verification"
                    )

                except discord.Forbidden:

                    await interaction.response.send_message(
                        "Correct password, but I cannot give the role.",
                        ephemeral=True
                    )

                    return



        await interaction.response.send_message(
            "✅ Successfully verified!",
            ephemeral=True
        )





class PassphraseView(
    discord.ui.View
):

    def __init__(self):

        super().__init__(
            timeout=None
        )



    @discord.ui.button(
        label="Verify",
        style=discord.ButtonStyle.success,
        custom_id="passphrase_verify"
    )

    async def verify(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):


        await interaction.response.send_modal(
            PassphraseModal()
        )





async def send_passphrase_embed(
    guild:discord.Guild
):

    config = get_guild_config(
        guild.id
    )


    settings = config.get(
        "passPhraseSettings",
        {}
    )


    channel_id = settings.get(
        "channelID"
    )


    channel = guild.get_channel(
        channel_id
    )


    if not isinstance(
        channel,
        discord.TextChannel
    ):

        return False



    embed = discord.Embed(
        title=settings.get(
            "embedTitle",
            "Verification"
        ),

        description=settings.get(
            "embedText",
            "Írd be a passphrase-t."
        ),

        color=0x5865F2
    )


    await channel.send(
        embed=embed,
        view=PassphraseView()
    )


    return True






@bot.tree.command(
    name="configpf",
    description="Configure passphrase verification"
)
async def configpf(
    interaction: discord.Interaction
):

    if not interaction.guild:
        return


    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return


    await interaction.response.send_message(
        "Configure passphrase:",
        view=PassphraseConfigView(),
        ephemeral=True
    )




# ============================================================
# COUNT WORD MODAL
# ============================================================


class CountWordModal(
    discord.ui.Modal,
    title="Count A Word"
):


    word = discord.ui.TextInput(
        label="Word / Regex",
        placeholder="minecraft",
        required=True,
        max_length=200
    )


    message = discord.ui.TextInput(
        label="Message {word}: word  {n}: times",
        placeholder="eg: {word} {n}x beírva!",
        required=True,
        max_length=500
    )


    case_sensitive = discord.ui.TextInput(
        label="Case sensitive? (true/false)",
        placeholder="false",
        required=False
    )


    regex = discord.ui.TextInput(
        label="Use regex? (true/false)",
        placeholder="false",
        required=False
    )



    async def on_submit(
        self,
        interaction: discord.Interaction
    ):


        if not interaction.guild:
            return


        case = self.case_sensitive.value.lower() == "true"

        use_regex = self.regex.value.lower() == "true"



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

            VALUES (?,?,?,?,?,0)

            ON CONFLICT(guild_id)

            DO UPDATE SET

            word=excluded.word,
            message=excluded.message,
            case_sensitive=excluded.case_sensitive,
            regex=excluded.regex,
            count=0

            """,

            (
                interaction.guild.id,
                self.word.value,
                self.message.value,
                int(case),
                int(use_regex)
            )
        )


        conn.commit()



        await interaction.response.send_message(
            "✅ Word counter configured.",
            ephemeral=True
        )


@bot.tree.command(
    name="countaword",
    description="Configure word counter"
)
async def countaword(
    interaction: discord.Interaction
):

    if not interaction.guild:
        return


    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return


    await interaction.response.send_modal(
        CountWordModal()
    )




# ============================================================
# REACTION ROLES
# ============================================================



MESSAGE_LINK_REGEX = re.compile(
    r"https://discord.com/channels/(\d+)/(\d+)/(\d+)"
)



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






@bot.tree.command(
    name="reactionrole",
    description="Create a reaction role."
)


@app_commands.describe(

    message="Message link",

    emoji="Reaction emoji",

    role="Role to give"

)


async def reactionrole(

    interaction:discord.Interaction,

    message:str,

    emoji:str,

    role:discord.Role

):


    if not interaction.guild:
        return



    if not (
        interaction.user.guild_permissions.manage_roles
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return



    data = parse_message_link(
        message
    )


    if data is None:

        await interaction.response.send_message(
            "Invalid message link.",
            ephemeral=True
        )

        return



    if data["guild"] != interaction.guild.id:

        await interaction.response.send_message(
            "Message is not from this server.",
            ephemeral=True
        )

        return



    channel = interaction.guild.get_channel(
        data["channel"]
    )


    if channel is None:

        await interaction.response.send_message(
            "Channel not found.",
            ephemeral=True
        )

        return



    try:

        msg = await channel.fetch_message(
            data["message"]
        )


        await msg.add_reaction(
            emoji
        )


    except Exception as e:

        await interaction.response.send_message(
            f"Error: {e}",
            ephemeral=True
        )

        return




    cursor.execute(

        """

        INSERT INTO reaction_roles

        (

        guild_id,

        channel_id,

        message_id,

        emoji,

        role_id

        )

        VALUES (?,?,?,?,?)


        ON CONFLICT(
            guild_id,
            message_id,
            emoji
        )

        DO UPDATE SET

        role_id=excluded.role_id

        """,

        (

            interaction.guild.id,

            data["channel"],

            data["message"],

            emoji,

            role.id

        )

    )


    conn.commit()



    await interaction.response.send_message(
        "✅ Reaction role created.",
        ephemeral=True
    )








async def handle_reaction_role(

    payload,

    add=True

):


    if payload.guild_id is None:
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





@bot.event
async def on_raw_reaction_add(
    payload
):

    if payload.user_id == bot.user.id:
        return


    await handle_reaction_role(
        payload,
        True
    )





@bot.event
async def on_raw_reaction_remove(
    payload
):

    if payload.user_id == bot.user.id:
        return


    await handle_reaction_role(
        payload,
        False
    )



# ============================================================
# AUTOMOD SYSTEM
# ============================================================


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








@bot.tree.command(
    name="automod",
    description="Configure automod."
)


@app_commands.describe(

    enabled="Enable automod",

    blocked_words="Words separated by commas",

    spam_count="Messages before spam",

    spam_seconds="Time window",

    timeout="Timeout minutes",

    invite_links="Block invites"

)


async def automod(

    interaction:discord.Interaction,

    enabled:bool,

    blocked_words:str="",

    spam_count:int=5,

    spam_seconds:int=8,

    timeout:int=10,

    invite_links:bool=True

):


    if not interaction.guild:
        return



    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(

            "Missing permission.",

            ephemeral=True

        )

        return




    config = get_guild_config(

        interaction.guild.id

    )



    config["autoModSettings"] = {


        "feature":
            enabled,


        "spamFeature":
            True,


        "spamCount":
            spam_count,


        "spamSeconds":
            spam_seconds,


        "timeoutMinutes":
            timeout,


        "deleteMessage":
            True,


        "warnUser":
            True,


        "inviteLinks":
            invite_links,


        "blockedWords":

            [

                x.strip()

                for x in blocked_words.split(",")

                if x.strip()

            ],


        "exemptStaff":
            True

    }



    save_guild_config(

        interaction.guild.id,

        config

    )



    await interaction.response.send_message(

        "✅ Automod updated.",

        ephemeral=True

    )







# ============================================================
# LOG SYSTEM
# ============================================================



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







# ============================================================
# GUILD EVENTS
# ============================================================


@bot.event
async def on_guild_join(

    guild

):

    ensure_guild_config(

        guild.id

    )




@bot.event
async def on_guild_remove(

    guild

):

    delete_guild_config(

        guild.id

    )







# JOIN / LEAVE


@bot.event
async def on_member_join(

    member

):


    config = get_guild_config(

        member.guild.id

    )


    if config["logSettings"]["logTypes"].get(

        "joinLeave",

        False

    ):

        await send_log(

            member.guild.id,

            f"➡️ {member.mention} joined."

        )





@bot.event
async def on_member_remove(

    member

):


    config = get_guild_config(

        member.guild.id

    )


    if config["logSettings"]["logTypes"].get(

        "joinLeave",

        False

    ):


        await send_log(

            member.guild.id,

            f"⬅️ {member} left."

        )






# MESSAGE DELETE


@bot.event
async def on_message_delete(

    message

):

    if not message.guild:
        return


    config = get_guild_config(

        message.guild.id

    )


    if not config["logSettings"]["logTypes"].get(

        "messageDelete",

        False

    ):

        return



    await send_log(

        message.guild.id,

        f"""
🗑 Message deleted

Author:
{message.author}

Channel:
{message.channel}

Content:
{message.content}
"""

    )







# MESSAGE EDIT


@bot.event
async def on_message_edit(

    before,

    after

):


    if not before.guild:
        return


    if before.content == after.content:
        return



    config = get_guild_config(

        before.guild.id

    )



    if not config["logSettings"]["logTypes"].get(

        "messageEdit",

        False

    ):

        return



    await send_log(

        before.guild.id,

        f"""
✏️ Message edited

Before:
{before.content}

After:
{after.content}
"""

    )







# VOICE LOG


@bot.event
async def on_voice_state_update(

    member,

    before,

    after

):


    config = get_guild_config(

        member.guild.id

    )


    if not config["logSettings"]["logTypes"].get(

        "voiceStateUpdate",

        False

    ):

        return



    if before.channel != after.channel:


        await send_log(

            member.guild.id,

            f"🔊 {member.mention}: "
            f"{before.channel} → {after.channel}"

        )


# ============================================================
# STARTUP
# ============================================================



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



atexit.register(
    goodbye
)



    


@bot.event
async def on_ready():

    for guild in bot.guilds:

        ensure_guild_config(guild.id)

    print(
        f"Logged in as {bot.user}"
    )


    await bot.change_presence(

        activity=discord.Activity(

            type=discord.ActivityType.listening,

            name="your server"

        )

    )


    bot.add_view(
        PassphraseView()
    )



    for guild in bot.guilds:

        ensure_guild_config(
            guild.id
        )


    try:

        await bot.tree.sync()

    except Exception as e:

        print(
            e
        )



    print(
        "Commands synced."
    )

    await send_startup_status_message()







# ============================================================
# BASIC COMMANDS
# ============================================================



@bot.tree.command(
    name="ping",
    description="Ping"
)

async def ping(

    interaction:discord.Interaction

):


    await interaction.response.send_message(

        f"🏓 Pong!\n{round(bot.latency*1000)}ms"

    )








@bot.tree.command(
    name="info",
    description="Server information"
)

async def info(

    interaction:discord.Interaction

):


    embed = discord.Embed(

        title="Information",

        description=
        "Response Bot",

        color=0x5865F2

    )


    await interaction.response.send_message(

        embed=embed

    )







# ============================================================
# SAY
# ============================================================



@bot.tree.command(
    name="say",
    description="Say as another user"
)


async def say(

    interaction:discord.Interaction,

    user:discord.Member,

    text:str

):


    channel = interaction.channel


    if channel is None:
        return



    hooks = await channel.webhooks()


    hook = discord.utils.get(

        hooks,

        name="say-webhook"

    )



    if hook is None:

        hook = await channel.create_webhook(

            name="say-webhook"

        )



    await hook.send(

        content=text,

        username=user.display_name,

        avatar_url=user.display_avatar.url

    )


    await hook.delete()



    await interaction.response.send_message(

        "Sent.",

        ephemeral=True

    )








@bot.tree.command(
    name="csay",
    description="Custom say"
)

async def csay(

    interaction:discord.Interaction,

    name:str,

    text:str,

    avatar:str

):


    channel = interaction.channel


    if channel is None:
        return



    hook = await channel.create_webhook(

        name="temporary"

    )


    await hook.send(

        content=text,

        username=name,

        avatar_url=avatar

    )


    await hook.delete()



    await interaction.response.send_message(

        "Sent.",

        ephemeral=True

    )








# ============================================================
# WORDLE
# ============================================================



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






@bot.tree.command(

    name="wordlet",

    description="Wordle"

)

async def wordlet(

    interaction:discord.Interaction

):


    word = random.choice(
        possibleW
    )


    wordle_sessions[

        (
            interaction.guild.id,

            interaction.user.id

        )

    ]={

        "word":word,

        "tries":0

    }



    await interaction.response.send_message(

        "🎮 Wordle started!\n"
        "Send a 5 letter word."

    )







# ============================================================
# VOICE RADIO
# ============================================================



async def create_audio(url):

    return discord.FFmpegPCMAudio(
        url,
        executable=FFMPEG_PATH,
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
        options="-vn"
    )






@bot.tree.command(

    name="join",

    description="Join voice"

)

async def join(

    interaction:discord.Interaction

):


    if not interaction.user.voice:

        await interaction.response.send_message(

            "Join voice first.",

            ephemeral=True

        )

        return



    await interaction.user.voice.channel.connect()



    await interaction.response.send_message(

        "Joined."

    )




@bot.tree.command(
    name="addradio",
    description="Add custom radio"
)
async def addradio(
    interaction: discord.Interaction,
    name: str,
    url: str
):

    if not interaction.guild:
        return


    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return


    config = get_guild_config(
        interaction.guild.id
    )


    radios = config["radioSettings"]["radioChannels"]


    radios[name] = url


    config["radioSettings"]["radioChannels"] = radios


    save_guild_config(
        interaction.guild.id,
        config
    )


    await interaction.response.send_message(
        f"✅ Added radio: **{name}**",
        ephemeral=True
    )
    

class RadioSelect(discord.ui.Select):

    def __init__(self, guild_id):

        radios = get_radios(
            guild_id
        )

        options = []

        for name, url in radios.items():

            options.append(
                discord.SelectOption(
                    label=name,
                    value=url
                )
            )


        super().__init__(
            placeholder="Choose radio...",
            options=options
        )


    async def callback(
        self,
        interaction: discord.Interaction
    ):

        url = self.values[0]

        vc = interaction.guild.voice_client


        if vc is None:

            if interaction.user.voice:

                vc = await interaction.user.voice.channel.connect()

            else:

                await interaction.response.send_message(
                    "Join voice first.",
                    ephemeral=True
                )

                return


        if vc.is_playing():

            vc.stop()


        audio = discord.FFmpegPCMAudio(
            url,
            executable=FFMPEG_PATH,
            before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
            options="-vn",
            stderr=sys.stderr
        )

        vc.play(audio)


        await interaction.response.send_message(
            "📻 Radio started!",
            ephemeral=True
        )


    async def callback(self,interaction):

        url=self.values[0]

        vc=interaction.guild.voice_client


        if vc is None:

            if interaction.user.voice:

                vc=await interaction.user.voice.channel.connect()

            else:

                await interaction.response.send_message(
                    "Join voice first.",
                    ephemeral=True
                )

                return



        if vc.is_playing():

            vc.stop()


        vc.play(
            discord.FFmpegPCMAudio(
                url,
                executable=FFMPEG_PATH
            )
        )


        await interaction.response.send_message(
            "📻 Radio started!",
            ephemeral=True
        )



class RadioView(discord.ui.View):

    def __init__(self,guild_id):

        super().__init__(
            timeout=60
        )

        self.add_item(
            RadioSelect(guild_id)
        )
        


@bot.tree.command(
    name="radio",
    description="Choose radio"
)
async def radio(
    interaction:discord.Interaction
):

    await interaction.response.send_message(
        "📻 Choose a radio:",
        view=RadioView(
            interaction.guild.id
        ),
        ephemeral=True
    )








@bot.tree.command(

    name="stop",

    description="Stop radio"

)

async def stop(

    interaction:discord.Interaction

):


    vc = interaction.guild.voice_client


    if vc:

        vc.stop()

        await vc.disconnect()



    await interaction.response.send_message(

        "Stopped."

    )





async def check_count_word(
    message:discord.Message
):

    if not message.guild:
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



# ============================================================
# MESSAGE HANDLER
# ============================================================



@bot.event
async def on_message(message):

    if message.author.bot:
        return


    # AUTOMOD
    if await automod_check(message):
        return


    # COUNT WORD
    if message.guild:
        await check_count_word(message)



    # WORDLE
    if message.guild:

        key = (
            message.guild.id,
            message.author.id
        )


        if key in wordle_sessions:

            data = wordle_sessions[key]

            guess = message.content.lower()


            if len(guess) == 5:

                result = check_word(
                    guess,
                    data["word"]
                )


                data["tries"] += 1


                if guess == data["word"]:

                    await message.channel.send(
                        f"🎉 Correct! ({data['tries']}/6)"
                    )

                    del wordle_sessions[key]
                    return



                if data["tries"] >= 6:

                    await message.channel.send(
                        f"💀 Lost! Word was {data['word']}"
                    )

                    del wordle_sessions[key]
                    return



                await message.channel.send(
                    result
                )



    # AUTO RESPONSE

    if message.guild:


        config = get_guild_config(
            message.guild.id
        )


        responses = config.get(
            "responseSettings",
            {}
        ).get(
            "responses",
            {}
        )


        text = message.content.lower()



        if text in responses:

            await message.channel.send(
                random.choice(
                    responses[text]
                )
            )



    await bot.process_commands(message)






# ============================================================
# RUN
# ============================================================


if __name__=="__main__":

    bot.run(
        TOKEN
    )

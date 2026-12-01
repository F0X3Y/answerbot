import random, discord, asyncio, requests, aiohttp, time, atexit, os, json
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / "codes.env")
TOKEN = os.getenv("TOKEN")
STATUS_WEBHOOK = os.getenv("STATUS_WEBHOOK")


# Data load
global servers
with open("data.json","r",
          encoding="utf-8") as f:
          servers = json.load(f)
print("Data:")          
print(servers)

# Rádió 1
FFMPEG_PATH = r"C:\ffmpeg\bin\ffmpeg.exe"

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True


bot = commands.Bot(command_prefix="!", intents=intents)

voice_client = None



# CHANGELOG & STARTUP MESSAGE

global text
text=""
startupMSG = int(input("Send activation? (1: True 0: Flase) "))
try:
    if startupMSG == 1:
        if int(input("Add changelog? (1: True 0: Flase) "))  == 1:
            lines=[]
            while True:
                line = input(f"{len(lines)+1}.")

                if line == "endl":
                    break

                lines.append(f"- {line}")
            text="**Changelog:**\n"+">>> " + "\n".join(lines)
            print(text)

except Exception as e:
    print(f"Startup input skipped/failed: {e}")

## radio          
def create_audio_source():
    return discord.FFmpegPCMAudio(
        STREAM_URL,
        executable=FFMPEG_PATH,
        before_options="-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
        options="-vn"
    )

def get_voice_channel(channel_id: int):
    channel = bot.get_channel(channel_id)
    if isinstance(channel, discord.VoiceChannel):
        return channel
    return None

async def start_stream(vc: discord.VoiceClient):
    global auto_restart

    auto_restart = True

    if vc.is_playing():
        return

    source = create_audio_source()

    def after_playing(error):
        if error:
            print(f"Lejátszási hiba: {error}")

        if auto_restart:
            asyncio.run_coroutine_threadsafe(restart_if_needed(), bot.loop)

    vc.play(source, after=after_playing)

async def ensure_connected(target_channel: discord.VoiceChannel):
    global voice_client

    guild_obj2 = target_channel.guild
    current_vc = guild_obj2.voice_client

    if current_vc is None or not current_vc.is_connected():
        voice_client = await target_channel.connect(reconnect=True)
    else:
        voice_client = current_vc
        if current_vc.channel.id != target_channel.id:
            await current_vc.move_to(target_channel)

    return voice_client

async def ensure_connected_and_playing():
    global voice_client

    guild_obj2 = bot.get_guild(GUILD_ID)
    if guild_obj2 is None:
        return

    channel = get_voice_channel(HOME_CHANNEL_ID)
    if channel is None:
        return

    if voice_client is None or not voice_client.is_connected():
        try:
            voice_client = await channel.connect(reconnect=True)
        except discord.ClientException:
            voice_client = discord.utils.get(bot.voice_clients, guild=guild_obj2)
    else:
        voice_client = guild_obj2.voice_client
        if voice_client and voice_client.channel.id != channel.id:
            await voice_client.move_to(channel)

    if voice_client and not voice_client.is_playing():
        await start_stream(voice_client)

async def restart_if_needed():
    await asyncio.sleep(2)
    await ensure_connected_and_playing()

BASE_DIR = Path(__file__).resolve().parent

# goodbye
def goodbye():
    try:
        requests.post(STATUS_WEBHOOK, json={"content": "Response Bot is going offline."}, timeout=5)

    except Exception as e:
        print(f"Nem skierűlt elküldeni az üzenetet. {e}")

atexit.register(goodbye)

# Fun Facts pictures
pictures = {
    "1":"https://images.stockcake.com/public/8/7/8/878e25d9-4adf-4a1e-88cd-7896c7513265_large/pixelated-paradise-sunset-stockcake.jpg",
    "2":"https://images3.alphacoders.com/921/921277.jpg",
    "3":"https://img.itch.zone/aW1nLzE0MTQ4MDkxLnBuZw==/original/47F2s0.png"
    }

def rsz(txt: str) -> str:
    table = str.maketrans({
        "á": "a",
        "é": "e",
        "ó": "o",
        "ö": "o",
        "ő": "o",
        "í": "i"
    })
    return txt.translate(table)

async def get_meaning(word):
    try:
        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as r:
                print(r.status)
                if r.status != 200:
                    return "No definition found."
                data = await r.json()
                meaning = data[0]["meanings"][0]["definitions"][0]["definition"]
                print(meaning)
                return meaning
    except Exception as e:
        print(e)
        return "No definition found."

intents = discord.Intents.default()
intents.message_content = True

wordle_sessions = {}

# 5 letter english words:
with open(BASE_DIR / "valid-words.txt", "r", encoding="utf-8") as f:
    validW = [line.strip().lower() for line in f]

# possible wordle words:
with open(BASE_DIR / "5-letter-words.txt", "r", encoding="utf-8") as f:
    possibleW = [line.strip().lower() for line in f]

## --------
class PassPhrase(discord.ui.Modal,title="Teszt title"):

    phrase = discord.ui.TextInput(
        label = f"""Mi a jelszó? ({servers[str(GUILD_ID)]["passPhraseSettings"]["passPhrase"]})""",
        required = True
    )

    async def on_submit(self, interaction: discord.Interaction):
        if self.phrase.value == servers[str(GUILD_ID)]["passPhraseSettings"]["passPhrase"]:
            await interaction.response.send_message("Működött? Ja ig", ephemeral=True)
        else:
            await interaction.response.send_message("Biztos nem működött.", ephemeral=True)



def format_guess(guess: str) -> str:
    letters = list(guess.upper())
    return "  " + "    ".join(letters)

def check_word(guess, target):
    result = ["⬛"] * 5
    target_list = list(target)

    # 🟩 correct place
    for i in range(5):
        if guess[i] == target[i]:
            result[i] = "🟩"
            target_list[i] = None

    # 🟨 exists but wrong place
    for i in range(5):
        if result[i] == "🟩":
            continue
        if guess[i] in target_list:
            result[i] = "🟨"
            target_list[target_list.index(guess[i])] = None

    return "".join(result)

async def temp_msg(channel, text:str,delay: int=3):
    msg = await channel.send(text)
    if delay!=0:
     await asyncio.sleep(delay)
     await msg.delete()

async def get_fact():
    async with aiohttp.ClientSession() as session:
        async with session.get("https://uselessfacts.jsph.pl/random.json?language=en") as r:
            data = await r.json()
            return data

async def img(query):
    api_key = os.getenv("SERPAPI_KEY")
    url = "https://serpapi.com/search"

    params = {
        "q": query,
        "tbm": "isch",
        "api_key": api_key
    }

    async with aiohttp.ClientSession() as session:
        async with session.get(url, params=params) as r:
            if r.status !=200:
                return ""
            data = await r.json()
            images = data.get("images_results", [])

            if not images:
                return ""

            return random.choice(images)["original"]

async def send_fact(send_image: bool):
    fact = await get_fact()
    image = ""
    if send_image: image = await img(fact["text"])

    data = {
        "username": "Fun Facts",
        "embeds": [
            {
                "title": "Today's useless fact:",
                "description": fact["text"],
                "color": 16569437,
                "image": {"url": image},
                "thumbnail": {"url": random.choice(list(pictures.values()))},
                "fields": [
                    {
                        "name": "**Source**",
                        "value": f"[link]({fact['source_url']})"
                    }
                ]
            }
        ]
    }

    async with aiohttp.ClientSession() as session:
        await session.post(FACT_WEBHOOK, json=data)

## -------------- LOGS --------------

async def send_log(log_message,embed = False):
    if not servers[str(GUILD_ID)]["logSettings"]["feature"]:
        return
    channel = bot.get_channel(servers[str(GUILD_ID)]["logSettings"]["logChannel"])
    await channel.send(log_message)
    print("Log: ",log_message)
        
    
# -- Join --
@bot.event
async def on_member_join(member):
    if not servers[str(GUILD_ID)]["logSettings"]["logTypes"]["joinLeave"]:
        return
    await send_log(f"➡️ **{member.mention}** joined the server.")
# -- Leave --
@bot.event
async def on_member_remove(member):
    if not servers[str(GUILD_ID)]["logSettings"]["logTypes"]["joinLeave"]:
        return
    async for entry in guild.audit_logs(
        limit=5,
        action=discord.AuditLogAction.kick
        ):
        if entry.target.id == member.id:
            await send_log(f"🛑 **{member}** was kicked.")
        else: await send_log(f"⬅️ **{member}** left the server.")
# -- Ban --
@bot.event
async def on_member_ban(guild, user):
    if not servers[str(GUILD_ID)]["logSettings"]["logTypes"]["joinLeave"]:
        return
    await send_log(f"📛 **{user}** was banned.")
# -- Voice logs --
@bot.event
async def on_voice_state_update(member,before,after):
    if not servers[str(GUILD_ID)]["logSettings"]["logTypes"]["voiceStateUpdate"]:
        return

    # joined voice
    if before.channel is None and after.channel is not None: await send_log(f"🔊🔼 {member.mention} joined: {after.channel}")
    # left voice
    elif before.channel is not None and after.channel is None: await send_log(f"🔊🔽 {member.mention} left: {before.channel}")
    # moved
    elif before.channel != after.channel: await send_log(f"⏩ **{member.mention}** (was) moved channels: {before.channel} --> {after.channel}")
    # mute / deafen
    if before.mute != after.mute: await send_log(f"🔇 **{member.mention}** mute state change: {after.mute}")
    if before.deaf != after.deaf: await send_log(f"🔇 **{member.mention}** deafen state change: {after.deaf}")

# -- Message delete --
@bot.event
async def on_message_delete(message):
    attachments = "\n".join(a.url for a in message.attachments)
    if not servers[str(GUILD_ID)]["logSettings"]["logTypes"]["messageDelete"]:
        return
    await send_log(f"🗑 Message deleted!\n👤 {message.author.mention}\n📌 #{message.channel.mention}\n💬 {message.content}\n📁 Files: \n{attachments if attachments else 'none'}")

# -- Message edit --
@bot.event
async def on_message_edit(before,after):
    if not servers[str(GUILD_ID)]["logSettings"]["logTypes"]["messageEdit"]:
        return
    if before.content == after.content:
        return
    await send_log(f"✏️ Message edited!\n👤 {before.author.mention}\n📌 {before.channel.mention}\n💬 **Old:** {before.content}\n💬 **New:** {after.content}")


## ON READY


########################################### HERE
@bot.event
async def on_ready():

    print("-- INTENTS --")
    print(bot.intents.message_content)
    print(bot.intents.members)
    print("-"*len("-- INTENTS --"))

    global synced

    print(f"Logged in as {bot.user}")
    if not daily_fact.is_running():
        daily_fact.start()

    try:
        bot.tree.clear_commands(guild=discord.Object(id=0))
        synced_commands = await bot.tree.sync()
        print(f"Synced {len(synced_commands)} command(s)")
        synced = True
    except Exception as e:
        print(e)

    try:
        await ensure_connected_and_playing()
    except Exception as e:
        print(f"Radio startup error: {e}")


    if startupMSG == 1:
        if servers[str(GUILD_ID)]["statusChannelSettings"]["feature"]:
            channel = bot.get_channel(servers[str(GUILD_ID)]["statusChannelSettings"]["statusChannelID"])

            if channel:
                content = f"🟩 The bot is online.{chr(10)+chr(10)+text if text != '' else ''}"
                await channel.send(content)
                print(f"{content} was sent to {channel}")

            else: print("No channel was set. No message sent.")
        else: print(f"Feature is not turned on for this server {GUILD_ID}")
                    
    else: print("No startup msg sent!")

    
@bot.tree.command(name="modaltest")
async def kerdoiv(interaction:discord.Interaction):
    await interaction.response.send_modal(PassPhrase())


## ---------------------- RADIO ----------------------
# RADIO command
@bot.tree.command(name="radio", description="Starts playing Rádió 1 in your voice channel.")
async def radio(interaction: discord.Interaction):

    await interaction.response.defer(ephemeral=True)

    if interaction.user.voice is None:
        await interaction.followup.send(
            "You have to be in a voice channel!",
            ephemeral=True
        )
        return

    user_channel = interaction.user.voice.channel

    vc = interaction.guild.voice_client

    try:
        if vc is None:
            vc = await user_channel.connect()
        else:
            await vc.move_to(user_channel)
    except Exception as e:
        await interaction.followup.send(
            f"Voice error: {e}",
            ephemeral=True
        )
        return

    try:
        if not vc.is_playing():
            vc.play(create_audio_source())
    except Exception as e:
        await interaction.followup.send(
            f"Playback error: {e}",
            ephemeral=True
        )
        return

    await interaction.followup.send(
        f"🎧 Playing radio in: **{user_channel.name}**",
        ephemeral=True
    )

# STOP command
@bot.tree.command(name="stop", description="Stops radio and disconnects from voice.")
async def stop(interaction: discord.Interaction):

    await interaction.response.defer(ephemeral=True)

    vc = interaction.guild.voice_client

    if vc is None:
        await interaction.followup.send(
            "I'm not in a voice channel!",
            ephemeral=True
        )
        return

    try:
        if vc.is_playing():
            vc.stop()

        await vc.disconnect()

    except Exception as e:
        await interaction.followup.send(
            f"Error while stopping: {e}",
            ephemeral=True
        )
        return

    await interaction.followup.send(
        "🛑 Radio stopped and left voice channel.",
        ephemeral=True
    )

# fun facts
@tasks.loop(minutes=60)
async def daily_fact():
    now = datetime.now()

    if now.hour != 12:
        return

    await send_fact(True)

# /funfact description
@app_commands.describe(
    send_image="Whether to try to send an image with the fact. (uses credits)"
    )

# FUNFACT command
@bot.tree.command(name="funfact",description="Sends a fun fact to the current channel.")
async def funfact(interaction: discord.Interaction,
                  send_image: bool = False
                ):
    
    if not any(role.id in STAFF_TEAM_ID for role in interaction.user.roles):
        await interaction.response.send_message("You need <@&1363883568312483871> to execute this. If you think this is a mistake, please, dm <@853970883960635392> !",ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)

    await send_fact(send_image)
    await interaction.followup.send(f"Funfact sent {'with' if send_image else 'without'} picture.", ephemeral=True)
    print(f"{interaction.user} used  /funfact. With picture: {send_image}")

# info command
@bot.tree.command(name="info",description="Some information about this server.")
async def info(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    data = {
        "author": {
            "icon_url": "https://i.ibb.co/h1y2c00s/1000072351.png",
            "name": "Skorpio48"
        },
        "title": "Informations about this server:",
        "description": "This is the class server for Class B of Vajda János Gimnázium, graduating in 2028.",
        "fields": [
            {
                "name": "**Why am I here?**",
                "value": "I have a better question! ***WHY AM I HERE??***\nBut with all seriousness, everyone is welcome here! You can be a friend of someone, a former classmate, anyone!",
                "inline": False
            },
            {
                "name": "**What can I do here?**",
                "value": "**Anything!**\nthat's not against the rules.",
                "inline": False
            },
            {
                "name": "**I crave for more answers, but scared to ask!**",
                "value": "For more information: <id:guide>\nFor more **F**requently **A**sked **Q**uestions: <#1370027687443304508>",
                "inline": False
            }
        ],
        "thumbnail": {
            "url": "https://i.ibb.co/XfVjX965/1000080951.jpg"
        },
        "image": {
            "url": "https://i.ibb.co/pjFd3LP7/1000055618.gif"
        },
        "footer": {
            "icon_url": "https://i.ibb.co/9kPkwm9n/1000080952.jpg",
            "text": "Oláh Kettes Család"
        },
        "color": 3700658
    }

    embed= discord.Embed.from_dict(data)

    await interaction.followup.send(embed=embed,ephemeral=True)

# PING command
@bot.tree.command(name="ping",description="Pingipong!")
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency*1000)
    await interaction.response.send_message(f":ping_pong: Pong!\nMy latency: **{latency} ms**")

# /csay description
@app_commands.describe(
    text="Text to say with someone",
    pfp="The profile picture",
    name="Name of the user"
    )

# CSAY command
@bot.tree.command(name="csay",description="Custom variation of the /say command.")
async def csay(interaction: discord.Interaction,
               text: str,
               name: str,
               pfp: str = "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTNt6o1HkBybDyHcmd3UlFVaqdW8q9MADWVtNvYeSYYOQ&s=10"
            ):

    USER_ID = 853970883960635392
    if interaction.user.id != USER_ID:
        await interaction.response.send_message("You cant send this message.",ephemeral=True)
        print(f"{interaction.user} tryed to use /csay.")
        return

    await interaction.response.defer(ephemeral=True)

    channel = interaction.channel
    webhooks = await channel.webhooks()
    webhook = discord.utils.get(webhooks,name="say-webhook")

    if webhook is None:
        webhook = await channel.create_webhook(name="say-webhook")

    await webhook.send(
        content=text,
        username=name,
        avatar_url=pfp
        )
    await webhook.delete()
    await interaction.followup.send(f"Sent in name of **{name}**", ephemeral=True)
    print(f'{interaction.user} used /csay to send "{text}" in name of "{name}".')

# /say description
@app_commands.describe(
    text="Text to say with someone",
    user="To say the text with",
    bot_fooler="Wheter to set the name of the webhook as the user name or the displayname."
    )

# SAY command
@bot.tree.command(name="say",description="Say something with someone!")
async def say(interaction: discord.Interaction,
              user: discord.Member,
              text: str,
              bot_fooler: bool = False
            ):
    await interaction.response.defer(ephemeral=True)

    channel = interaction.channel
    webhooks = await channel.webhooks()
    webhook = discord.utils.get(webhooks,name="say-webhook")

    if webhook is None:
        webhook = await channel.create_webhook(name="say-webhook")

    fake_username = user.display_name if not bot_fooler else f"{user.name}"

    await webhook.send(
        content=text,
        username=fake_username,
        avatar_url=user.display_avatar.url
        )
    await webhook.delete()
    await interaction.followup.send(f"Sent in name of **{user.display_name}** ({fake_username})", ephemeral=True)
    print(f'{interaction.user} used /say to send "{text}" in name of "{fake_username}".')

# /wordlet describtion
@app_commands.describe(
    include_word= "Show the word as a spoiler if you want to have a peek.",
    show_hint= "Shows a vowel and a consonant.",
    )

# WORDLE command
@bot.tree.command(name="wordlet", description="Wordle Training")
async def wordlet(interaction: discord.Interaction,
                  include_word: bool = False,
                  show_hint: bool = False
                ):
    user_id = interaction.user.id

    await interaction.response.defer(ephemeral=True)

    target = random.choice(possibleW).lower()
    print(f"Interaction by user:{interaction.user.name}  Choosen word: {target}")

    vowel, consonant="No vowel.","No consonant."
    vowels = ["a","á","e","é","i","í","o","ó","ö","ő","u","ú","ü","ű","y"]
    for i in range(len(target)):
        if target[i] in vowels and vowel == "No vowel.":
            vowel = target[i]
        elif consonant=="No consonant.": consonant = target[i]

    extra=""
    if show_hint:
        extra += f"\n\nA vowel: || {vowel} || \nA consonant: || {consonant} ||"
    if include_word:
        extra += f"\n\nThe word: || {target} ||"

    definition = f"\n\nSolution: **{target.upper()}**\n```yaml\n{await get_meaning(target)}```"

    WordleMD = f"## 🎮 WORDLE TRAINING \n**{interaction.user.display_name}**'s playing Wordle training!\n\n"

    grid = [
        "1.: ⬜⬜⬜⬜⬜",
        "2.: ⬜⬜⬜⬜⬜",
        "3.: ⬜⬜⬜⬜⬜",
        "4.: ⬜⬜⬜⬜⬜",
        "5.: ⬜⬜⬜⬜⬜",
        "6.: ⬜⬜⬜⬜⬜",
    ]

    msg = await interaction.channel.send(
        WordleMD + "\n".join(grid) + extra
        )

    wordle_sessions[user_id] = {
        "WordleMD": WordleMD,
        "msg": msg,
        "target": target,
        "grid": grid,
        "try": 0,
        "done": False,
        "extra": extra,
        "definition": definition,
    }

    await interaction.followup.send(
        """Start! Írj 5 betűs szót!.
> This is a wordle trainer!
> `stop` to stop the game.
> You have 6 guesses!""",
        ephemeral=True
    )

@bot.command()
async def sync(ctx):
    if ctx.author.id == 853970883960635392:
        await bot.tree.sync()
        await ctx.send("Commands synced!")

@bot.event
async def on_message(msg):
    if msg.author.bot:
        return

    content = rsz(msg.content.lower())
    user_id = msg.author.id

    if user_id in wordle_sessions:
        session = wordle_sessions[user_id]

        if session["done"]:
            return

        guess = msg.content.lower()

        if guess == "stop":
            try:
                await msg.delete()
            except:
                pass
                print("No permission to delete msg!")

            del wordle_sessions[user_id]
            await session["msg"].edit(
                content=session["WordleMD"] + "\n".join(session["grid"]) + session["extra"]
                + f"\n\n# 🛑 Wordle stopped!{session['definition']}"
                )
            return

        if not (guess in validW or guess in possibleW):
            if len(guess) == 5:
                try:
                    await msg.delete()
                except:
                    pass
                    print("No permission to delete msg!")

            await temp_msg(msg.channel,"❌ Not a valid 5 letter word!")
            return

        try:
            await msg.delete()
        except:
            pass
            print("No permission to delete msg!")

        target = session["target"]
        emoji = check_word(guess, target)

        t = session["try"]

        session["grid"][t] = f"{t+1}.: {emoji}\n> {format_guess(guess)}"
        session["try"] += 1

        await session["msg"].edit(
            content = session["WordleMD"] + "\n".join(session["grid"]) + session["extra"]
        )

        if guess == target:
            session["done"] = True
            await session["msg"].edit(
                content= session["WordleMD"] + "\n".join(session["grid"]) + session["extra"]
                + f"\n\n# You won!\n({session['try']}/6){session['definition']}"
            )
            del wordle_sessions[user_id]
            return

        if session["try"] >= 6:
            session["done"] = True
            await session["msg"].edit(
                content = session["WordleMD"] + "\n".join(session["grid"]) + session["extra"]
                + f"\n\n# You lost!{session['definition']}"
            )

            await temp_msg(
                msg.channel,
                f"💀 You lost!{session['definition']}",
                5
            )

            del wordle_sessions[user_id]
            return

        return

    if content in servers[str(GUILD_ID)]["responseSettings"]["responses"]:
        szoveg = random.choice(servers[str(GUILD_ID)]["responseSettings"]["responses"])

        if "{user}" in szoveg:
            szoveg = szoveg.replace("{user}", msg.author.mention)

        print(f"""@{msg.author} used auto response.
| Cause: {msg.content}
| Response: {szoveg}""")

        await msg.channel.send(szoveg)

    await bot.process_commands(msg)

bot.run(TOKEN)

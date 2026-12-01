import json

import discord

from core import (
    BASE_DIR,
    bot,
    ensure_guild_config,
    get_guild_config,
    handle_reaction_role,
    join_default_voice_channel,
    send_log,
    send_startup_status_message,
)
from commands.funfact import daily_fact
from ui.views import PassphraseView


def load_activity_template() -> tuple[discord.Status, discord.Activity]:
    template_path = BASE_DIR / "activity_template.json"
    with template_path.open(encoding="utf-8") as template_file:
        template = json.load(template_file)

    if not isinstance(template, dict):
        raise ValueError("activity_template.json must contain a JSON object.")

    activity_types = {
        "playing": discord.ActivityType.playing,
        "streaming": discord.ActivityType.streaming,
        "listening": discord.ActivityType.listening,
        "watching": discord.ActivityType.watching,
        "competing": discord.ActivityType.competing,
    }
    activity_type_name = template.get("type", "listening")
    if (
        not isinstance(activity_type_name, str)
        or activity_type_name not in activity_types
    ):
        raise ValueError(
            "Activity type must be playing, streaming, listening, watching, "
            "or competing."
        )

    statuses = {
        "online": discord.Status.online,
        "idle": discord.Status.idle,
        "dnd": discord.Status.dnd,
        "invisible": discord.Status.invisible,
    }
    status_name = template.get("status", "online")
    if not isinstance(status_name, str) or status_name not in statuses:
        raise ValueError("Activity status must be online, idle, dnd, or invisible.")

    name = template.get("name")
    if not isinstance(name, str) or not name.strip() or len(name) > 128:
        raise ValueError("Activity name must contain 1-128 characters.")

    activity_options: dict[str, object] = {
        "type": activity_types[activity_type_name],
        "name": name,
    }
    for field in ("details", "state"):
        value = template.get(field, "")
        if not isinstance(value, str) or len(value) > 128:
            raise ValueError(f"Activity {field} must be a string up to 128 characters.")
        if value:
            activity_options[field] = value

    activity_url = template.get("url", "")
    if not isinstance(activity_url, str):
        raise ValueError("Activity URL must be a string.")
    if activity_type_name == "streaming":
        if not activity_url.startswith(("https://", "http://")):
            raise ValueError("Streaming activities require an HTTP or HTTPS URL.")
        activity_options["url"] = activity_url
    elif activity_url:
        raise ValueError("Only streaming activities can have a URL.")

    image_fields = {
        "large_image_asset": "large_image",
        "large_image_text": "large_text",
        "small_image_asset": "small_image",
        "small_image_text": "small_text",
    }
    assets: dict[str, str] = {}
    for template_field, activity_field in image_fields.items():
        value = template.get(template_field, "")
        if not isinstance(value, str):
            raise ValueError(f"{template_field} must be a string.")
        if value:
            assets[activity_field] = value

    if assets:
        if bot.application_id is None:
            raise ValueError("Bot application ID is not available for activity assets.")
        activity_options["assets"] = assets
        activity_options["application_id"] = bot.application_id

    return statuses[status_name], discord.Activity(**activity_options)


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if bot.user and payload.user_id == bot.user.id:
        return
    await handle_reaction_role(payload, add=True)


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if bot.user and payload.user_id == bot.user.id:
        return
    await handle_reaction_role(payload, add=False)


@bot.event
async def on_guild_join(guild: discord.Guild):
    ensure_guild_config(guild.id)


@bot.event
async def on_member_join(member: discord.Member):
    config = get_guild_config(member.guild.id)
    if config["logSettings"]["logTypes"].get("joinLeave", False):
        await send_log(member.guild.id, f"➡️ {member.mention} joined.")


@bot.event
async def on_member_remove(member: discord.Member):
    config = get_guild_config(member.guild.id)
    if config["logSettings"]["logTypes"].get("joinLeave", False):
        await send_log(member.guild.id, f"⬅️ {member} left.")


@bot.event
async def on_message_delete(message: discord.Message):
    if message.guild is None:
        return
    config = get_guild_config(message.guild.id)
    if not config["logSettings"]["logTypes"].get("messageDelete", False):
        return

    await send_log(
        message.guild.id,
        f"🗑 Message deleted\n\n"
        f"Author:\n{message.author}\n\n"
        f"Channel:\n{message.channel}\n\n"
        f"Content:\n{message.content}",
    )


@bot.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    if before.guild is None or before.content == after.content:
        return
    config = get_guild_config(before.guild.id)
    if not config["logSettings"]["logTypes"].get("messageEdit", False):
        return

    await send_log(
        before.guild.id,
        f"✏️ Message edited\n\n"
        f"Before:\n{before.content}\n\n"
        f"After:\n{after.content}",
    )


@bot.event
async def on_voice_state_update(
    member: discord.Member,
    before: discord.VoiceState,
    after: discord.VoiceState,
):
    config = get_guild_config(member.guild.id)
    if not config["logSettings"]["logTypes"].get("voiceStateUpdate", False):
        return

    if before.channel != after.channel:
        await send_log(
            member.guild.id,
            f"🔊 {member.mention}: {before.channel} → {after.channel}",
        )


@bot.event
async def on_ready():
    for guild in bot.guilds:
        ensure_guild_config(guild.id)

    print(f"Logged in as {bot.user}")
    activity_status, activity = load_activity_template()
    await bot.change_presence(status=activity_status, activity=activity)
    bot.add_view(PassphraseView())

    for guild in bot.guilds:
        try:
            await bot.tree.sync(guild=guild)
        except Exception as exc:
            print(f"Sync failed for guild {guild.id}: {exc}")

    try:
        await bot.tree.sync()
    except Exception as exc:
        print(f"Global sync failed: {exc}")

    print("Commands synced.")
    if not daily_fact.is_running():
        daily_fact.start()

    for guild in bot.guilds:
        try:
            await join_default_voice_channel(guild.id)
        except Exception as exc:
            print(f"Default voice join failed for guild {guild.id}: {exc}")

    await send_startup_status_message()

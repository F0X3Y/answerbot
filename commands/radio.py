import discord
from discord import app_commands

from core import (
    SUPERUSER_ID,
    bot,
    ensure_connected,
    get_guild_config,
    save_guild_config,
    start_stream,
    stop_radio,
)


@bot.tree.command(
    name="join",
    description="Make the bot join your current voice channel.",
)
async def join(interaction: discord.Interaction):
    if interaction.guild is None:
        return
    config = get_guild_config(interaction.guild.id)
    if not config.get("radioSettings", {}).get("feature", True):
        await interaction.response.send_message(
            "Radio is disabled in this server.",
            ephemeral=True,
        )
        return
    if not interaction.user.voice or not interaction.user.voice.channel:
        await interaction.response.send_message(
            "Join a voice channel first.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(ephemeral=True)
    target_channel = interaction.user.voice.channel
    await ensure_connected(target_channel)
    await interaction.followup.send(
        f"Joined **{target_channel.name}**.",
        ephemeral=True,
    )


@bot.tree.command(name="addradio", description="Add custom radio")
async def addradio(interaction: discord.Interaction, name: str, url: str):
    if interaction.guild is None:
        return
    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):
        await interaction.response.send_message(
            "Missing permission.", ephemeral=True
        )
        return

    config = get_guild_config(interaction.guild.id)
    radios = config["radioSettings"]["radioChannels"]
    radios[name] = url
    config["radioSettings"]["radioChannels"] = radios
    save_guild_config(interaction.guild.id, config)
    await interaction.response.send_message(
        f"✅ Added radio: **{name}**", ephemeral=True
    )


@app_commands.describe(
    channel_name="Optional radio station name from the configured list.",
    voice_channel="Optional voice channel to use for the radio.",
)
@bot.tree.command(
    name="radio",
    description="Join a configured voice channel and play a radio stream.",
)
async def radio(
    interaction: discord.Interaction,
    channel_name: str = "",
    voice_channel: discord.VoiceChannel | None = None,
):
    if interaction.guild is None:
        return
    guild_id = interaction.guild.id
    config = get_guild_config(guild_id)
    radio_settings = config.get("radioSettings", {})
    if not radio_settings.get("feature", True):
        await interaction.response.send_message(
            "Radio is disabled in this server.",
            ephemeral=True,
        )
        return
    radio_channels = radio_settings.get("radioChannels", {})
    if not radio_channels:
        await interaction.response.send_message(
            "No radio channels are configured for this server.",
            ephemeral=True,
        )
        return

    if voice_channel is not None:
        config["radioSettings"]["defaultRadioChannelID"] = voice_channel.id
        save_guild_config(guild_id, config)

    selected_name = channel_name or next(iter(radio_channels))
    if selected_name not in radio_channels:
        await interaction.response.send_message(
            "That radio station is not configured.",
            ephemeral=True,
        )
        return

    target_channel_id = config.get("radioSettings", {}).get(
        "defaultRadioChannelID"
    )
    target_channel = (
        interaction.guild.get_channel(target_channel_id)
        if target_channel_id
        else None
    )
    if not isinstance(target_channel, discord.VoiceChannel):
        await interaction.response.send_message(
            "Please configure a default radio voice channel for this server.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(ephemeral=True)
    voice_client = await ensure_connected(target_channel)
    await start_stream(
        guild_id,
        voice_client,
        radio_channels[selected_name],
    )
    await interaction.followup.send(
        f"Playing radio station **{selected_name}** in "
        f"**{target_channel.name}**.",
        ephemeral=True,
    )


@bot.tree.command(
    name="stop",
    description="Stop the radio stream and return to the default voice channel.",
)
async def stop(interaction: discord.Interaction):
    if interaction.guild is None:
        return
    guild_id = interaction.guild.id
    await interaction.response.defer(ephemeral=True)
    await stop_radio(guild_id)
    await interaction.followup.send(
        "Radio stopped and the bot returned to the default voice channel "
        "if one is configured.",
        ephemeral=True,
    )

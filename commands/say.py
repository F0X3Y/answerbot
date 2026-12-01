import discord
from discord import app_commands

from core import (
    SUPERUSER_ID,
    command_enabled,
    command_mod_only,
    user_has_staff_role,
)


def setup_say(bot):
    @app_commands.describe(
        text="Text to say with someone",
        user="To say the text with",
        bot_fooler=(
            "Whether to set the name of the webhook as the user name "
            "or the display name."
        ),
    )
    @bot.tree.command(name="say", description="Say something with someone!")
    async def say(
        interaction: discord.Interaction,
        user: discord.Member,
        text: str,
        bot_fooler: bool = False,
    ):
        guild_id = interaction.guild_id
        if not guild_id or not command_enabled(guild_id, "sayCommand"):
            await interaction.response.send_message(
                "This command is disabled here.",
                ephemeral=True,
            )
            return
        if command_mod_only(guild_id, "sayCommand") and not user_has_staff_role(
            interaction.user, guild_id
        ):
            await interaction.response.send_message(
                "You need a configured staff role to use this command.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        channel = interaction.channel
        if channel is None:
            return

        hooks = await channel.webhooks()
        webhook = discord.utils.get(hooks, name="say-webhook")
        if webhook is None:
            webhook = await channel.create_webhook(name="say-webhook")

        fake_username = user.display_name if not bot_fooler else user.name
        await webhook.send(
            content=text,
            username=fake_username,
            avatar_url=user.display_avatar.url,
        )
        await webhook.delete()
        await interaction.followup.send(
            f"Sent in the name of **{user.display_name}** ({fake_username})",
            ephemeral=True,
        )

    @app_commands.describe(
        text="Text to say with someone",
        name="Name of the user",
        pfp="The profile picture",
    )
    @bot.tree.command(
        name="csay",
        description="Custom variation of the /say command.",
    )
    async def csay(
        interaction: discord.Interaction,
        text: str,
        name: str,
        pfp: str = (
            "https://encrypted-tbn0.gstatic.com/images?"
            "q=tbn:ANd9GcTNt6o1HkBybDyHcmd3UlFVaqdW8q9MADWVtNvYeSYYOQ&s=10"
        ),
    ):
        guild_id = interaction.guild_id
        if not guild_id or not command_enabled(guild_id, "csayCommand"):
            await interaction.response.send_message(
                "This command is disabled here.",
                ephemeral=True,
            )
            return
        if command_mod_only(guild_id, "csayCommand") and not user_has_staff_role(
            interaction.user, guild_id
        ):
            await interaction.response.send_message(
                "You need a configured staff role to use this command.",
                ephemeral=True,
            )
            return
        if interaction.user.id != SUPERUSER_ID:
            await interaction.response.send_message(
                "You can't use this command.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        channel = interaction.channel
        if channel is None:
            return

        hooks = await channel.webhooks()
        webhook = discord.utils.get(hooks, name="say-webhook")
        if webhook is None:
            webhook = await channel.create_webhook(name="say-webhook")
        await webhook.send(content=text, username=name, avatar_url=pfp)
        await webhook.delete()
        await interaction.followup.send(
            f"Sent in the name of **{name}**",
            ephemeral=True,
        )

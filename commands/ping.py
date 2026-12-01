import discord

from core import (
    command_enabled,
    command_mod_only,
    user_has_staff_role,
)

def setup_ping(bot):
    @bot.tree.command(name="ping", description="Pingipong!")
    async def ping(interaction: discord.Interaction):
        guild_id = interaction.guild_id
        if not guild_id or not command_enabled(guild_id, "ping"):
            await interaction.response.send_message(
                "This command is disabled here.",
                ephemeral=True,
            )
            return

        if command_mod_only(guild_id, "ping") and not user_has_staff_role(
            interaction.user,
            guild_id,
        ):
            await interaction.response.send_message(
                "You need a configured staff role to use this command.",
                ephemeral=True,
            )
            return

        await interaction.response.send_message(
            f":ping_pong: Pong!\nMy latency: **{round(bot.latency * 1000)} ms**"
        )

import discord
from discord import app_commands
from datetime import datetime
from discord.ext import tasks

from core import command_enabled, command_mod_only, send_fact, user_has_staff_role


def setup_funfact(bot):
    @app_commands.describe(
        send_image="Whether to try to send an image with the fact. (uses credits)"
    )
    @bot.tree.command(name="funfact", description="Sends a fun fact to the current channel.")
    async def funfact(interaction: discord.Interaction, send_image: bool = False):
        guild_id = interaction.guild_id
        if not guild_id or not command_enabled(guild_id, "funfactCommand"):
            await interaction.response.send_message("This command is disabled here.", ephemeral=True)
            return
        if (command_mod_only(guild_id, "funfactCommand") and 
            not user_has_staff_role(interaction.user, guild_id)):
            await interaction.response.send_message(
                "You need a configured staff role to use this command.", ephemeral=True
            )
            return
        await interaction.response.defer()
        await send_fact(send_image, interaction.followup.send)
        await interaction.followup.send(
            f"Funfact sent {'with' if send_image else 'without'} picture.",
            ephemeral=True
        )


@tasks.loop(hours=1)
async def daily_fact():
    if datetime.now().hour == 12:
        await send_fact(True)

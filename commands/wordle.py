import random

import discord
from discord import app_commands

from core import (
    WORDLE_HEADER,
    command_enabled,
    command_mod_only,
    get_meaning,
    user_has_staff_role,
)


def setup_wordle(bot, possible_words, wordle_sessions):
    @app_commands.describe(
        include_word="Show the word as a spoiler if you want to have a peek.",
        show_hint="Shows a vowel and a consonant.",
    )
    @bot.tree.command(name="wordlet", description="Wordle Training")
    async def wordlet(
        interaction: discord.Interaction,
        include_word: bool = False,
        show_hint: bool = False,
    ):
        guild_id = interaction.guild_id
        if not guild_id or not command_enabled(guild_id, "wordletCommand"):
            await interaction.response.send_message(
                "This command is disabled here.",
                ephemeral=True,
            )
            return

        if command_mod_only(
            guild_id,
            "wordletCommand",
        ) and not user_has_staff_role(interaction.user, guild_id):
            await interaction.response.send_message(
                "You need a configured staff role to use this command.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        target = random.choice(possible_words).lower()
        vowels = ["a", "á", "e", "é", "i", "í", "o", "ó", "ö", "ő", "u", "ú", "ü", "ű", "y"]
        vowel = "No vowel."
        consonant = "No consonant."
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

        definition = (
            f"\n\nSolution: **{target.upper()}**\n"
            f"```yaml\n{await get_meaning(target)}```"
        )
        grid = [
            "1.: ⬜⬜⬜⬜⬜",
            "2.: ⬜⬜⬜⬜⬜",
            "3.: ⬜⬜⬜⬜⬜",
            "4.: ⬜⬜⬜⬜⬜",
            "5.: ⬜⬜⬜⬜⬜",
            "6.: ⬜⬜⬜⬜⬜",
        ]
        message = await interaction.channel.send(
            WORDLE_HEADER + "\n".join(grid) + extra
        )
        wordle_sessions[(guild_id, interaction.user.id)] = {
            "msg": message,
            "target": target,
            "grid": grid,
            "try": 0,
            "done": False,
            "extra": extra,
            "definition": definition,
        }
        await interaction.followup.send(
            "Start! Írj 5 betűs szót!.\n"
            "> This is a wordle trainer!\n"
            "> `stop` to stop the game.\n"
            "> You have 6 guesses!",
            ephemeral=True,
        )

import random

import discord

from core import (
    automod_check,
    bot,
    check_count_word,
    check_word,
    format_guess,
    get_guild_config,
    possibleW,
    rsz,
    temp_msg,
    validW,
    WORDLE_HEADER,
    wordle_sessions,
)


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or message.guild is None:
        return

    if await automod_check(message):
        return

    await check_count_word(message)

    session_key = (message.guild.id, message.author.id)
    if session_key in wordle_sessions:
        session = wordle_sessions[session_key]
        if session["done"]:
            return

        guess = message.content.lower()

        if guess == "stop":
            try:
                await message.delete()
            except Exception:
                pass
            del wordle_sessions[session_key]
            await session["msg"].edit(
                content=WORDLE_HEADER
                + "\n".join(session["grid"])
                + session["extra"]
                + f"\n\n# 🛑 Wordle stopped!{session['definition']}"
            )
            return

        if guess not in validW and guess not in possibleW:
            if len(guess) == 5:
                try:
                    await message.delete()
                except Exception:
                    pass
            await temp_msg(message.channel, "❌ Not a valid 5 letter word!")
            return

        try:
            await message.delete()
        except Exception:
            pass

        result = check_word(guess, session["target"])
        guess_index = session["try"]
        session["grid"][guess_index] = (
            f"{guess_index + 1}.: {result}\n> {format_guess(guess)}"
        )
        session["try"] += 1
        board = (
            WORDLE_HEADER
            + "\n".join(session["grid"])
            + session["extra"]
        )
        await session["msg"].edit(content=board)

        if guess == session["target"]:
            session["done"] = True
            await session["msg"].edit(
                content=board
                + f"\n\n# You won!\n({session['try']}/6)"
                + session["definition"]
            )
            del wordle_sessions[session_key]
            return

        if session["try"] >= 6:
            session["done"] = True
            await session["msg"].edit(
                content=board + f"\n\n# You lost!{session['definition']}"
            )
            await temp_msg(
                message.channel,
                f"💀 You lost!{session['definition']}",
                5,
            )
            del wordle_sessions[session_key]
            return

        return

    config = get_guild_config(message.guild.id)
    response_settings = config.get("responseSettings", {})
    if response_settings.get("feature", True):
        responses = response_settings.get("responses", {})
        text = rsz(message.content.lower())
        if text in responses:
            response = random.choice(responses[text])
            if "{user}" in response:
                response = response.replace("{user}", message.author.mention)
            print(
                f"@{message.author} used auto response.\n"
                f"| Cause: {message.content}\n"
                f"| Response: {response}"
            )
            await message.channel.send(response)

    await bot.process_commands(message)

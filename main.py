import atexit

import discord

import core
import commands.admin
import commands.radio
from commands.funfact import setup_funfact
from commands.info import setup_info
from commands.misc import setup_misc
from commands.ping import setup_ping
from commands.say import setup_say
from commands.wordle import setup_wordle
import events.handlers
import events.messages

setup_funfact(core.bot)
setup_info(core.bot)
setup_ping(core.bot)
setup_misc(core.bot)
setup_say(core.bot)
setup_wordle(
    core.bot,
    core.possibleW,
    core.wordle_sessions,
)


if __name__ == "__main__":
    if not core.TOKEN:
        raise RuntimeError("Set TOKEN in the project .env file before starting the bot.")
    atexit.register(core.goodbye)
    try:
        core.bot.run(core.TOKEN)
    except discord.LoginFailure:
        raise SystemExit(
            "Discord rejected the bot token. In the Discord Developer Portal, "
            "reset the token under your application's Bot settings, replace "
            "TOKEN in the project .env file, and try again. Do not share the token."
        ) from None

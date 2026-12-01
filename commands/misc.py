from core import SUPERUSER_ID


def setup_misc(bot):
    @bot.command()
    async def sync(ctx):
        if ctx.author.id != SUPERUSER_ID:
            return
        await bot.tree.sync()
        await ctx.send("Commands synced!")

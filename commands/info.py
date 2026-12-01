import discord

from core import (
    command_enabled,
    command_mod_only,
    get_guild_config,
    user_has_staff_role,
)


def setup_info(bot):
    @bot.tree.command(
        name="info",
        description="Some information about this server.",
    )
    async def info(interaction: discord.Interaction):
        guild_id = interaction.guild_id
        if not guild_id or not command_enabled(guild_id, "infoCommand"):
            await interaction.response.send_message(
                "This command is disabled here.",
                ephemeral=True,
            )
            return

        if command_mod_only(guild_id, "infoCommand") and not user_has_staff_role(
            interaction.user,
            guild_id,
        ):
            await interaction.response.send_message(
                "You need a configured staff role to use this command.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True)
        settings = get_guild_config(guild_id).get("infoSettings", {})
        embed = discord.Embed(
            title=settings.get("title", "Server information"),
            description=settings.get(
                "description",
                "Information about this server.",
            ),
            color=discord.Color(int(settings.get("color", 0x5865F2))),
        )
        author_name = settings.get("authorName")
        author_icon_url = settings.get("authorIconURL")
        if author_name:
            embed.set_author(
                name=author_name,
                icon_url=author_icon_url or None,
            )

        for index in (1, 2):
            field_title = settings.get(f"field{index}Title")
            field_text = settings.get(f"field{index}Text")
            if field_title and field_text:
                embed.add_field(
                    name=field_title,
                    value=field_text,
                    inline=False,
                )

        footer = settings.get("footerText")
        footer_icon_url = settings.get("footerIconURL")
        image_url = settings.get("imageURL")
        thumbnail_url = settings.get("thumbnailURL")
        if footer:
            embed.set_footer(
                text=footer,
                icon_url=footer_icon_url or None,
            )
        if image_url:
            embed.set_image(url=image_url)
        if thumbnail_url:
            embed.set_thumbnail(url=thumbnail_url)
        await interaction.followup.send(embed=embed, ephemeral=True)

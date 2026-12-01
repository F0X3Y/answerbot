import discord
from discord import app_commands
import re
from urllib.parse import urlsplit

from core import (
    SUPERUSER_ID,
    bot,
    conn,
    cursor,
    default_config,
    get_guild_config,
    parse_message_link,
    rsz,
    save_guild_config,
    stop_radio,
)
from ui.views import CountWordModal, PassphraseConfigView


@bot.tree.command(
    name="configpf",
    description="Configure passphrase verification"
)
async def configpf(
    interaction: discord.Interaction
):

    if not interaction.guild:
        return


    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return


    await interaction.response.send_message(
        "Configure passphrase:",
        view=PassphraseConfigView(),
        ephemeral=True
    )
@bot.tree.command(
    name="countaword",
    description="Configure word counter"
)
async def countaword(
    interaction: discord.Interaction
):

    if not interaction.guild:
        return


    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return


    await interaction.response.send_modal(
        CountWordModal()
    )
@bot.tree.command(
    name="reactionrole",
    description="Create a reaction role."
)


@app_commands.describe(

    message="Message link",

    emoji="Reaction emoji",

    role="Role to give"

)


async def reactionrole(

    interaction:discord.Interaction,

    message:str,

    emoji:str,

    role:discord.Role

):


    if not interaction.guild:
        return



    if not (
        interaction.user.guild_permissions.manage_roles
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True
        )

        return



    data = parse_message_link(
        message
    )


    if data is None:

        await interaction.response.send_message(
            "Invalid message link.",
            ephemeral=True
        )

        return



    if data["guild"] != interaction.guild.id:

        await interaction.response.send_message(
            "Message is not from this server.",
            ephemeral=True
        )

        return



    channel = interaction.guild.get_channel(
        data["channel"]
    )


    if channel is None:

        await interaction.response.send_message(
            "Channel not found.",
            ephemeral=True
        )

        return



    try:

        msg = await channel.fetch_message(
            data["message"]
        )


        await msg.add_reaction(
            emoji
        )


    except Exception as e:

        await interaction.response.send_message(
            f"Error: {e}",
            ephemeral=True
        )

        return




    cursor.execute(

        """

        INSERT INTO reaction_roles

        (

        guild_id,

        channel_id,

        message_id,

        emoji,

        role_id

        )

        VALUES (?,?,?,?,?)


        ON CONFLICT(
            guild_id,
            message_id,
            emoji
        )

        DO UPDATE SET

        role_id=excluded.role_id

        """,

        (

            interaction.guild.id,

            data["channel"],

            data["message"],

            emoji,

            role.id

        )

    )


    conn.commit()



    await interaction.response.send_message(
        "✅ Reaction role created.",
        ephemeral=True
    )
@bot.tree.command(
    name="automod",
    description="Configure automod."
)


@app_commands.describe(

    enabled="Enable automod",

    blocked_words="Words separated by commas",

    spam_count="Messages before spam",

    spam_seconds="Time window",

    timeout="Timeout minutes",

    invite_links="Block invites"

)


async def automod(

    interaction:discord.Interaction,

    enabled:bool,

    blocked_words:str="",

    spam_count:int=5,

    spam_seconds:int=8,

    timeout:int=10,

    invite_links:bool=True

):


    if not interaction.guild:
        return



    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):

        await interaction.response.send_message(

            "Missing permission.",

            ephemeral=True

        )

        return




    config = get_guild_config(

        interaction.guild.id

    )



    config["autoModSettings"] = {


        "feature":
            enabled,


        "spamFeature":
            True,


        "spamCount":
            spam_count,


        "spamSeconds":
            spam_seconds,


        "timeoutMinutes":
            timeout,


        "deleteMessage":
            True,


        "warnUser":
            True,


        "inviteLinks":
            invite_links,


        "blockedWords":

            [

                x.strip()

                for x in blocked_words.split(",")

                if x.strip()

            ],


        "exemptStaff":
            True

    }



    save_guild_config(

        interaction.guild.id,

        config

    )



    await interaction.response.send_message(

        "✅ Automod updated.",

        ephemeral=True

    )


async def require_server_admin(interaction: discord.Interaction) -> bool:
    if interaction.guild is None:
        await interaction.response.send_message(
            "This command can only be used in a server.",
            ephemeral=True,
        )
        return False

    if not (
        interaction.user.guild_permissions.manage_guild
        or interaction.user.id == SUPERUSER_ID
    ):
        await interaction.response.send_message(
            "Missing permission.",
            ephemeral=True,
        )
        return False

    return True


@bot.tree.command(
    name="commandconfig",
    description="Enable or restrict a bot command in this server.",
)
@app_commands.choices(
    command=[
        app_commands.Choice(name="Say", value="sayCommand"),
        app_commands.Choice(name="Custom say", value="csayCommand"),
        app_commands.Choice(name="Fun fact", value="funfactCommand"),
        app_commands.Choice(name="Info", value="infoCommand"),
        app_commands.Choice(name="Ping", value="ping"),
        app_commands.Choice(name="Wordle", value="wordletCommand"),
    ]
)
@app_commands.describe(
    command="Command to configure",
    enabled="Whether the command can be used",
    mod_only="Whether staff roles are required (leave unchanged if omitted)",
)
async def commandconfig(
    interaction: discord.Interaction,
    command: app_commands.Choice[str],
    enabled: bool,
    mod_only: bool | None = None,
):
    if not await require_server_admin(interaction):
        return

    config = get_guild_config(interaction.guild.id)
    command_settings = config.setdefault("commandSettings", {})
    settings = command_settings.setdefault(
        command.value,
        {"feature": True, "modonly": False},
    )
    settings["feature"] = enabled
    if mod_only is not None:
        settings["modonly"] = mod_only

    save_guild_config(interaction.guild.id, config)
    restriction = (
        f", staff-only: {str(settings['modonly']).lower()}"
        if mod_only is not None
        else ""
    )
    await interaction.response.send_message(
        f"✅ {command.name} enabled: {str(enabled).lower()}{restriction}.",
        ephemeral=True,
    )


@bot.tree.command(
    name="featureconfig",
    description="Enable or disable a server feature.",
)
@app_commands.choices(
    feature=[
        app_commands.Choice(name="Auto responses", value="responses"),
        app_commands.Choice(name="Automod", value="automod"),
        app_commands.Choice(name="Radio", value="radio"),
        app_commands.Choice(name="Logging", value="logging"),
        app_commands.Choice(name="Status messages", value="status"),
        app_commands.Choice(name="Passphrase verification", value="passphrase"),
        app_commands.Choice(name="Word counter", value="word_counter"),
        app_commands.Choice(name="Reaction roles", value="reaction_roles"),
    ]
)
async def featureconfig(
    interaction: discord.Interaction,
    feature: app_commands.Choice[str],
    enabled: bool,
):
    if not await require_server_admin(interaction):
        return

    config = get_guild_config(interaction.guild.id)
    paths = {
        "responses": ("responseSettings", "feature"),
        "automod": ("autoModSettings", "feature"),
        "radio": ("radioSettings", "feature"),
        "logging": ("logSettings", "feature"),
        "status": ("statusChannelSettings", "feature"),
        "passphrase": ("passPhraseSettings", "feature"),
        "word_counter": ("featureSettings", "wordCounter"),
        "reaction_roles": ("featureSettings", "reactionRoles"),
    }
    section, key = paths[feature.value]
    config.setdefault(section, {})[key] = enabled
    save_guild_config(interaction.guild.id, config)
    if feature.value == "radio" and not enabled:
        await stop_radio(interaction.guild.id)
    await interaction.response.send_message(
        f"✅ {feature.name} {'enabled' if enabled else 'disabled'}.",
        ephemeral=True,
    )


@bot.tree.command(
    name="setinfo",
    description="Customize this server's /info embed.",
)
@app_commands.describe(
    title="Embed title (up to 256 characters)",
    description="Embed description (up to 4096 characters)",
    color="Six-digit hex color, with or without #",
    author_name="Embed author name",
    author_icon_url="Embed author icon URL",
    footer="Footer text; use an empty value to clear it",
    footer_icon_url="Embed footer icon URL",
    image_url="Image URL; use an empty value to clear it",
    thumbnail_url="Thumbnail URL; use an empty value to clear it",
    field1_title="First field title",
    field1_text="First field text",
    field2_title="Second field title",
    field2_text="Second field text",
    reset="Reset this server's /info embed to defaults",
)
async def setinfo(
    interaction: discord.Interaction,
    title: str | None = None,
    description: str | None = None,
    color: str | None = None,
    author_name: str | None = None,
    author_icon_url: str | None = None,
    footer: str | None = None,
    footer_icon_url: str | None = None,
    image_url: str | None = None,
    thumbnail_url: str | None = None,
    field1_title: str | None = None,
    field1_text: str | None = None,
    field2_title: str | None = None,
    field2_text: str | None = None,
    reset: bool = False,
):
    if not await require_server_admin(interaction):
        return

    if reset:
        settings = default_config()["infoSettings"]
    else:
        values = {
            "title": title,
            "description": description,
            "authorName": author_name,
            "authorIconURL": author_icon_url,
            "footerText": footer,
            "footerIconURL": footer_icon_url,
            "imageURL": image_url,
            "thumbnailURL": thumbnail_url,
            "field1Title": field1_title,
            "field1Text": field1_text,
            "field2Title": field2_title,
            "field2Text": field2_text,
        }
        if color is not None:
            normalized_color = color[1:] if color.startswith("#") else color
            if not re.fullmatch(r"[0-9a-fA-F]{6}", normalized_color):
                await interaction.response.send_message(
                    "Color must be a six-digit hex value, such as `5865F2`.",
                    ephemeral=True,
                )
                return
            values["color"] = int(normalized_color, 16)

        if all(value is None for value in values.values()):
            await interaction.response.send_message(
                "Provide at least one setting, or set `reset` to true.",
                ephemeral=True,
            )
            return

        for key, value in values.items():
            if value is None:
                continue
            if key == "title" and len(value) > 256:
                await interaction.response.send_message(
                    "Title must be 256 characters or fewer.",
                    ephemeral=True,
                )
                return
            if key == "description" and len(value) > 4096:
                await interaction.response.send_message(
                    "Description must be 4096 characters or fewer.",
                    ephemeral=True,
                )
                return
            if key == "footerText" and len(value) > 2048:
                await interaction.response.send_message(
                    "Footer must be 2048 characters or fewer.",
                    ephemeral=True,
                )
                return
            if key == "authorName" and len(value) > 256:
                await interaction.response.send_message(
                    "Author name must be 256 characters or fewer.",
                    ephemeral=True,
                )
                return
            if key in {"field1Title", "field2Title"} and len(value) > 256:
                await interaction.response.send_message(
                    "Field titles must be 256 characters or fewer.",
                    ephemeral=True,
                )
                return
            if key in {"field1Text", "field2Text"} and len(value) > 1024:
                await interaction.response.send_message(
                    "Field text must be 1024 characters or fewer.",
                    ephemeral=True,
                )
                return
            if key in {
                "authorIconURL",
                "footerIconURL",
                "imageURL",
                "thumbnailURL",
            } and value:
                parsed_url = urlsplit(value)
                if (
                    len(value) > 2048
                    or parsed_url.scheme not in {"http", "https"}
                    or not parsed_url.netloc
                ):
                    await interaction.response.send_message(
                        f"{key} must be a valid HTTP or HTTPS URL.",
                        ephemeral=True,
                    )
                    return

        config = get_guild_config(interaction.guild.id)
        settings = config.setdefault("infoSettings", default_config()["infoSettings"])
        settings.update(
            {
                key: value
                for key, value in values.items()
                if value is not None
            }
        )

    config = get_guild_config(interaction.guild.id)
    config["infoSettings"] = settings
    save_guild_config(interaction.guild.id, config)
    await interaction.response.send_message(
        "✅ This server's /info embed was updated.",
        ephemeral=True,
    )


@bot.tree.command(
    name="responseconfig",
    description="Add or remove an auto-response trigger for this server.",
)
@app_commands.choices(
    action=[
        app_commands.Choice(name="Add response", value="add"),
        app_commands.Choice(name="Remove trigger", value="remove"),
    ]
)
@app_commands.describe(
    action="Whether to add a response or remove a trigger",
    trigger="Exact message text that triggers the response",
    reply="Response text (required when adding)",
)
async def responseconfig(
    interaction: discord.Interaction,
    action: app_commands.Choice[str],
    trigger: str,
    reply: str | None = None,
):
    if not await require_server_admin(interaction):
        return

    normalized_trigger = rsz(trigger.lower())
    if not normalized_trigger or len(normalized_trigger) > 100:
        await interaction.response.send_message(
            "Trigger must contain 1–100 characters.",
            ephemeral=True,
        )
        return

    config = get_guild_config(interaction.guild.id)
    response_settings = config.setdefault(
        "responseSettings",
        {"feature": True, "responses": {}},
    )
    responses = response_settings.setdefault("responses", {})

    if action.value == "add":
        if not reply:
            await interaction.response.send_message(
                "Provide a reply when adding a trigger.",
                ephemeral=True,
            )
            return
        if len(reply) > 2000:
            await interaction.response.send_message(
                "Response must be 2000 characters or fewer.",
                ephemeral=True,
            )
            return
        replies = responses.setdefault(normalized_trigger, [])
        if reply not in replies:
            replies.append(reply)
        result = "✅ Auto-response added."
    else:
        if normalized_trigger not in responses:
            await interaction.response.send_message(
                "That trigger is not configured in this server.",
                ephemeral=True,
            )
            return
        del responses[normalized_trigger]
        result = "✅ Auto-response trigger removed."

    config["responseSettings"] = response_settings
    save_guild_config(interaction.guild.id, config)
    await interaction.response.send_message(result, ephemeral=True)


@bot.tree.command(
    name="logconfig",
    description="Configure this server's event logging.",
)
@app_commands.describe(
    enabled="Enable or disable logging",
    channel="Channel where logs are sent",
    join_leave="Log member joins and leaves",
    message_delete="Log deleted messages",
    message_edit="Log edited messages",
    voice_state_update="Log voice channel changes",
    clear_channel="Remove the configured log channel",
)
async def logconfig(
    interaction: discord.Interaction,
    enabled: bool | None = None,
    channel: discord.TextChannel | None = None,
    join_leave: bool | None = None,
    message_delete: bool | None = None,
    message_edit: bool | None = None,
    voice_state_update: bool | None = None,
    clear_channel: bool = False,
):
    if not await require_server_admin(interaction):
        return

    if (
        enabled is None
        and channel is None
        and join_leave is None
        and message_delete is None
        and message_edit is None
        and voice_state_update is None
        and not clear_channel
    ):
        await interaction.response.send_message(
            "Provide at least one setting to change.",
            ephemeral=True,
        )
        return

    config = get_guild_config(interaction.guild.id)
    settings = config.setdefault(
        "logSettings",
        {"feature": False, "logChannel": None, "logTypes": {}},
    )
    log_types = settings.setdefault("logTypes", {})
    if channel is not None:
        settings["logChannel"] = channel.id
    if clear_channel:
        settings["logChannel"] = None
    for key, value in (
        ("joinLeave", join_leave),
        ("messageDelete", message_delete),
        ("messageEdit", message_edit),
        ("voiceStateUpdate", voice_state_update),
    ):
        if value is not None:
            log_types[key] = value
    if enabled is not None:
        if enabled and not settings.get("logChannel"):
            await interaction.response.send_message(
                "Choose a log channel before enabling logging.",
                ephemeral=True,
            )
            return
        settings["feature"] = enabled

    config["logSettings"] = settings
    save_guild_config(interaction.guild.id, config)
    await interaction.response.send_message(
        "✅ Logging settings updated.",
        ephemeral=True,
    )


@bot.tree.command(
    name="statusconfig",
    description="Configure this server's startup status messages.",
)
@app_commands.describe(
    enabled="Enable or disable status messages",
    channel="Channel where status messages are sent",
    clear_channel="Remove the configured status channel",
)
async def statusconfig(
    interaction: discord.Interaction,
    enabled: bool | None = None,
    channel: discord.TextChannel | None = None,
    clear_channel: bool = False,
):
    if not await require_server_admin(interaction):
        return

    if enabled is None and channel is None and not clear_channel:
        await interaction.response.send_message(
            "Provide at least one setting to change.",
            ephemeral=True,
        )
        return

    config = get_guild_config(interaction.guild.id)
    settings = config.setdefault(
        "statusChannelSettings",
        {"feature": False, "statusChannelID": None},
    )
    if channel is not None:
        settings["statusChannelID"] = channel.id
    if clear_channel:
        settings["statusChannelID"] = None
    if enabled is not None:
        if enabled and not settings.get("statusChannelID"):
            await interaction.response.send_message(
                "Choose a status channel before enabling status messages.",
                ephemeral=True,
            )
            return
        settings["feature"] = enabled

    config["statusChannelSettings"] = settings
    save_guild_config(interaction.guild.id, config)
    await interaction.response.send_message(
        "✅ Status message settings updated.",
        ephemeral=True,
    )


@bot.tree.command(
    name="staffrole",
    description="Add or remove a staff role used by restricted commands.",
)
async def staffrole(
    interaction: discord.Interaction,
    role: discord.Role,
    enabled: bool,
):
    if not await require_server_admin(interaction):
        return

    config = get_guild_config(interaction.guild.id)
    roles = set(config.get("staffRoles", []))
    if enabled:
        roles.add(role.id)
    else:
        roles.discard(role.id)
    config["staffRoles"] = sorted(roles)
    save_guild_config(interaction.guild.id, config)
    await interaction.response.send_message(
        f"✅ Staff role **{role.name}** {'added' if enabled else 'removed'}.",
        ephemeral=True,
    )

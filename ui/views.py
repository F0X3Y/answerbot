import discord

from core import (
    FFMPEG_PATH,
    conn,
    cursor,
    get_guild_config,
    get_radios,
    save_guild_config,
)


class PassphraseConfigView(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=300)

        self.channel = None
        self.role = None


        self.add_item(
            ChannelSelectMenu(self)
        )

        self.add_item(
            RoleSelectMenu(self)
        )

        self.add_item(
            ContinueButton(self)
        )
class ChannelSelectMenu(discord.ui.ChannelSelect):

    def __init__(self, view):

        super().__init__(
            placeholder="Select verification channel",
            channel_types=[
                discord.ChannelType.text
            ]
        )

        self.config_view = view



    async def callback(
        self,
        interaction: discord.Interaction
    ):

        self.config_view.channel = self.values[0]

        await interaction.response.defer()
class RoleSelectMenu(discord.ui.RoleSelect):

    def __init__(self, view):

        super().__init__(
            placeholder="Select verified role"
        )

        self.config_view = view



    async def callback(
        self,
        interaction: discord.Interaction
    ):

        self.config_view.role = self.values[0]

        await interaction.response.defer()
class ContinueButton(discord.ui.Button):

    def __init__(self, view):

        super().__init__(
            label="Continue",
            style=discord.ButtonStyle.success
        )

        self.config_view = view



    async def callback(
        self,
        interaction: discord.Interaction
    ):


        if self.config_view.channel is None:

            await interaction.response.send_message(
                "❌ Select a channel first.",
                ephemeral=True
            )

            return



        if self.config_view.role is None:

            await interaction.response.send_message(
                "❌ Select a role first.",
                ephemeral=True
            )

            return



        await interaction.response.send_modal(
            PassphraseTextModal(
                self.config_view.channel.id,
                self.config_view.role.id
            )
        )
class PassphraseTextModal(
    discord.ui.Modal,
    title="Passphrase Configuration"
):


    passphrase = discord.ui.TextInput(
        label="Passphrase",
        placeholder="Secret code",
        required=True,
        max_length=100
    )


    embed_title = discord.ui.TextInput(
        label="Embed title",
        placeholder="Verification",
        required=False
    )


    embed_text = discord.ui.TextInput(
        label="Embed text",
        placeholder="Írd be a passphrase-t.",
        required=False,
        style=discord.TextStyle.paragraph
    )



    def __init__(
        self,
        channel_id,
        role_id
    ):

        super().__init__()

        self.channel_id = channel_id
        self.role_id = role_id



    async def on_submit(
        self,
        interaction: discord.Interaction
    ):


        guild = interaction.guild


        if guild is None:
            return



        config = get_guild_config(
            guild.id
        )


        config["passPhraseSettings"] = {

            "feature": True,

            "channelID":
                self.channel_id,

            "passPhrase":
                self.passphrase.value,

            "verifiedRoleID":
                self.role_id,


            "embedTitle":
                self.embed_title.value
                or
                "Verification",


            "embedText":
                self.embed_text.value
                or
                "Írd be a passphrase-t."

        }



        save_guild_config(
            guild.id,
            config
        )



        await send_passphrase_embed(
            guild
        )



        await interaction.response.send_message(
            "✅ Passphrase configured!",
            ephemeral=True
        )
class PassphraseModal(
    discord.ui.Modal,
    title="Passphrase Verification"
):

    answer = discord.ui.TextInput(
        label="Passphrase",
        placeholder="Írd be a kódot...",
        required=True,
        max_length=100
    )


    async def on_submit(
        self,
        interaction: discord.Interaction
    ):

        guild = interaction.guild

        if guild is None:
            await interaction.response.send_message(
                "This only works in servers.",
                ephemeral=True
            )
            return


        config = get_guild_config(
            guild.id
        )


        settings = config.get(
            "passPhraseSettings",
            {}
        )


        if not settings.get(
            "feature",
            False
        ):

            await interaction.response.send_message(
                "Verification is disabled.",
                ephemeral=True
            )

            return



        if self.answer.value.strip() != settings.get(
            "passPhrase",
            ""
        ):


            await interaction.response.send_message(
                "❌ Incorrect passphrase.",
                ephemeral=True
            )

            return



        role_id = settings.get(
            "verifiedRoleID"
        )


        if role_id:

            role = guild.get_role(
                role_id
            )


            if role:

                try:

                    await interaction.user.add_roles(
                        role,
                        reason="Passphrase verification"
                    )

                except discord.Forbidden:

                    await interaction.response.send_message(
                        "Correct password, but I cannot give the role.",
                        ephemeral=True
                    )

                    return



        await interaction.response.send_message(
            "✅ Successfully verified!",
            ephemeral=True
        )
class PassphraseView(
    discord.ui.View
):

    def __init__(self):

        super().__init__(
            timeout=None
        )



    @discord.ui.button(
        label="Verify",
        style=discord.ButtonStyle.success,
        custom_id="passphrase_verify"
    )

    async def verify(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):


        await interaction.response.send_modal(
            PassphraseModal()
        )
async def send_passphrase_embed(
    guild:discord.Guild
):

    config = get_guild_config(
        guild.id
    )


    settings = config.get(
        "passPhraseSettings",
        {}
    )


    channel_id = settings.get(
        "channelID"
    )


    channel = guild.get_channel(
        channel_id
    )


    if not isinstance(
        channel,
        discord.TextChannel
    ):

        return False



    embed = discord.Embed(
        title=settings.get(
            "embedTitle",
            "Verification"
        ),

        description=settings.get(
            "embedText",
            "Írd be a passphrase-t."
        ),

        color=0x5865F2
    )


    await channel.send(
        embed=embed,
        view=PassphraseView()
    )


    return True
class CountWordModal(
    discord.ui.Modal,
    title="Count A Word"
):


    word = discord.ui.TextInput(
        label="Word / Regex",
        placeholder="minecraft",
        required=True,
        max_length=200
    )


    message = discord.ui.TextInput(
        label="Message {word}: word  {n}: times",
        placeholder="eg: {word} {n}x beírva!",
        required=True,
        max_length=500
    )


    case_sensitive = discord.ui.TextInput(
        label="Case sensitive? (true/false)",
        placeholder="false",
        required=False
    )


    regex = discord.ui.TextInput(
        label="Use regex? (true/false)",
        placeholder="false",
        required=False
    )



    async def on_submit(
        self,
        interaction: discord.Interaction
    ):


        if not interaction.guild:
            return


        case = self.case_sensitive.value.lower() == "true"

        use_regex = self.regex.value.lower() == "true"



        cursor.execute(
            """
            INSERT INTO word_counter

            (
                guild_id,
                word,
                message,
                case_sensitive,
                regex,
                count
            )

            VALUES (?,?,?,?,?,0)

            ON CONFLICT(guild_id)

            DO UPDATE SET

            word=excluded.word,
            message=excluded.message,
            case_sensitive=excluded.case_sensitive,
            regex=excluded.regex,
            count=0

            """,

            (
                interaction.guild.id,
                self.word.value,
                self.message.value,
                int(case),
                int(use_regex)
            )
        )


        conn.commit()



        await interaction.response.send_message(
            "✅ Word counter configured.",
            ephemeral=True
        )
class RadioSelect(discord.ui.Select):
    def __init__(self, guild_id):
        radios = get_radios(guild_id)
        options = [
            discord.SelectOption(label=name, value=url)
            for name, url in radios.items()
        ]
        super().__init__(
            placeholder="Choose radio...",
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message(
                "This only works in servers.",
                ephemeral=True,
            )
            return

        config = get_guild_config(interaction.guild.id)
        if not config.get("radioSettings", {}).get("feature", True):
            await interaction.response.send_message(
                "Radio is disabled in this server.",
                ephemeral=True,
            )
            return

        url = self.values[0]
        voice_client = interaction.guild.voice_client

        if voice_client is None:
            if interaction.user.voice:
                voice_client = await interaction.user.voice.channel.connect()
            else:
                await interaction.response.send_message(
                    "Join voice first.",
                    ephemeral=True,
                )
                return

        if voice_client.is_playing():
            voice_client.stop()

        voice_client.play(
            discord.FFmpegPCMAudio(
                url,
                executable=FFMPEG_PATH,
            )
        )

        await interaction.response.send_message(
            "📻 Radio started!",
            ephemeral=True,
        )
class RadioView(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__(timeout=60)
        self.add_item(RadioSelect(guild_id))

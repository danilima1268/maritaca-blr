import discord

async def criar_canal_scrim(
    interaction: discord.Interaction,
    jogadores: list[discord.Member],
    nome_scrim: str = "scrim",
):
    guild = interaction.guild
    if guild is None:
        return None

    # Pega a categoria onde o comando foi usado (pode ser None se não houver categoria)
    categoria = interaction.channel.category if isinstance(interaction.channel, discord.TextChannel) else None

    # Permissões: bloqueia @everyone, libera só para o bot e para quem está na escalação
    overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            manage_channels=True,
        ),
    }

    for membro in jogadores:
        overwrites[membro] = discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
        )

    nome_limpo = nome_scrim.lower().replace(" ", "-")[:90]
    canal = await guild.create_text_channel(
        name=f"scrim-{nome_limpo}",
        category=categoria,
        overwrites=overwrites,
        reason=f"Escalação fechada por {interaction.user}",
    )

    mencoes = " ".join(m.mention for m in jogadores)
    await canal.send(f"Canal privado da scrim criado! {mencoes}")
    return canal

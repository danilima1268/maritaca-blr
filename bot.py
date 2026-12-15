import os
from threading import Thread
from flask import Flask
import discord
from discord import app_commands
from discord.ext import commands

app = Flask("")


@app.route("/")
def home():
  return "Bot do Blue Lock Rivals online!"


def run():
  port = int(os.environ.get("PORT", 8080))
  app.run(host="0.0.0.0", port=port)


def keep_alive():
  t = Thread(target=run)
  t.daemon = True
  t.start()


intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

scrim_ativa = {"view": None, "mensagem": None}
tryout_ativo = {"view": None, "mensagem": None}


@bot.event
async def on_ready():
  print(f"Bot online como {bot.user}")
  try:
    synced = await bot.tree.sync()
    print(f"{len(synced)} comandos sincronizados.")
  except Exception as e:
    print(f"Erro ao sincronizar: {e}")


class EstiloModal(discord.ui.Modal, title="Escolher Estilo — Blue Lock Rivals"):
  estilo_input = discord.ui.TextInput(
      label="Qual personagem / estilo você vai usar?",
      placeholder="Ex: Isagi, Rin, Nagi, Shidou, Barou...",
      required=True,
      max_length=40,
  )

  def __init__(self, view, posicao: str):
    super().__init__()
    self.scrim_view = view
    self.posicao = posicao

  async def on_submit(self, interaction: discord.Interaction):
    if self.scrim_view.cancelada:
      await interaction.response.send_message(
          "❌ Esta scrim já foi cancelada!", ephemeral=True
      )
      return

    estilo = self.estilo_input.value.strip()
    user_nome = interaction.user.display_name

    ocupante = self.scrim_view.vagas.get(self.posicao)
    if not ocupante or ocupante["nome"] != user_nome:
      await interaction.response.send_message(
          "❌ Você não ocupa mais essa posição para definir o estilo.",
          ephemeral=True,
      )
      return

    ocupante["estilo"] = estilo
    await interaction.response.edit_message(
        content=self.scrim_view.gerar_mensagem(), view=self.scrim_view
    )


class ScrimView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)
    self.cancelada = False
    self.vagas = {
        "CF": {"nome": None, "estilo": None},
        "RW": {"nome": None, "estilo": None},
        "LW": {"nome": None, "estilo": None},
        "CM": {"nome": None, "estilo": None},
        "GK": {"nome": None, "estilo": None},
    }

  def formatar_vaga(self, dados: dict) -> str:
    if not dados["nome"]:
      return "Vaga Disponível"
    if dados["estilo"]:
      return f"{dados['nome']} — **{dados['estilo']}**"
    return dados["nome"]

  def gerar_mensagem(self):
    return (
        "⚽ **ESCALAÇÃO SCRIM — BLUE LOCK RIVALS** ⚽\n\n"
        f"🔸 **CF:** {self.formatar_vaga(self.vagas['CF'])}\n"
        f"🔸 **RW:** {self.formatar_vaga(self.vagas['RW'])}\n"
        f"🔸 **LW:** {self.formatar_vaga(self.vagas['LW'])}\n"
        f"🔸 **CM:** {self.formatar_vaga(self.vagas['CM'])}\n"
        f"🔸 **GK:** {self.formatar_vaga(self.vagas['GK'])}"
    )

  def encerrar(self):
    self.cancelada = True
    for item in self.children:
      item.disabled = True
    self.stop()

  def tem_alguem_escalado(self) -> bool:
    return any(dados["nome"] is not None for dados in self.vagas.values())

  def encontrar_posicao_do_usuario(self, user_nome: str) -> str | None:
    for pos, dados in self.vagas.items():
      if dados["nome"] == user_nome:
        return pos
    return None

  async def processar_clique(
      self, interaction: discord.Interaction, posicao: str
  ):
    if self.cancelada:
      await interaction.response.send_message(
          "❌ Esta scrim foi cancelada! Abra uma nova com `/scrim`.",
          ephemeral=True,
      )
      return

    user_nome = interaction.user.display_name
    vaga_alvo = self.vagas[posicao]
    posicao_atual_user = self.encontrar_posicao_do_usuario(user_nome)

    if vaga_alvo["nome"] == user_nome:
      self.vagas[posicao] = {"nome": None, "estilo": None}
      await interaction.response.edit_message(
          content=self.gerar_mensagem(), view=self
      )
      return

    if vaga_alvo["nome"] is not None:
      await interaction.response.send_message(
          f"❌ A posição **{posicao}** já está ocupada por **{vaga_alvo['nome']}**!",
          ephemeral=True,
      )
      return

    if posicao_atual_user is not None:
      self.vagas[posicao_atual_user] = {"nome": None, "estilo": None}

    self.vagas[posicao] = {"nome": user_nome, "estilo": None}
    await interaction.response.edit_message(
        content=self.gerar_mensagem(), view=self
    )

  @discord.ui.button(
      label="CF", style=discord.ButtonStyle.green, custom_id="scrim_cf", row=0
  )
  async def cf_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_clique(interaction, "CF")

  @discord.ui.button(
      label="RW", style=discord.ButtonStyle.blurple, custom_id="scrim_rw", row=0
  )
  async def rw_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_clique(interaction, "RW")

  @discord.ui.button(
      label="LW", style=discord.ButtonStyle.blurple, custom_id="scrim_lw", row=0
  )
  async def lw_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_clique(interaction, "LW")

  @discord.ui.button(
      label="CM", style=discord.ButtonStyle.blurple, custom_id="scrim_cm", row=0
  )
  async def cm_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_clique(interaction, "CM")

  @discord.ui.button(
      label="GK", style=discord.ButtonStyle.red, custom_id="scrim_gk", row=0
  )
  async def gk_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_clique(interaction, "GK")

  @discord.ui.button(
      label="Escolher Estilo",
      style=discord.ButtonStyle.secondary,
      custom_id="scrim_estilo",
      row=1,
  )
  async def escolher_estilo_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if self.cancelada:
      await interaction.response.send_message(
          "❌ Esta scrim foi cancelada!", ephemeral=True
      )
      return

    user_nome = interaction.user.display_name
    posicao = self.encontrar_posicao_do_usuario(user_nome)

    if not posicao:
      await interaction.response.send_message(
          "⚠️ Selecione primeiro uma posição (**CF, RW, LW, CM ou GK**) antes de escolher o seu estilo!",
          ephemeral=True,
      )
      return

    await interaction.response.send_modal(EstiloModal(self, posicao))


class TryoutEstiloModal(
    discord.ui.Modal, title="Escolher Estilo — Tryout"
):
  estilo_input = discord.ui.TextInput(
      label="Qual personagem / estilo você vai usar?",
      placeholder="Ex: Isagi, Rin, Nagi, Shidou, Barou...",
      required=True,
      max_length=40,
  )

  def __init__(self, view, time: str, posicao: str):
    super().__init__()
    self.view_ref = view
    self.time = time
    self.posicao = posicao

  async def on_submit(self, interaction: discord.Interaction):
    estilo = self.estilo_input.value.strip()
    user_nome = interaction.user.display_name
    vaga = self.view_ref.elencos[self.time].get(self.posicao)

    if not vaga or vaga["nome"] != user_nome:
      await interaction.response.send_message(
          "❌ Você não ocupa mais essa posição para definir o estilo.",
          ephemeral=True,
      )
      return

    vaga["estilo"] = estilo
    await interaction.response.edit_message(
        content=self.view_ref.montar_placar(), view=self.view_ref
    )


class TryoutEscalacaoView(discord.ui.View):

  def __init__(self):
    super().__init__(timeout=None)
    posicoes_base = ["CF", "RW", "LW", "CM", "GK"]
    self.elencos = {
        "A": {p: {"nome": None, "estilo": None} for p in posicoes_base},
        "B": {p: {"nome": None, "estilo": None} for p in posicoes_base},
    }

  def _linha_vaga(self, p: str, info: dict, icone: str) -> str:
    if not info["nome"]:
      return f"{icone} **{p}:** Vaga Disponível"
    if info["estilo"]:
      return f"{icone} **{p}:** {info['nome']} — **{info['estilo']}**"
    return f"{icone} **{p}:** {info['nome']}"

  def montar_placar(self) -> str:
    time_a = self.elencos["A"]
    time_b = self.elencos["B"]
    bloco_a = "\n".join(
        self._linha_vaga(p, time_a[p], "🔸") for p in ("CF", "RW", "LW", "CM", "GK")
    )
    bloco_b = "\n".join(
        self._linha_vaga(p, time_b[p], "🔹") for p in ("CF", "RW", "LW", "CM", "GK")
    )
    return (
        "⚽ **TRYOUT — BLUE LOCK RIVALS** ⚽\n\n"
        f"**🔵 TIME A**\n{bloco_a}\n\n"
        f"**🔴 TIME B**\n{bloco_b}"
    )

  def achar_jogador(self, user_nome: str):
    for time in ("A", "B"):
      for pos, info in self.elencos[time].items():
        if info["nome"] == user_nome:
          return time, pos
    return None

  async def clicar_vaga(
      self, interaction: discord.Interaction, time: str, pos: str
  ):
    user_nome = interaction.user.display_name
    vaga_clicada = self.elencos[time][pos]
    vaga_atual = self.achar_jogador(user_nome)

    if vaga_clicada["nome"] == user_nome:
      self.elencos[time][pos] = {"nome": None, "estilo": None}
      await interaction.response.edit_message(
          content=self.montar_placar(), view=self
      )
      return

    if vaga_clicada["nome"] is not None:
      await interaction.response.send_message(
          f"❌ **{pos}** do **Time {time}** já está ocupada por **{vaga_clicada['nome']}**!",
          ephemeral=True,
      )
      return

    if vaga_atual is not None:
      time_antigo, pos_antiga = vaga_atual
      self.elencos[time_antigo][pos_antiga] = {"nome": None, "estilo": None}

    self.elencos[time][pos] = {"nome": user_nome, "estilo": None}
    await interaction.response.edit_message(
        content=self.montar_placar(), view=self
    )

  async def pedir_estilo(self, interaction: discord.Interaction, time: str):
    user_nome = interaction.user.display_name
    vaga_atual = self.achar_jogador(user_nome)

    if not vaga_atual or vaga_atual[0] != time:
      await interaction.response.send_message(
          f"⚠️ Entre em alguma posição do **Time {time}** antes de escolher o estilo desse time!",
          ephemeral=True,
      )
      return

    await interaction.response.send_modal(
        TryoutEstiloModal(self, time, vaga_atual[1])
    )

  @discord.ui.button(label="A: CF", style=discord.ButtonStyle.green, custom_id="t_a_cf", row=0)
  async def t_a_cf(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "A", "CF")

  @discord.ui.button(label="A: RW", style=discord.ButtonStyle.blurple, custom_id="t_a_rw", row=0)
  async def t_a_rw(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "A", "RW")

  @discord.ui.button(label="A: LW", style=discord.ButtonStyle.blurple, custom_id="t_a_lw", row=0)
  async def t_a_lw(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "A", "LW")

  @discord.ui.button(label="A: CM", style=discord.ButtonStyle.blurple, custom_id="t_a_cm", row=0)
  async def t_a_cm(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "A", "CM")

  @discord.ui.button(label="A: GK", style=discord.ButtonStyle.red, custom_id="t_a_gk", row=0)
  async def t_a_gk(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "A", "GK")

  @discord.ui.button(label="B: CF", style=discord.ButtonStyle.green, custom_id="t_b_cf", row=1)
  async def t_b_cf(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "B", "CF")

  @discord.ui.button(label="B: RW", style=discord.ButtonStyle.blurple, custom_id="t_b_rw", row=1)
  async def t_b_rw(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "B", "RW")

  @discord.ui.button(label="B: LW", style=discord.ButtonStyle.blurple, custom_id="t_b_lw", row=1)
  async def t_b_lw(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "B", "LW")

  @discord.ui.button(label="B: CM", style=discord.ButtonStyle.blurple, custom_id="t_b_cm", row=1)
  async def t_b_cm(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "B", "CM")

  @discord.ui.button(label="B: GK", style=discord.ButtonStyle.red, custom_id="t_b_gk", row=1)
  async def t_b_gk(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.clicar_vaga(interaction, "B", "GK")

  @discord.ui.button(label="Estilo A", style=discord.ButtonStyle.secondary, custom_id="t_est_a", row=2)
  async def t_est_a(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.pedir_estilo(interaction, "A")

  @discord.ui.button(label="Estilo B", style=discord.ButtonStyle.secondary, custom_id="t_est_b", row=2)
  async def t_est_b(self, interaction: discord.Interaction, button: discord.ui.Button):
    await self.pedir_estilo(interaction, "B")


@bot.tree.command(
    name="ping", description="Testa se o bot do Blue Lock Rivals está online"
)
async def ping(interaction: discord.Interaction):
  await interaction.response.send_message(
      "⚽ Pong! Bot do Blue Lock Rivals ativo."
  )


@bot.tree.command(
    name="scrim",
    description="Abre a escalação de scrim do time no Blue Lock Rivals",
)
async def scrim(interaction: discord.Interaction):
  view = ScrimView()
  await interaction.response.send_message(view.gerar_mensagem(), view=view)
  msg = await interaction.original_response()
  scrim_ativa["view"] = view
  scrim_ativa["mensagem"] = msg


@bot.tree.command(
    name="add",
    description="Adiciona ou substitui um jogador em uma posição da scrim ativa",
)
@app_commands.describe(
    jogador="Membro do servidor que será escalado",
    posicao="Posição na escalação (CF, RW, LW, CM ou GK)",
)
@app_commands.choices(
    posicao=[
        app_commands.Choice(name="CF", value="CF"),
        app_commands.Choice(name="RW", value="RW"),
        app_commands.Choice(name="LW", value="LW"),
        app_commands.Choice(name="CM", value="CM"),
        app_commands.Choice(name="GK", value="GK"),
    ]
)
async def add(
    interaction: discord.Interaction,
    jogador: discord.Member,
    posicao: app_commands.Choice[str],
):
  view = scrim_ativa.get("view")
  msg = scrim_ativa.get("mensagem")

  if not view or view.cancelada or not msg:
    await interaction.response.send_message(
        "❌ Não há nenhuma scrim aberta! Use `/scrim` para criar uma escalação primeiro.",
        ephemeral=True,
    )
    return

  pos_escolhida = posicao.value
  nome_jogador = jogador.display_name

  pos_anterior = view.encontrar_posicao_do_usuario(nome_jogador)
  if pos_anterior is not None:
    view.vagas[pos_anterior] = {"nome": None, "estilo": None}

  view.vagas[pos_escolhida] = {"nome": nome_jogador, "estilo": None}

  try:
    await msg.edit(content=view.gerar_mensagem(), view=view)
    await interaction.response.send_message(
        f"✅ **{nome_jogador}** foi colocado como **{pos_escolhida}** na escalação!",
        ephemeral=True,
    )
  except discord.HTTPException:
    scrim_ativa["view"] = None
    scrim_ativa["mensagem"] = None
    await interaction.response.send_message(
        "❌ A mensagem da scrim não existe mais. Abra uma nova com `/scrim`.",
        ephemeral=True,
    )


@bot.tree.command(
    name="remove",
    description="Remove um jogador da escalação de scrim ativa",
)
@app_commands.describe(
    posicao="Posição que você quer esvaziar",
    jogador="Ou escolha o jogador do servidor que deseja remover",
)
@app_commands.choices(
    posicao=[
        app_commands.Choice(name="CF", value="CF"),
        app_commands.Choice(name="RW", value="RW"),
        app_commands.Choice(name="LW", value="LW"),
        app_commands.Choice(name="CM", value="CM"),
        app_commands.Choice(name="GK", value="GK"),
    ]
)
async def remove(
    interaction: discord.Interaction,
    posicao: app_commands.Choice[str] = None,
    jogador: discord.Member = None,
):
  view = scrim_ativa.get("view")
  msg = scrim_ativa.get("mensagem")

  if not view or view.cancelada or not msg:
    await interaction.response.send_message(
        "❌ Não há nenhuma scrim aberta! Use `/scrim` para criar uma escalação primeiro.",
        ephemeral=True,
    )
    return

  if not view.tem_alguem_escalado():
    await interaction.response.send_message(
        "⚠️ A escalação está vazia! Não há ninguém para remover.",
        ephemeral=True,
    )
    return

  if not posicao and not jogador:
    await interaction.response.send_message(
        "⚠️ Escolha uma **posição** ou um **jogador** para remover.",
        ephemeral=True,
    )
    return

  pos_alvo = None
  nome_removido = None

  if posicao:
    pos_alvo = posicao.value
    nome_removido = view.vagas[pos_alvo]["nome"]
    if not nome_removido:
      await interaction.response.send_message(
          f"⚠️ A posição **{pos_alvo}** já está vazia.",
          ephemeral=True,
      )
      return
  elif jogador:
    nome_alvo = jogador.display_name
    pos_alvo = view.encontrar_posicao_do_usuario(nome_alvo)
    if not pos_alvo:
      await interaction.response.send_message(
          f"⚠️ **{nome_alvo}** não está na escalação atual.",
          ephemeral=True,
      )
      return
    nome_removido = nome_alvo

  view.vagas[pos_alvo] = {"nome": None, "estilo": None}

  try:
    await msg.edit(content=view.gerar_mensagem(), view=view)
    await interaction.response.send_message(
        f"✅ **{nome_removido}** foi removido da posição **{pos_alvo}**.",
        ephemeral=True,
    )
  except discord.HTTPException:
    scrim_ativa["view"] = None
    scrim_ativa["mensagem"] = None
    await interaction.response.send_message(
        "❌ A mensagem da scrim não existe mais. Abra uma nova com `/scrim`.",
        ephemeral=True,
    )


@bot.tree.command(
    name="cancel_scrim",
    description="Cancela a escalação de scrim ativa",
)
async def cancel_scrim(interaction: discord.Interaction):
  view = scrim_ativa.get("view")
  msg = scrim_ativa.get("mensagem")

  if not view or view.cancelada:
    await interaction.response.send_message(
        "⚠️ Não há nenhuma scrim ativa no momento.",
        ephemeral=True,
    )
    return

  view.encerrar()

  if msg:
    try:
      await msg.delete()
    except discord.HTTPException:
      pass

  scrim_ativa["view"] = None
  scrim_ativa["mensagem"] = None

  await interaction.response.send_message("🚫 **A scrim foi cancelada.**")


@bot.tree.command(
    name="tryout",
    description="Envia uma escalação com Time A e Time B (posições e estilos)",
)
async def tryout(interaction: discord.Interaction):
  view = TryoutEscalacaoView()
  await interaction.response.send_message(view.montar_placar(), view=view)
  msg = await interaction.original_response()
  tryout_ativo["view"] = view
  tryout_ativo["mensagem"] = msg


if __name__ == "__main__":
  keep_alive()
  token = os.getenv("DISCORD_TOKEN")
  if token:
    bot.run(token)
  else:
    print("Erro: DISCORD_TOKEN não configurado.")

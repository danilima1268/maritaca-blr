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
tryout_ativo = {
    "estado": None,
    "msg_a": None,
    "msg_b": None,
    "view_a": None,
    "view_b": None,
}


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


class TryoutEstado:
  POSICOES = ["CF", "RW", "LW", "CM", "GK"]

  def __init__(self):
    self.cancelado = False
    self.times = {
        "A": {pos: {"nome": None, "estilo": None} for pos in self.POSICOES},
        "B": {pos: {"nome": None, "estilo": None} for pos in self.POSICOES},
    }

  def formatar_vaga(self, dados: dict) -> str:
    if not dados["nome"]:
      return "Vaga Disponível"
    if dados["estilo"]:
      return f"{dados['nome']} — **{dados['estilo']}**"
    return dados["nome"]

  def gerar_texto_time(self, time_key: str) -> str:
    icone = "🔸" if time_key == "A" else "🔹"
    titulo = (
        "🔵 **TIME A — TRYOUT BLUE LOCK RIVALS**"
        if time_key == "A"
        else "🔴 **TIME B — TRYOUT BLUE LOCK RIVALS**"
    )
    linhas = "\n".join(
        f"{icone} **{pos}:** {self.formatar_vaga(self.times[time_key][pos])}"
        for pos in self.POSICOES
    )
    return f"{titulo}\n\n{linhas}"

  def encontrar_vaga_do_usuario(self, user_nome: str):
    for t in ("A", "B"):
      for pos in self.POSICOES:
        if self.times[t][pos]["nome"] == user_nome:
          return (t, pos)
    return None

  async def sincronizar_outra_mensagem(self, time_que_clicou: str):
    if self.cancelado:
      return
    if time_que_clicou == "A":
      msg_outro = tryout_ativo.get("msg_b")
      view_outro = tryout_ativo.get("view_b")
      if msg_outro and view_outro:
        try:
          await msg_outro.edit(
              content=self.gerar_texto_time("B"), view=view_outro
          )
        except discord.HTTPException:
          pass
    else:
      msg_outro = tryout_ativo.get("msg_a")
      view_outro = tryout_ativo.get("view_a")
      if msg_outro and view_outro:
        try:
          await msg_outro.edit(
              content=self.gerar_texto_time("A"), view=view_outro
          )
        except discord.HTTPException:
          pass


class TryoutEstiloModal(discord.ui.Modal, title="Escolher Estilo — Tryout"):
  estilo_input = discord.ui.TextInput(
      label="Qual personagem / estilo você vai usar?",
      placeholder="Ex: Isagi, Rin, Nagi, Shidou, Barou...",
      required=True,
      max_length=40,
  )

  def __init__(self, estado: TryoutEstado, time_key: str, posicao: str):
    super().__init__()
    self.estado = estado
    self.time_key = time_key
    self.posicao = posicao

  async def on_submit(self, interaction: discord.Interaction):
    if self.estado.cancelado:
      await interaction.response.send_message(
          "❌ Este tryout já foi cancelado!", ephemeral=True
      )
      return

    estilo = self.estilo_input.value.strip()
    user_nome = interaction.user.display_name
    vaga = self.estado.times[self.time_key].get(self.posicao)

    if not vaga or vaga["nome"] != user_nome:
      await interaction.response.send_message(
          "❌ Você não ocupa mais essa posição para definir o estilo.",
          ephemeral=True,
      )
      return

    vaga["estilo"] = estilo
    view_atual = (
        tryout_ativo.get("view_a")
        if self.time_key == "A"
        else tryout_ativo.get("view_b")
    )
    await interaction.response.edit_message(
        content=self.estado.gerar_texto_time(self.time_key), view=view_atual
    )


class TryoutTimeView(discord.ui.View):

  def __init__(self, estado: TryoutEstado, time_key: str):
    super().__init__(timeout=None)
    self.estado = estado
    self.time_key = time_key

  def encerrar(self):
    for item in self.children:
      item.disabled = True
    self.stop()

  async def processar_posicao(
      self, interaction: discord.Interaction, posicao: str
  ):
    if self.estado.cancelado:
      await interaction.response.send_message(
          "❌ Este tryout já foi cancelado! Abra um novo com `/tryout`.",
          ephemeral=True,
      )
      return

    user_nome = interaction.user.display_name
    vaga_alvo = self.estado.times[self.time_key][posicao]
    vaga_atual = self.estado.encontrar_vaga_do_usuario(user_nome)

    if vaga_alvo["nome"] == user_nome:
      self.estado.times[self.time_key][posicao] = {"nome": None, "estilo": None}
      await interaction.response.edit_message(
          content=self.estado.gerar_texto_time(self.time_key), view=self
      )
      return

    if vaga_alvo["nome"] is not None:
      await interaction.response.send_message(
          f"❌ A vaga **{posicao}** do **Time {self.time_key}** já está ocupada por **{vaga_alvo['nome']}**!",
          ephemeral=True,
      )
      return

    trocou_de_time = False
    if vaga_atual is not None:
      time_antigo, pos_antiga = vaga_atual
      self.estado.times[time_antigo][pos_antiga] = {
          "nome": None,
          "estilo": None,
      }
      if time_antigo != self.time_key:
        trocou_de_time = True

    self.estado.times[self.time_key][posicao] = {
        "nome": user_nome,
        "estilo": None,
    }
    await interaction.response.edit_message(
        content=self.estado.gerar_texto_time(self.time_key), view=self
    )

    if trocou_de_time:
      await self.estado.sincronizar_outra_mensagem(self.time_key)

  @discord.ui.button(
      label="CF", style=discord.ButtonStyle.green, row=0
  )
  async def cf_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_posicao(interaction, "CF")

  @discord.ui.button(
      label="RW", style=discord.ButtonStyle.blurple, row=0
  )
  async def rw_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_posicao(interaction, "RW")

  @discord.ui.button(
      label="LW", style=discord.ButtonStyle.blurple, row=0
  )
  async def lw_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_posicao(interaction, "LW")

  @discord.ui.button(
      label="CM", style=discord.ButtonStyle.blurple, row=0
  )
  async def cm_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_posicao(interaction, "CM")

  @discord.ui.button(
      label="GK", style=discord.ButtonStyle.red, row=0
  )
  async def gk_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    await self.processar_posicao(interaction, "GK")

  @discord.ui.button(
      label="Escolher Estilo", style=discord.ButtonStyle.secondary, row=1
  )
  async def estilo_btn(
      self, interaction: discord.Interaction, button: discord.ui.Button
  ):
    if self.estado.cancelado:
      await interaction.response.send_message(
          "❌ Este tryout já foi cancelado!", ephemeral=True
      )
      return

    user_nome = interaction.user.display_name
    vaga_atual = self.estado.encontrar_vaga_do_usuario(user_nome)

    if not vaga_atual or vaga_atual[0] != self.time_key:
      await interaction.response.send_message(
          f"⚠️ Você precisa estar escalado em alguma posição do **Time {self.time_key}** para escolher o estilo aqui!",
          ephemeral=True,
      )
      return

    await interaction.response.send_modal(
        TryoutEstiloModal(self.estado, self.time_key, vaga_atual[1])
    )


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
@

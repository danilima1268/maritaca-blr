import json
import os
import re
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

BLACKLIST_FILE = "blacklist.json"


def carregar_blacklist() -> set[int]:
    if os.path.exists(BLACKLIST_FILE):
        try:
            with open(BLACKLIST_FILE, "r", encoding="utf-8") as f:
                dados = json.load(f)
                return set(int(uid) for uid in dados)
        except Exception:
            return set()
    return set()


def salvar_blacklist(lista: set[int]):
    try:
        with open(BLACKLIST_FILE, "w", encoding="utf-8") as f:
            json.dump(list(lista), f)
    except Exception:
        pass


blacklist_ids: set[int] = carregar_blacklist()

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
        user_mention = interaction.user.mention

        ocupante = self.scrim_view.vagas.get(self.posicao)
        if not ocupante or ocupante["nome"] != user_mention:
            await interaction.response.send_message(
                "❌ Você não ocupa mais essa posição para definir o estilo.",
                ephemeral=True,
            )
            return

        ocupante["estilo"] = estilo
        await interaction.response.edit_message(
            content=self.scrim_view.gerar_mensagem(),
            view=self.scrim_view,
            allowed_mentions=discord.AllowedMentions(users=True),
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

    def encontrar_posicao_do_usuario(self, user_mention: str) -> str | None:
        for pos, dados in self.vagas.items():
            if dados["nome"] == user_mention:
                return pos
        return None

    async def processar_clique(self, interaction: discord.Interaction, posicao: str):
        if self.cancelada:
            await interaction.response.send_message(
                "❌ Esta scrim foi cancelada! Abra uma nova com `/scrim`.",
                ephemeral=True,
            )
            return

        if interaction.user.id in blacklist_ids:
            await interaction.response.send_message(
                "⛔ Você está na **Black List** e não pode entrar em escalações.",
                ephemeral=True,
            )
            return

        user_mention = interaction.user.mention
        vaga_alvo = self.vagas[posicao]
        posicao_atual_user = self.encontrar_posicao_do_usuario(user_mention)

        if vaga_alvo["nome"] == user_mention:
            self.vagas[posicao] = {"nome": None, "estilo": None}
            await interaction.response.edit_message(
                content=self.gerar_mensagem(),
                view=self,
                allowed_mentions=discord.AllowedMentions(users=True),
            )
            return

        if vaga_alvo["nome"] is not None:
            await interaction.response.send_message(
                f"❌ A posição **{posicao}** já está ocupada por {vaga_alvo['nome']}!",
                ephemeral=True,
            )
            return

        if posicao_atual_user is not None:
            self.vagas[posicao_atual_user] = {"nome": None, "estilo": None}

        self.vagas[posicao] = {"nome": user_mention, "estilo": None}
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    @discord.ui.button(label="CF", style=discord.ButtonStyle.green, custom_id="scrim_cf", row=0)
    async def cf_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_clique(interaction, "CF")

    @discord.ui.button(label="RW", style=discord.ButtonStyle.blurple, custom_id="scrim_rw", row=0)
    async def rw_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_clique(interaction, "RW")

    @discord.ui.button(label="LW", style=discord.ButtonStyle.blurple, custom_id="scrim_lw", row=0)
    async def lw_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_clique(interaction, "LW")

    @discord.ui.button(label="CM", style=discord.ButtonStyle.blurple, custom_id="scrim_cm", row=0)
    async def cm_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_clique(interaction, "CM")

    @discord.ui.button(label="GK", style=discord.ButtonStyle.red, custom_id="scrim_gk", row=0)
    async def gk_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_clique(interaction, "GK")

    @discord.ui.button(label="Escolher Estilo", style=discord.ButtonStyle.secondary, custom_id="scrim_estilo", row=1)
    async def escolher_estilo_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.cancelada:
            await interaction.response.send_message("❌ Esta scrim foi cancelada!", ephemeral=True)
            return

        user_mention = interaction.user.mention
        posicao = self.encontrar_posicao_do_usuario(user_mention)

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

    def encontrar_vaga_do_usuario(self, user_mention: str):
        for t in ("A", "B"):
            for pos in self.POSICOES:
                if self.times[t][pos]["nome"] == user_mention:
                    return (t, pos)
        return None

    async def atualizar_mensagem_time(self, time_key: str):
        if self.cancelado:
            return
        msg = tryout_ativo.get("msg_a") if time_key == "A" else tryout_ativo.get("msg_b")
        view = tryout_ativo.get("view_a") if time_key == "A" else tryout_ativo.get("view_b")
        if msg and view:
            try:
                await msg.edit(
                    content=self.gerar_texto_time(time_key),
                    view=view,
                    allowed_mentions=discord.AllowedMentions(users=True),
                )
            except discord.HTTPException:
                pass

    async def sincronizar_outra_mensagem(self, time_que_clicou: str):
        outro = "B" if time_que_clicou == "A" else "A"
        await self.atualizar_mensagem_time(outro)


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
        user_mention = interaction.user.mention
        vaga = self.estado.times[self.time_key].get(self.posicao)

        if not vaga or vaga["nome"] != user_mention:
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
            content=self.estado.gerar_texto_time(self.time_key),
            view=view_atual,
            allowed_mentions=discord.AllowedMentions(users=True),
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

    async def processar_posicao(self, interaction: discord.Interaction, posicao: str):
        if self.estado.cancelado:
            await interaction.response.send_message(
                "❌ Este tryout já foi cancelado! Abra um novo com `/tryout`.",
                ephemeral=True,
            )
            return

        if interaction.user.id in blacklist_ids:
            await interaction.response.send_message(
                "⛔ Você está na **Black List** e não pode participar de tryouts.",
                ephemeral=True,
            )
            return

        user_mention = interaction.user.mention
        vaga_alvo = self.estado.times[self.time_key][posicao]
        vaga_atual = self.estado.encontrar_vaga_do_usuario(user_mention)

        if vaga_alvo["nome"] == user_mention:
            self.estado.times[self.time_key][posicao] = {"nome": None, "estilo": None}
            await interaction.response.edit_message(
                content=self.estado.gerar_texto_time(self.time_key),
                view=self,
                allowed_mentions=discord.AllowedMentions(users=True),
            )
            return

        if vaga_alvo["nome"] is not None:
            await interaction.response.send_message(
                f"❌ A vaga **{posicao}** do **Time {self.time_key}** já está ocupada por {vaga_alvo['nome']}!",
                ephemeral=True,
            )
            return

        trocou_de_time = False
        if vaga_atual is not None:
            time_antigo, pos_antiga = vaga_atual
            self.estado.times[time_antigo][pos_antiga] = {"nome": None, "estilo": None}
            if time_antigo != self.time_key:
                trocou_de_time = True

        self.estado.times[self.time_key][posicao] = {"nome": user_mention, "estilo": None}
        await interaction.response.edit_message(
            content=self.estado.gerar_texto_time(self.time_key),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

        if trocou_de_time:
            await self.estado.sincronizar_outra_mensagem(self.time_key)

    @discord.ui.button(label="CF", style=discord.ButtonStyle.green, row=0)
    async def cf_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_posicao(interaction, "CF")

    @discord.ui.button(label="RW", style=discord.ButtonStyle.blurple, row=0)
    async def rw_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_posicao(interaction, "RW")

    @discord.ui.button(label="LW", style=discord.ButtonStyle.blurple, row=0)
    async def lw_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_posicao(interaction, "LW")

    @discord.ui.button(label="CM", style=discord.ButtonStyle.blurple, row=0)
    async def cm_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_posicao(interaction, "CM")

    @discord.ui.button(label="GK", style=discord.ButtonStyle.red, row=0)
    async def gk_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.processar_posicao(interaction, "GK")

    @discord.ui.button(label="Escolher Estilo", style=discord.ButtonStyle.secondary, row=1)
    async def estilo_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.estado.cancelado:
            await interaction.response.send_message(
                "❌ Este tryout já foi cancelado!", ephemeral=True
            )
            return

        user_mention = interaction.user.mention
        vaga_atual = self.estado.encontrar_vaga_do_usuario(user_mention)

        if not vaga_atual or vaga_atual[0] != self.time_key:
            await interaction.response.send_message(
                f"⚠️ Você precisa estar escalado em alguma posição do **Time {self.time_key}** para escolher o estilo aqui!",
                ephemeral=True,
            )
            return

        await interaction.response.send_modal(
            TryoutEstiloModal(self.estado, self.time_key, vaga_atual[1])
        )


def formatar_ping_rank(texto: str, guild: discord.Guild | None) -> str:
    limpo = texto.strip()
    if not limpo:
        return "Pendente"
    match = re.fullmatch(r"<@&(\d+)>", limpo)
    if match:
        role_id = int(match.group(1))
        if guild:
            role = guild.get_role(role_id)
            if role:
                return role.mention
        return f"<@&{role_id}>"
    if guild:
        role = discord.utils.get(guild.roles, name=limpo.lstrip("@"))
        if role:
            return role.mention
    return limpo


class RankingModal(discord.ui.Modal, title="Selecionar Ranking"):
    ranking_input = discord.ui.TextInput(
        label="Digite ou cole o ping do rank",
        placeholder="Ex: @Rank ou <@&123456789012345678>",
        required=True,
        max_length=100,
    )

    def __init__(self, teste_view):
        super().__init__()
        self.teste_view = teste_view

    async def on_submit(self, interaction: discord.Interaction):
        self.teste_view.ranking = formatar_ping_rank(
            self.ranking_input.value, interaction.guild
        )
        await interaction.response.edit_message(
            content=self.teste_view.gerar_molde(),
            view=self.teste_view,
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )


class JogadorSelect(discord.ui.UserSelect):
    def __init__(self):
        super().__init__(
            placeholder="Selecionar jogador que foi testado...",
            min_values=1,
            max_values=1,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        view: TesteMoldeView = self.view
        if not await view.verificar_autor(interaction):
            return
        view.jogador = self.values[0]
        await interaction.response.edit_message(
            content=view.gerar_molde(),
            view=view,
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )


class AvaliadorSelect(discord.ui.UserSelect):
    def __init__(self):
        super().__init__(
            placeholder="Selecionar avaliador...",
            min_values=1,
            max_values=1,
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        view: TesteMoldeView = self.view
        if not await view.verificar_autor(interaction):
            return
        view.avaliador = self.values[0]
        await interaction.response.edit_message(
            content=view.gerar_molde(),
            view=view,
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )


class TesteMoldeView(discord.ui.View):
    def __init__(self, autor_id: int):
        super().__init__(timeout=900)
        self.autor_id = autor_id
        self.jogador: discord.User | discord.Member | None = None
        self.avaliador: discord.User | discord.Member | None = None
        self.resultado: str | None = None
        self.ranking: str | None = None

        self.add_item(JogadorSelect())
        self.add_item(AvaliadorSelect())

    async def verificar_autor(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem usou `/teste` pode preencher ou alterar este molde.",
                ephemeral=True,
            )
            return False
        return True

    def gerar_molde(self) -> str:
        txt_jogador = self.jogador.mention if self.jogador else "Pendente"
        txt_avaliador = self.avaliador.mention if self.avaliador else "Pendente"
        txt_resultado = self.resultado if self.resultado else "Pendente"
        txt_ranking = self.ranking if self.ranking else "Pendente"

        return (
            "----------------------------------------------------\n"
            "***RESULTADO DE TESTE***\n"
            "----------------------------------------------------\n"
            f"➜ 👤 JOGADOR: {txt_jogador}\n"
            f"➜ 🎯 AVALIADOR: {txt_avaliador}\n\n"
            f"➤ 🃏 RESULTADO: {txt_resultado}\n"
            f"➤ ⭐ RANKING: {txt_ranking}"
        )

    @discord.ui.button(label="aprovado🥳", style=discord.ButtonStyle.success, row=2)
    async def aprovado_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.verificar_autor(interaction):
            return
        self.resultado = "aprovado🥳"
        await interaction.response.edit_message(
            content=self.gerar_molde(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )

    @discord.ui.button(label="reprovado😔", style=discord.ButtonStyle.danger, row=2)
    async def reprovado_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.verificar_autor(interaction):
            return
        self.resultado = "reprovado😔"
        await interaction.response.edit_message(
            content=self.gerar_molde(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True, roles=True),
        )

    @discord.ui.button(label="Selecionar ranking", style=discord.ButtonStyle.primary, row=2)
    async def ranking_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self.verificar_autor(interaction):
            return
        await interaction.response.send_modal(RankingModal(self))


class ScrimPlacarForm(discord.ui.Modal, title="Placar e Confronto da Scrim"):
    time_campo = discord.ui.TextInput(
        label="Seu time",
        placeholder="Ex: Raven Team",
        required=True,
        max_length=50,
    )
    adversario_campo = discord.ui.TextInput(
        label="Time adversário",
        placeholder="Ex: Random FC",
        required=True,
        max_length=50,
    )
    placar_campo = discord.ui.TextInput(
        label="Placar",
        placeholder="Ex: 28 - 16",
        required=True,
        max_length=30,
    )

    def __init__(self, painel: "ScrimResultadoPainel"):
        super().__init__()
        self.painel = painel

    async def on_submit(self, interaction: discord.Interaction):
        self.painel.time_nome = self.time_campo.value.strip()
        self.painel.adversario_nome = self.adversario_campo.value.strip()
        self.painel.placar_texto = self.placar_campo.value.strip()
        await interaction.response.edit_message(
            content=self.painel.gerar_mensagem(),
            view=self.painel,
            allowed_mentions=discord.AllowedMentions(users=True),
        )


class ScrimResultadoPainel(discord.ui.View):
    def __init__(self, autor_id: int):
        super().__init__(timeout=900)
        self.autor_id = autor_id
        self.encerrado = False
        self.time_nome: str | None = None
        self.adversario_nome: str | None = None
        self.placar_texto: str | None = None
        self.status_resultado: str | None = None
        self.mvp: discord.User | discord.Member | None = None
        self.mvd: discord.User | discord.Member | None = None
        self.hm: discord.User | discord.Member | None = None

        mvp_select = discord.ui.UserSelect(
            placeholder="Selecionar MVP...",
            min_values=1,
            max_values=1,
            row=0,
        )
        mvp_select.callback = self._on_mvp
        self.add_item(mvp_select)

        mvd_select = discord.ui.UserSelect(
            placeholder="Selecionar MVD...",
            min_values=1,
            max_values=1,
            row=1,
        )
        mvd_select.callback = self._on_mvd
        self.add_item(mvd_select)

        hm_select = discord.ui.UserSelect(
            placeholder="Selecionar HM...",
            min_values=1,
            max_values=1,
            row=2,
        )
        hm_select.callback = self._on_hm
        self.add_item(hm_select)

    async def _pode_mexer(self, interaction: discord.Interaction) -> bool:
        if self.encerrado:
            await interaction.response.send_message(
                "❌ Este resultado já foi encerrado.",
                ephemeral=True,
            )
            return False
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem abriu este painel pode editá-lo ou encerrá-lo.",
                ephemeral=True,
            )
            return False
        return True

    async def _buscar_usuario(self, interaction: discord.Interaction, raw_id: str):
        uid = int(raw_id)
        if interaction.guild:
            membro = interaction.guild.get_member(uid)
            if membro:
                return membro
        return await bot.fetch_user(uid)

    async def _on_mvp(self, interaction: discord.Interaction):
        if not await self._pode_mexer(interaction):
            return
        self.mvp = await self._buscar_usuario(interaction, interaction.data["values"][0])
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    async def _on_mvd(self, interaction: discord.Interaction):
        if not await self._pode_mexer(interaction):
            return
        self.mvd = await self._buscar_usuario(interaction, interaction.data["values"][0])
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    async def _on_hm(self, interaction: discord.Interaction):
        if not await self._pode_mexer(interaction):
            return
        self.hm = await self._buscar_usuario(interaction, interaction.data["values"][0])
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    def gerar_mensagem(self) -> str:
        time_txt = self.time_nome or "Time"
        adv_txt = self.adversario_nome or "Adversário"
        res_txt = self.status_resultado or "Pendente"
        placar_txt = self.placar_texto or "Pendente"
        mvp_txt = self.mvp.mention if self.mvp else "Pendente"
        mvd_txt = self.mvd.mention if self.mvd else "Pendente"
        hm_txt = self.hm.mention if self.hm else "Pendente"

        return (
            "# RESULTADO SCRIM\n"
            f"-# {time_txt} VS {adv_txt}\n\n"
            f"➤ *RESULTADO:* {res_txt}\n\n"
            f"➤ *PLACAR: {placar_txt}*\n\n"
            f"➤ *MVP:* {mvp_txt}\n\n"
            f"➤ *MVD:* {mvd_txt}\n\n"
            f"➤ *HM:* {hm_txt}"
        )

    @discord.ui.button(
        label="Time / Adversário / Placar",
        style=discord.ButtonStyle.primary,
        row=3,
    )
    async def abrir_modal_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not await self._pode_mexer(interaction):
            return
        await interaction.response.send_modal(ScrimPlacarForm(self))

    @discord.ui.button(
        label="ganhamos🥳",
        style=discord.ButtonStyle.success,
        row=3,
    )
    async def marcar_ganhamos_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not await self._pode_mexer(interaction):
            return
        self.status_resultado = "ganhamos🥳"
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    @discord.ui.button(
        label="perdemos😔",
        style=discord.ButtonStyle.danger,
        row=3,
    )
    async def marcar_perdemos_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not await self._pode_mexer(interaction):
            return
        self.status_resultado = "perdemos😔"
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    @discord.ui.button(
        label="Encerrar resultado",
        style=discord.ButtonStyle.secondary,
        row=4,
    )
    async def fechar_painel_btn(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not await self._pode_mexer(interaction):
            return
        self.encerrado = True
        self.stop()
        await interaction.response.edit_message(
            content=self.gerar_mensagem(),
            view=None,
            allowed_mentions=discord.AllowedMentions(users=True),
        )


class TryoutPlacarModal(discord.ui.Modal, title="Vencedor e Placar do Tryout"):
    vencedor_input = discord.ui.TextInput(
        label="Quem ganhou? (Time A ou Time B)",
        placeholder="Ex: Time A ou Time B",
        required=True,
        max_length=30,
    )
    placar_input = discord.ui.TextInput(
        label="Placar",
        placeholder="Ex: 5 - 3",
        required=True,
        max_length=30,
    )

    def __init__(self, painel: "TryoutResultadoView"):
        super().__init__()
        self.painel = painel

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.vencedor_input.value.strip()
        limpo = raw.upper().replace("TIME", "").strip()
        if limpo == "A":
            self.painel.vencedor = "Time A🥳"
        elif limpo == "B":
            self.painel.vencedor = "Time B🥳"
        else:
            self.painel.vencedor = raw

        self.painel.placar = self.placar_input.value.strip()
        await interaction.response.edit_message(
            content=self.painel.montar_texto(),
            view=self.painel,
            allowed_mentions=discord.AllowedMentions(users=True),
        )


class TryoutTimeDestaquesView(discord.ui.View):
    def __init__(self, painel: "TryoutResultadoView", time_letra: str):
        super().__init__(timeout=300)
        self.painel = painel
        self.time_letra = time_letra

        sel_mvp = discord.ui.UserSelect(
            placeholder=f"Time {time_letra} — MVP...",
            min_values=1,
            max_values=1,
            row=0,
        )
        sel_mvp.callback = self._cb_mvp
        self.add_item(sel_mvp)

        sel_mvd = discord.ui.UserSelect(
            placeholder=f"Time {time_letra} — MVD...",
            min_values=1,
            max_values=1,
            row=1,
        )
        sel_mvd.callback = self._cb_mvd
        self.add_item(sel_mvd)

        sel_mh = discord.ui.UserSelect(
            placeholder=f"Time {time_letra} — MH...",
            min_values=1,
            max_values=1,
            row=2,
        )
        sel_mh.callback = self._cb_mh
        self.add_item(sel_mh)

    async def _atualizar_mensagem_principal(self, interaction: discord.Interaction):
        await interaction.response.defer()
        if interaction.message:
            await interaction.message.edit(
                content=self.painel.montar_texto(),
                view=self.painel,
                allowed_mentions=discord.AllowedMentions(users=True),
            )

    async def _cb_mvp(self, interaction: discord.Interaction):
        if not await self.painel._checar_autor(interaction):
            return
        user = await self.painel._resolver_user(interaction, interaction.data["values"][0])
        if self.time_letra == "A":
            self.painel.mvp_a = user
        else:
            self.painel.mvp_b = user
        await self._atualizar_mensagem_principal(interaction)

    async def _cb_mvd(self, interaction: discord.Interaction):
        if not await self.painel._checar_autor(interaction):
            return
        user = await self.painel._resolver_user(interaction, interaction.data["values"][0])
        if self.time_letra == "A":
            self.painel.mvd_a = user
        else:
            self.painel.mvd_b = user
        await self._atualizar_mensagem_principal(interaction)

    async def _cb_mh(self, interaction: discord.Interaction):
        if not await self.painel._checar_autor(interaction):
            return
        user = await self.painel._resolver_user(interaction, interaction.data

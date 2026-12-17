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


class NovoPlacarTryoutModal(discord.ui.Modal, title="Vencedor e Placar"):
    vencedor = discord.ui.TextInput(
        label="Quem ganhou? (Time A ou Time B)",
        placeholder="Ex: Time A",
        required=True,
        max_length=30,
    )
    placar = discord.ui.TextInput(
        label="Placar",
        placeholder="Ex: 5 - 2",
        required=True,
        max_length=30,
    )

    def __init__(self, controlador: "ControladorTryout"):
        super().__init__()
        self.controlador = controlador

    async def on_submit(self, interaction: discord.Interaction):
        escolha = self.vencedor.value.strip()
        chave = escolha.upper().replace("TIME", "").strip()
        if chave == "A":
            self.controlador.ganhador = "Time A🥳"
        elif chave == "B":
            self.controlador.ganhador = "Time B🥳"
        else:
            self.controlador.ganhador = escolha

        self.controlador.placar_final = self.placar.value.strip()
        await interaction.response.edit_message(
            content=self.controlador.renderizar(),
            view=self.controlador,
            allowed_mentions=discord.AllowedMentions(users=True),
        )


class SeletorDestaquesTryout(discord.ui.View):
    def __init__(self, controlador: "ControladorTryout", lado: str):
        super().__init__(timeout=300)
        self.controlador = controlador
        self.lado = lado

        for categoria, linha in (("MVP", 0), ("MVD", 1), ("MH", 2)):
            menu = discord.ui.UserSelect(
                placeholder=f"Time {lado} — {categoria}...",
                min_values=1,
                max_values=1,
                row=linha,
            )
            menu.callback = self._criar_callback(categoria)
            self.add_item(menu)

    def _criar_callback(self, categoria: str):
        async def callback(interaction: discord.Interaction):
            if not await self.controlador._validar_dono(interaction):
                return
            membro = await self.controlador._pegar_membro(interaction)
            chave = f"{categoria.lower()}_{self.lado.lower()}"
            setattr(self.controlador, chave, membro)
            await interaction.response.defer()
            if interaction.message:
                await interaction.message.edit(
                    content=self.controlador.renderizar(),
                    view=self.controlador,
                    allowed_mentions=discord.AllowedMentions(users=True),
                )

        return callback


class ControladorTryout(discord.ui.View):
    def __init__(self, dono_id: int):
        super().__init__(timeout=900)
        self.dono_id = dono_id
        self.finalizado = False
        self.ganhador: str | None = None
        self.placar_final: str | None = None

        self.mvp_a: discord.User | discord.Member | None = None
        self.mvd_a: discord.User | discord.Member | None = None
        self.mh_a: discord.User | discord.Member | None = None

        self.mvp_b: discord.User | discord.Member | None = None
        self.mvd_b: discord.User | discord.Member | None = None
        self.mh_b: discord.User | discord.Member | None = None

    async def _validar_dono(self, interaction: discord.Interaction) -> bool:
        if self.finalizado:
            await interaction.response.send_message(
                "❌ Este resultado já foi encerrado.",
                ephemeral=True,
            )
            return False
        if interaction.user.id != self.dono_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem usou `/resultado_tryout` pode alterar ou encerrar.",
                ephemeral=True,
            )
            return False
        return True

    async def _pegar_membro(self, interaction: discord.Interaction):
        uid = int(interaction.data["values"][0])
        if interaction.guild:
            membro = interaction.guild.get_member(uid)
            if membro:
                return membro
        return await bot.fetch_user(uid)

    def _men(self, user: discord.User | discord.Member | None) -> str:
        return user.mention if user else "Pendente"

    def renderizar(self) -> str:
        return (
            "# RESULTADO TRYOUT\n"
            "-# Time A VS Time B\n\n"
            f"➤ *RESULTADO:* {self.ganhador or 'Pendente'}\n\n"
            f"➤ *PLACAR: {self.placar_final or 'Pendente'}*\n\n"
            "**🔵 TIME A**\n"
            f"➤ *MVP:* {self._men(self.mvp_a)}\n"
            f"➤ *MVD:* {self._men(self.mvd_a)}\n"
            f"➤ *MH:* {self._men(self.mh_a)}\n\n"
            "**🔴 TIME B**\n"
            f"➤ *MVP:* {self._men(self.mvp_b)}\n"
            f"➤ *MVD:* {self._men(self.mvd_b)}\n"
            f"➤ *MH:* {self._men(self.mh_b)}"
        )

    @discord.ui.button(label="Vencedor e Placar", style=discord.ButtonStyle.primary, row=0)
    async def btn_placar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._validar_dono(interaction):
            return
        await interaction.response.send_modal(NovoPlacarTryoutModal(self))

    @discord.ui.button(label="Time A🥳", style=discord.ButtonStyle.success, row=0)
    async def btn_win_a(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._validar_dono(interaction):
            return
        self.ganhador = "Time A🥳"
        await interaction.response.edit_message(
            content=self.renderizar(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    @discord.ui.button(label="Time B🥳", style=discord.ButtonStyle.danger, row=0)
    async def btn_win_b(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._validar_dono(interaction):
            return
        self.ganhador = "Time B🥳"
        await interaction.response.edit_message(
            content=self.renderizar(),
            view=self,
            allowed_mentions=discord.AllowedMentions(users=True),
        )

    @discord.ui.button(label="Destaques Time A", style=discord.ButtonStyle.secondary, row=1)
    async def btn_destaques_a(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._validar_dono(interaction):
            return
        await interaction.response.send_message(
            "🔵 **Selecione MVP, MVD e MH do Time A:**",
            view=SeletorDestaquesTryout(self, "A"),
            ephemeral=True,
        )

    @discord.ui.button(label="Destaques Time B", style=discord.ButtonStyle.secondary, row=1)
    async def btn_destaques_b(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._validar_dono(interaction):
            return
        await interaction.response.send_message(
            "🔴 **Selecione MVP, MVD e MH do Time B:**",
            view=SeletorDestaquesTryout(self, "B"),
            ephemeral=True,
        )

    @discord.ui.button(label="Encerrar resultado", style=discord.ButtonStyle.secondary, row=2)
    async def btn_encerrar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._validar_dono(interaction):
            return
        self.finalizado = True
        self.stop()
        await interaction.response.edit_message(
            content=self.renderizar(),
            view=None,
            allowed_mentions=discord.AllowedMentions(users=True),
        )


@bot.tree.command(name="ping", description="Testa se o bot do Blue Lock Rivals está online")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message("⚽ Pong! Bot do Blue Lock Rivals ativo.")


@bot.tree.command(name="scrim", description="Abre a escalação de scrim do time no Blue Lock Rivals")
async def scrim(interaction: discord.Interaction):
    view = ScrimView()
    await interaction.response.send_message(
        view.gerar_mensagem(),
        view=view,
        allowed_mentions=discord.AllowedMentions(users=True),
    )
    msg = await interaction.original_response()
    scrim_ativa["view"] = view
    scrim_ativa["mensagem"] = msg


@bot.tree.command(name="add", description="Adiciona ou substitui um jogador em uma posição da scrim ativa")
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
    if jogador.id in blacklist_ids:
        await interaction.response.send_message(
            f"⛔ {jogador.mention} está na **Black List** e não pode ser escalado!",
            ephemeral=True,
        )
        return

    view = scrim_ativa.get("view")
    msg = scrim_ativa.get("mensagem")

    if not view or view.cancelada or not msg:
        await interaction.response.send_message(
            "❌ Não há nenhuma scrim aberta! Use `/scrim` para criar uma escalação primeiro.",
            ephemeral=True,
        )
        return

    pos_escolhida = posicao.value
    user_mention = jogador.mention

    pos_anterior = view.encontrar_posicao_do_usuario(user_mention)
    if pos_anterior is not None:
        view.vagas[pos_anterior] = {"nome": None, "estilo": None}

    view.vagas[pos_escolhida] = {"nome": user_mention, "estilo": None}

    try:
        await msg.edit(
            content=view.gerar_mensagem(),
            view=view,
            allowed_mentions=discord.AllowedMentions(users=True),
        )
        await interaction.response.send_message(
            f"✅ {jogador.mention} foi colocado como **{pos_escolhida}** na escalação!",
            ephemeral=True,
        )
    except discord.HTTPException:
        scrim_ativa["view"] = None
        scrim_ativa["mensagem"] = None
        await interaction.response.send_message(
            "❌ A mensagem da scrim não existe mais. Abra uma nova com `/scrim`.",
            ephemeral=True,
        )


@bot.tree.command(name="remove", description="Remove um jogador da escalação de scrim ativa")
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
        alvo_mention = jogador.mention
        pos_alvo = view.encontrar_posicao_do_usuario(alvo_mention)
        if not pos_alvo:
            await interaction.response.send_message(
                f"⚠️ {jogador.mention} não está na escalação atual.",
                ephemeral=True,
            )
            return
        nome_removido = alvo_mention

    view.vagas[pos_alvo] = {"nome": None, "estilo": None}

    try:
        await msg.edit(
            content=view.gerar_mensagem(),
            view=view,
            allowed_mentions=discord.AllowedMentions(users=True),
        )
        await interaction.response.send_message(
            f"✅ {nome_removido} foi removido da posição **{pos_alvo}**.",
            ephemeral=True,
        )
    except discord.HTTPException:
        scrim_ativa["view"] = None
        scrim_ativa["mensagem"] = None
        await interaction.response.send_message(
            "❌ A mensagem da scrim não existe mais. Abra uma nova com `/scrim`.",
            ephemeral=True,
        )


@bot.tree.command(name="cancel_scrim", description="Cancela a escalação de scrim ativa")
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
    description="Envia duas mensagens de escalação (Time A e Time B) com posições e estilos",
)
async def tryout(interaction: discord.Interaction):
    estado = TryoutEstado()
    view_a = TryoutTimeView(estado, "A")
    view_b = TryoutTimeView(estado, "B")

    await interaction.response.send_message(
        estado.gerar_texto_time("A"),
        view=view_a,
        allowed_mentions=discord.AllowedMentions(users=True),
    )
    msg_a = await interaction.original_response()
    msg_b = await interaction.followup.send(
        estado.gerar_texto_time("B"),
        view=view_b,
        wait=True,
        allowed_mentions=discord.AllowedMentions(users=True),
    )

    tryout_ativo["estado"] = estado
    tryout_ativo["msg_a"] = msg_a
    tryout_ativo["msg_b"] = msg_b
    tryout_ativo["view_a"] = view_a
    tryout_ativo["view_b"] = view_b


@bot.tree.command(
    name="add_tryout",
    description="Adiciona ou move um jogador para o Time A ou Time B no tryout ativo",
)
@app_commands.describe(
    jogador="Jogador que será escalado",
    time="Escolha Time A ou Time B",
    posicao="Posição na escalação",
)
@app_commands.choices(
    time=[
        app_commands.Choice(name="Time A", value="A"),
        app_commands.Choice(name="Time B", value="B"),
    ],
    posicao=[
        app_commands.Choice(name="CF", value="CF"),
        app_commands.Choice(name="RW", value="RW"),
        app_commands.Choice(name="LW", value="LW"),
        app_commands.Choice(name="CM", value="CM"),
        app_commands.Choice(name="GK", value="GK"),
    ],
)
async def add_tryout(
    interaction: discord.Interaction,
    jogador: discord.Member,
    time: app_commands.Choice[str],
    posicao: app_commands.Choice[str],
):
    if jogador.id in blacklist_ids:
        await interaction.response.send_message(
            f"⛔ {jogador.mention} está na **Black List** e não pode entrar no tryout!",
            ephemeral=True,
        )
        return

    estado = tryout_ativo.get("estado")
    if not estado or estado.cancelado:
        await interaction.response.send_message(
            "❌ Não há nenhum tryout ativo! Use `/tryout` primeiro.",
            ephemeral=True,
        )
        return

    time_alvo = time.value
    pos_alvo = posicao.value
    user_mention = jogador.mention

    vaga_antiga = estado.encontrar_vaga_do_usuario(user_mention)
    time_antigo = None
    if vaga_antiga:
        time_antigo, pos_antiga = vaga_antiga
        estado.times[time_antigo][pos_antiga] = {"nome": None, "estilo": None}

    estado.times[time_alvo][pos_alvo] = {"nome": user_mention, "estilo": None}

    await estado.atualizar_mensagem_time(time_alvo)
    if time_antigo and time_antigo != time_alvo:
        await estado.atualizar_mensagem_time(time_antigo)

    await interaction.response.send_message(
        f"✅ {jogador.mention} foi escalado como **{pos_alvo}** no **Time {time_alvo}**!",
        ephemeral=True,
    )


@bot.tree.command(
    name="remove_tryout",
    description="Remove um jogador do tryout ativo",
)
@app_commands.describe(
    jogador="Jogador que deseja remover",
    time="Ou escolha o time (A ou B) junto com a posição",
    posicao="Posição para esvaziar",
)
@app_commands.choices(
    time=[
        app_commands.Choice(name="Time A", value="A"),
        app_commands.Choice(name="Time B", value="B"),
    ],
    posicao=[
        app_commands.Choice(name="CF", value="CF"),
        app_commands.Choice(name="RW", value="RW"),
        app_commands.Choice(name="LW", value="LW"),
        app_commands.Choice(name="CM", value="CM"),
        app_commands.Choice(name="GK", value="GK"),
    ],
)
async def remove_tryout(
    interaction: discord.Interaction,
    jogador: discord.Member = None,
    time: app_commands.Choice[str] = None,
    posicao: app_commands.Choice[str] = None,
):
    estado = tryout_ativo.get("estado")
    if not estado or estado.cancelado:
        await interaction.response.send_message(
            "❌ Não há nenhum tryout ativo! Use `/tryout` primeiro.",
            ephemeral=True,
        )
        return

    if jogador:
        vaga = estado.encontrar_vaga_do_usuario(jogador.mention)
        if not vaga:
            await interaction.response.send_message(
                f"⚠️ {jogador.mention} não está no tryout atual.",
                ephemeral=True,
            )
            return
        time_alvo, pos_alvo = vaga
        removido = jogador.mention
    elif time and posicao:
        time_alvo = time.value
        pos_alvo = posicao.value
        removido = estado.times[time_alvo][pos_alvo]["nome"]
        if not removido:
            await interaction.response.send_message(
                f"⚠️ A vaga **{pos_alvo}** do **Time {time_alvo}** já está vazia.",
                ephemeral=True,
            )
            return
    else:
        await interaction.response.send_message(
            "⚠️ Escolha um **jogador** ou informe o **time e a posição** para remover.",
            ephemeral=True,
        )
        return

    estado.times[time_alvo][pos_alvo] = {"nome": None, "estilo": None}
    await estado.atualizar_mensagem_time(time_alvo)

    await interaction.response.send_message(
        f"✅ {removido} foi removido da posição **{pos_alvo}** do **Time {time_alvo}**.",
        ephemeral=True,
    )


@bot.tree.command(
    name="cancel_tryout",
    description="Cancela o tryout ativo e apaga as escalações dos Times A e B",
)
async def cancel_tryout(interaction: discord.Interaction):
    estado = tryout_ativo.get("estado")
    msg_a = tryout_ativo.get("msg_a")
    msg_b = tryout_ativo.get("msg_b")
    view_a = tryout_ativo.get("view_a")
    view_b = tryout_ativo.get("view_b")

    if not estado or estado.cancelado:
        await interaction.response.send_message(
            "⚠️ Não há nenhum tryout ativo no momento.",
            ephemeral=True,
        )
        return

    estado.cancelado = True
    if view_a:
        view_a.encerrar()
    if view_b:
        view_b.encerrar()

    for msg in (msg_a, msg_b):
        if msg:
            try:
                await msg.delete()
            except discord.HTTPException:
                pass

    tryout_ativo["estado"] = None
    tryout_ativo["msg_a"] = None
    tryout_ativo["msg_b"] = None
    tryout_ativo["view_a"] = None
    tryout_ativo["view_b"] = None

    await interaction.response.send_message("🚫 **O tryout foi cancelado.**")


@bot.tree.command(
    name="teste",
    description="Abre o molde de resultado de teste para selecionar jogador, avaliador, resultado e ranking",
)
async def teste(interaction: discord.Interaction):
    view = TesteMoldeView(interaction.user.id)
    await interaction.response.send_message(
        view.gerar_molde(),
        view=view,
        allowed_mentions=discord.AllowedMentions(users=True, roles=True),
    )


@bot.tree.command(
    name="resultado_scrim",
    description="Abre o painel para anunciar o resultado da scrim",
)
async def resultado_scrim(interaction: discord.Interaction):
    painel = ScrimResultadoPainel(interaction.user.id)
    await interaction.response.send_message(
        painel.gerar_mensagem(),
        view=painel,
        allowed_mentions=discord.AllowedMentions(users=True),
    )


@bot.tree.command(
    name="resultado_tryout",
    description="Abre o painel para anunciar o resultado do tryout (Time A ou Time B, placar e destaques)",
)
async def resultado_tryout(interaction: discord.Interaction):
    controlador = ControladorTryout(interaction.user.id)
    await interaction.response.send_message(
        controlador.renderizar(),
        view=controlador,
        allowed_mentions=discord.AllowedMentions(users=True),
    )


@bot.tree.command(
    name="black_list",
    description="Adiciona um jogador à Black List (bloqueia entrada em scrim, tryout e /add)",
)
@app_commands.describe(
    jogador="Jogador que será bloqueado das escalações",
    motivo="Motivo opcional da punição",
)
async def black_list(
    interaction: discord.Interaction,
    jogador: discord.Member,
    motivo: str = None,
):
    if jogador.id in blacklist_ids:
        await interaction.response.send_message(
            f"⚠️ {jogador.mention} já está na **Black List**.",
            ephemeral=True,
        )
        return

    blacklist_ids.add(jogador.id)
    salvar_blacklist(blacklist_ids)

    texto_motivo = f"\n📝 **Motivo:** {motivo}" if motivo else ""
    await interaction.response.send_message(
        f"⛔ {jogador.mention} foi adicionado à **Black List** por {interaction.user.mention} e está bloqueado de todas as escalações (Scrim, Tryout e `/add`).{texto_motivo}"
    )


@bot.tree.command(
    name="unblacklist",
    description="Remove um jogador da Black List",
)
@app_commands.describe(jogador="Jogador que será liberado para jogar novamente")
async def unblacklist(interaction: discord.Interaction, jogador: discord.Member):
    if jogador.id not in blacklist_ids:
        await interaction.response.send_message(
            f"⚠️ {jogador.mention} não está na **Black List**.",
            ephemeral=True,
        )
        return

    blacklist_ids.remove(jogador.id)
    salvar_blacklist(blacklist_ids)

    await interaction.response.send_message(
        f"✅ {jogador.mention} foi removido da **Black List** e já pode entrar nas escalações."
    )


if __name__ == "__main__":
    keep_alive()
    token = os.getenv("DISCORD_TOKEN")
    if token:
        bot.run(token)
    else:
        print("Erro: DISCORD_TOKEN não configurado.")

"""Grafo ADK: validação, bifurcação, esperas humanas e junções explícitas."""

import asyncio
import unicodedata
from functools import partial
from uuid import uuid4

from google.adk.agents.context import Context
from google.adk.events import RequestInput
from google.adk.plugins.base_plugin import BasePlugin
from google.adk.workflow import START, JoinNode, Workflow, node

from esteira.politica import calcular
from esteira.sistemas import ClienteSistemas


def email_da_pessoa(nome):
    partes = "".join(
        c for c in unicodedata.normalize("NFKD", nome.lower()) if not unicodedata.combining(c)
    ).split()
    return f"{partes[0]}.{partes[-1]}@nimbus.dev"


class AuditoriaPlugin(BasePlugin):
    def __init__(self, repositorio):
        super().__init__(name="auditoria")
        self.repo = repositorio

    async def on_event_callback(self, *, invocation_context, event):
        if event.node_info and event.output is not None:
            await self.repo.auditar(
                invocation_context.session.id,
                "workflow",
                {"no": event.author, "caminho": event.node_info.path},
            )


def construir_workflow(repo, interpretador_factory, diretorio_factory, sistemas_url):
    def auditor(ctx):
        return partial(repo.auditar, ctx.session.id)

    @node
    async def interpretar(ctx: Context, node_input):
        atual = repo.obter(ctx.session.id)
        texto = (
            node_input.get("texto", "")
            if isinstance(node_input, dict)
            else repo.texto(ctx.session.id)
        )
        diretorio = diretorio_factory(auditor(ctx))
        agente = interpretador_factory(diretorio, auditor(ctx))
        extraido = await agente.extrair(texto, atual["pedido"])
        # Saída do agente é registrada explicitamente, não inferida de eventos do nó.
        await auditor(ctx)("pedido_estruturado", extraido)
        pedido, erros, gestor = await diretorio.validar(extraido)
        if pedido.get("tipo") == "admissao" and not erros:
            pedido["email"] = email_da_pessoa(pedido["pessoa"])
        repo.atualizar(ctx.session.id, pedido=pedido, pendencia=None)
        ctx.route = "perguntar" if erros else pedido["tipo"]
        return {"pedido": pedido, "erros": erros, "gestor": gestor}

    @node
    async def perguntar(ctx: Context, node_input):
        pendencia = {
            "id": str(uuid4()),
            "tipo": "dado_faltante",
            "mensagem": "Informe ou corrija: " + "; ".join(node_input["erros"]),
        }
        repo.atualizar(ctx.session.id, pendencia=pendencia, situacao="aguardando_resposta")
        await auditor(ctx)("pergunta_rh", pendencia)
        return RequestInput(
            interrupt_id=pendencia["id"],
            message=pendencia["mensagem"],
            response_schema={
                "type": "object",
                "properties": {"texto": {"type": "string"}},
                "required": ["texto"],
            },
        )

    @node
    async def planejar(ctx: Context, node_input):
        pedido = node_input["pedido"]
        plano = {**node_input, "acessos": calcular(pedido["time"], pedido["nivel"])}
        await auditor(ctx)("politica", plano)
        return plano

    def ramo(sistema, revogar=False):
        @node(name=("revogar_" if revogar else "criar_") + sistema)
        async def executar(ctx: Context, node_input):
            pedido = node_input["pedido"]
            cliente = ClienteSistemas(sistemas_url, auditor(ctx), ctx.session.id)
            if revogar:
                resultado = await cliente.revogar(sistema, pedido["email"])
            else:
                comuns = [a for a in node_input["acessos"] if not a["sensivel"]]
                resultado = await cliente.provisionar(sistema, pedido["email"], comuns)
            repo.acessos(ctx.session.id, "revogados" if revogar else "criados", resultado)
            return resultado

        return executar

    @node
    async def aprovar(ctx: Context, node_input):
        sensiveis = [a for a in node_input["acessos"] if a["sensivel"]]
        if not sensiveis:
            return {"aprovado": False}
        pendencia = {
            "id": str(uuid4()),
            "tipo": "aprovacao",
            "mensagem": "O gestor aprova os acessos sensíveis?",
            "gestor": node_input["gestor"],
            "acessos": sensiveis,
        }
        repo.atualizar(ctx.session.id, pendencia=pendencia, situacao="aguardando_resposta")
        await auditor(ctx)("solicitacao_aprovacao", pendencia)
        return RequestInput(
            interrupt_id=pendencia["id"],
            message=pendencia["mensagem"],
            payload=pendencia,
            response_schema={
                "type": "object",
                "properties": {"aprovado": {"type": "boolean"}},
                "required": ["aprovado"],
            },
        )

    @node
    async def sensiveis(ctx: Context, node_input):
        if node_input.get("aprovado") is not True:
            return []
        pedido = repo.obter(ctx.session.id)["pedido"]
        acessos = [a for a in calcular(pedido["time"], pedido["nivel"]) if a["sensivel"]]
        cliente = ClienteSistemas(sistemas_url, auditor(ctx), ctx.session.id)
        resultados = await asyncio.gather(
            *(
                cliente.provisionar(s, pedido["email"], acessos)
                for s in ("email", "github", "chat", "nuvem")
            )
        )
        recursos = [r for grupo in resultados for r in grupo]
        repo.acessos(ctx.session.id, "criados", recursos)
        return recursos

    @node
    async def concluir(ctx: Context, node_input):
        repo.atualizar(ctx.session.id, situacao="concluido", pendencia=None)
        await auditor(ctx)("conclusao", {"situacao": "concluido"})
        return {"situacao": "concluido"}

    criadores = tuple(ramo(s) for s in ("email", "github", "chat", "nuvem"))
    revogadores = tuple(ramo(s, True) for s in ("email", "github", "chat", "nuvem"))
    unir_admissao = JoinNode(name="juntar_admissao")
    unir_desligamento = JoinNode(name="juntar_desligamento")
    return Workflow(
        name="esteira",
        edges=[
            (
                START,
                interpretar,
                {"perguntar": perguntar, "admissao": planejar, "desligamento": revogadores},
            ),
            (perguntar, interpretar),
            (planejar, (*criadores, aprovar)),
            (aprovar, sensiveis),
            ((*criadores, sensiveis), unir_admissao, concluir),
            (revogadores, unir_desligamento, concluir),
        ],
    )

"""Contrato HTTP do desafio; cada escrita aguarda conclusão ou pausa humana."""

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types
from pydantic import BaseModel, Field

from esteira.persistencia import Repositorio
from esteira.workflow import AuditoriaPlugin, construir_workflow


class AbrirPedido(BaseModel):
    texto: str = Field(min_length=1, max_length=20000)


class ResponderPedido(BaseModel):
    pendencia_id: str
    resposta: dict


def criar_app(
    *, diretorio_factory=None, interpretador_factory=None, dados_dir=None, sistemas_url=None
):
    load_dotenv()
    pasta = Path(dados_dir or os.getenv("ESTEIRA_DATA_DIR", "var/esteira"))
    pasta.mkdir(parents=True, exist_ok=True)
    repo = Repositorio(str(pasta / "pedidos.sqlite3"))
    sessoes = SqliteSessionService(str(pasta / "sessoes.sqlite3"))
    if diretorio_factory is None:
        from esteira.interpretacao import Diretorio

        def diretorio_factory(auditar):
            return Diretorio(os.getenv("DIRETORIO_URL", "http://localhost:8765/mcp"), auditar)

    if interpretador_factory is None:
        from esteira.interpretacao import Interpretador

        def interpretador_factory(diretorio, auditar):
            return Interpretador(diretorio, auditar)

    grafo = construir_workflow(
        repo,
        interpretador_factory,
        diretorio_factory,
        sistemas_url or os.getenv("SISTEMAS_URL", "http://localhost:8100"),
    )
    runner = Runner(
        app=App(name="esteira", root_agent=grafo, plugins=[AuditoriaPlugin(repo)]),
        session_service=sessoes,
    )
    trava = asyncio.Lock()

    @asynccontextmanager
    async def lifespan(app):
        yield
        await runner.close()

    app = FastAPI(title="Esteira de acessos da Nimbus", lifespan=lifespan)
    app.state.repo = repo

    def buscar(pedido_id):
        pedido = repo.obter(pedido_id)
        if pedido is None:
            raise HTTPException(404, "Pedido não encontrado")
        return pedido

    async def executar(pedido_id, mensagem):
        try:
            # Consumir até o fim: RequestInput pausa só seu ramo; irmãos ainda trabalham.
            async for _ in runner.run_async(
                user_id="rh", session_id=pedido_id, new_message=mensagem
            ):
                pass
        except Exception as erro:  # noqa: BLE001 - fronteira HTTP; BaseException de pausa não é capturada
            # Não devolver mensagens de SDK que possam conter credenciais ou URLs privadas.
            await repo.auditar(
                pedido_id,
                "falha",
                {
                    "classe": type(erro).__name__,
                    "mensagem": "Falha de execução; confira configuração e disponibilidade dos serviços.",
                },
            )
            repo.atualizar(pedido_id, situacao="falhou", pendencia=None)
        return buscar(pedido_id)

    @app.post("/pedidos", status_code=201)
    async def abrir(corpo: AbrirPedido):
        async with trava:
            pedido = repo.criar(corpo.texto)
            pedido_id = pedido["pedido_id"]
            await sessoes.create_session(app_name="esteira", user_id="rh", session_id=pedido_id)
            await repo.auditar(pedido_id, "solicitacao_rh", {"texto": corpo.texto})
            return await executar(
                pedido_id, types.Content(role="user", parts=[types.Part(text=corpo.texto)])
            )

    @app.post("/pedidos/{pedido_id}/respostas")
    async def responder(pedido_id: str, corpo: ResponderPedido):
        async with trava:
            atual = buscar(pedido_id)
            pendencia = atual["pendencia"]
            if pendencia is None or pendencia["id"] != corpo.pendencia_id:
                raise HTTPException(409, "Não existe pendência com esse id nesse pedido")
            if pendencia["tipo"] == "aprovacao":
                if type(corpo.resposta.get("aprovado")) is not bool:
                    raise HTTPException(422, "A resposta deve conter aprovado: true ou false")
                etapa = "decisao_gestor"
            else:
                if (
                    not isinstance(corpo.resposta.get("texto"), str)
                    or not corpo.resposta["texto"].strip()
                ):
                    raise HTTPException(422, "A resposta deve conter texto não vazio")
                etapa = "resposta_rh"
            await repo.auditar(
                pedido_id,
                etapa,
                {
                    "pendencia_id": corpo.pendencia_id,
                    "resposta": corpo.resposta,
                    "gestor": pendencia.get("gestor"),
                },
            )
            repo.atualizar(pedido_id, pendencia=None)
            mensagem = types.Content(
                role="user",
                parts=[
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=corpo.pendencia_id, name="adk_request_input", response=corpo.resposta
                        )
                    )
                ],
            )
            return await executar(pedido_id, mensagem)

    @app.get("/pedidos/{pedido_id}")
    async def consultar(pedido_id: str):
        return buscar(pedido_id)

    @app.get("/pedidos/{pedido_id}/trilha")
    async def trilha(pedido_id: str):
        buscar(pedido_id)
        return repo.trilha(pedido_id)

    return app


def main():
    load_dotenv()
    uvicorn.run(
        "esteira.api:criar_app",
        factory=True,
        host="127.0.0.1",
        port=int(os.getenv("ESTEIRA_PORT", "8000")),
    )


if __name__ == "__main__":
    main()

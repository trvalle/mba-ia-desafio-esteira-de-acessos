import json

import httpx
import pytest

from esteira.sistemas import ClienteSistemas


@pytest.mark.asyncio
async def test_nuvem_grava_e_falha_nao_duplica_e_revoga_papeis_fora_da_politica():
    atribuicoes = []
    escritas = []
    trilha = []

    async def auditar(etapa, detalhe):
        trilha.append(detalhe)

    async def sem_espera(tentativa):
        pass

    def servidor(request):
        if request.method == "GET":
            email = request.url.params["email"]
            return httpx.Response(
                200, json={"atribuicoes": [a for a in atribuicoes if a["email"] == email]}
            )
        escritas.append((request.method, request.url.path))
        if request.method == "POST":
            atribuicoes.append({**json.loads(request.content), "id": "1"})
            return httpx.Response(504, json={"erro": "gravou"})
        alvo = request.url.path.rsplit("/", 1)[1]
        atribuicoes[:] = [a for a in atribuicoes if a["id"] != alvo]
        return httpx.Response(504, json={"erro": "removeu"})

    cliente = ClienteSistemas(
        "http://nimbus", auditar, "pedido", transport=httpx.MockTransport(servidor)
    )
    cliente._esperar = sem_espera
    acessos = [{"sistema": "nuvem", "recurso": "leitura-basica"}]
    assert await cliente.provisionar("nuvem", "pessoa@nimbus.dev", acessos) == [
        "nuvem:leitura-basica"
    ]
    await cliente.provisionar("nuvem", "pessoa@nimbus.dev", acessos)
    assert len(atribuicoes) == 1
    assert len(escritas) == 1
    atribuicoes.extend(
        [
            {"id": "2", "email": "pessoa@nimbus.dev", "papel": "extra"},
            {"id": "3", "email": "outro@nimbus.dev", "papel": "extra"},
        ]
    )
    assert await cliente.revogar("nuvem", "pessoa@nimbus.dev") == [
        "nuvem:extra",
        "nuvem:leitura-basica",
    ]
    assert len(escritas) == 3
    assert atribuicoes == [{"id": "3", "email": "outro@nimbus.dev", "papel": "extra"}]
    assert any(d["status"] == 504 for d in trilha)
    assert all({"metodo", "url", "corpo", "status", "resultado"} <= d.keys() for d in trilha)


@pytest.mark.asyncio
async def test_chat_repeticao_tem_chave_estavel_e_leitura_sem_timeout():
    chaves = []
    registros = []
    trilha = []

    async def auditar(etapa, detalhe):
        trilha.append(detalhe)

    async def sem_espera(tentativa):
        pass

    def servidor(request):
        assert request.extensions["timeout"]["read"] is None
        if request.method == "GET":
            return httpx.Response(200, json={"registros": registros})
        chaves.append(request.headers["Idempotency-Key"])
        if len(chaves) < 4:
            return httpx.Response(503)
        registros.append(json.loads(request.content))
        return httpx.Response(504)

    cliente = ClienteSistemas(
        "http://nimbus", auditar, "pedido", transport=httpx.MockTransport(servidor)
    )
    cliente._esperar = sem_espera
    await cliente.provisionar(
        "chat", "pessoa@nimbus.dev", [{"sistema": "chat", "recurso": "geral"}]
    )
    assert len(chaves) == 4
    assert len(set(chaves)) == 1
    assert len(registros) == 1
    assert len(trilha) == 9


@pytest.mark.asyncio
async def test_revogacao_email_indisponivel_e_erro_depois_de_remover():
    contas = ["pessoa@nimbus.dev", "outro@nimbus.dev"]
    chamadas = []

    async def auditar(etapa, detalhe):
        chamadas.append(detalhe)

    async def sem_espera(tentativa):
        pass

    def servidor(request):
        if request.method == "GET":
            return httpx.Response(200, json={"contas": contas.copy()})
        exclusoes = sum(d["metodo"] == "DELETE" for d in chamadas)
        if exclusoes < 2:
            return httpx.Response(503)
        contas.remove("pessoa@nimbus.dev")
        return httpx.Response(504)

    cliente = ClienteSistemas(
        "http://nimbus", auditar, "pedido", transport=httpx.MockTransport(servidor)
    )
    cliente._esperar = sem_espera
    assert await cliente.revogar("email", "pessoa@nimbus.dev") == ["email:conta"]
    assert contas == ["outro@nimbus.dev"]
    assert sum(d["metodo"] == "DELETE" for d in chamadas) == 3


@pytest.mark.asyncio
async def test_erro_transporte_auditado_e_retentado():
    trilha = []

    async def auditar(etapa, detalhe):
        trilha.append(detalhe)

    async def sem_espera(tentativa):
        pass

    def servidor(request):
        if not trilha:
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(200, json={"contas": ["pessoa@nimbus.dev"]})

    cliente = ClienteSistemas(
        "http://nimbus", auditar, "pedido", transport=httpx.MockTransport(servidor)
    )
    cliente._esperar = sem_espera
    await cliente.provisionar(
        "email", "pessoa@nimbus.dev", [{"sistema": "email", "recurso": "conta"}]
    )
    assert trilha[0]["status"] is None
    assert trilha[0]["resultado"] == {"erro": "ConnectError"}

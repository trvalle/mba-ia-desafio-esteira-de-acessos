"""Revisita independente do resultado esperado; integração real é opt-in.

Offline: pytest tests/test_falhas_revisita.py -k 'not reais'
Real: NIMBUS_INTEGRACAO=1 pytest tests/test_falhas_revisita.py -k reais
Os casos reais resetam Nimbus: executar sequencialmente com serviços exclusivos.
Nenhum caso usa Gemini ou importa código de nimbus.
"""

import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from esteira.politica import calcular
from esteira.sistemas import ClienteSistemas

ALVO = "revisita.qa@nimbus.dev"
OUTRO = "terceiro.qa@nimbus.dev"
RECURSOS = {"email": "conta", "github": "risco", "chat": "geral", "nuvem": "leitura-basica"}

# Expectativas transcritas da política original, sem importar helpers de produção.
PERFIS = {
    "pagamentos": ({"pagamentos"}, {"geral", "avisos", "pagamentos"}, "pagamentos-leitura"),
    "risco": ({"risco"}, {"geral", "avisos", "risco"}, "risco-leitura"),
    "plataforma": (
        {"plataforma", "infraestrutura"},
        {"geral", "avisos", "plataforma"},
        "infra-leitura",
    ),
    "dados": ({"dados"}, {"geral", "avisos", "dados"}, "dados-leitura"),
}
NIVEIS = {
    "junior": set(),
    "pleno": {"deploy-homolog"},
    "senior": {"deploy-homolog", "deploy-producao"},
}


@pytest.mark.parametrize("time", PERFIS)
@pytest.mark.parametrize("nivel", NIVEIS)
def test_doze_perfis_exatos(time, nivel):
    github, chat, papel_time = PERFIS[time]
    esperado = {("email", "conta", False)}
    esperado.update(("github", r, r == "infraestrutura") for r in github)
    esperado.update(("chat", r, False) for r in chat)
    esperado.update(
        ("nuvem", r, r == "deploy-producao") for r in {"leitura-basica", papel_time} | NIVEIS[nivel]
    )
    atual = calcular(time, nivel)
    assert {(a["sistema"], a["recurso"], a["sensivel"]) for a in atual} == esperado
    assert len(atual) == len(esperado)


class ContratoHttp:
    """Double de protocolo que registra efeitos; não chama funções da solução."""

    def __init__(self, sistema, modo):
        self.sistema = sistema
        self.modo = modo
        self.pessoas = {OUTRO}
        self.escritas = []
        self.tentativas = {}

    async def __call__(self, request):
        recurso = RECURSOS[self.sistema]
        if request.method == "GET":
            if self.sistema == "email":
                corpo = {"contas": sorted(self.pessoas)}
            elif self.sistema == "github":
                membros = sorted(self.pessoas) if f"/times/{recurso}/" in request.url.path else []
                corpo = {"membros": membros}
            elif self.sistema == "chat":
                pessoas = self.pessoas if f"/canais/{recurso}/" in request.url.path else []
                corpo = {"registros": [{"id": p, "email": p} for p in pessoas]}
            else:
                corpo = {
                    "atribuicoes": [{"id": "atribuicao-alvo", "email": ALVO, "papel": recurso}]
                    if ALVO in self.pessoas and request.url.params["email"] == ALVO
                    else []
                }
            return httpx.Response(200, json=corpo)
        assert request.extensions["timeout"]["read"] is None
        self.tentativas[request.method] = self.tentativas.get(request.method, 0) + 1
        if self.modo == "indisponivel" and self.tentativas[request.method] <= 2:
            self.escritas.append((request.method, "nenhum"))
            return httpx.Response(503)
        if request.method == "DELETE":
            assert ALVO in self.pessoas, "DELETE repetido após efeito aplicado"
            self.pessoas.remove(ALVO)
            efeito = "removido"
        else:
            assert ALVO not in self.pessoas, "Criação repetida após efeito aplicado"
            if self.sistema == "chat":
                assert request.headers["Idempotency-Key"]
            self.pessoas.add(ALVO)
            efeito = "criado"
        self.escritas.append((request.method, efeito))
        if self.modo == "lento":
            await asyncio.sleep(0.02)
        if self.modo == "grava_e_falha":
            return httpx.Response(504, json={"erro": "efeito aplicado"})
        return httpx.Response(204 if request.method == "DELETE" else 201)


@pytest.mark.asyncio
@pytest.mark.parametrize("sistema", RECURSOS)
@pytest.mark.parametrize("modo", ["grava_e_falha", "lento", "indisponivel"])
async def test_quatro_sistemas_efeitos_unicos_offline(sistema, modo):
    servidor = ContratoHttp(sistema, modo)
    trilha = []

    async def auditar(etapa, detalhe):
        trilha.append(detalhe)

    async def sem_espera(tentativa):
        pass

    cliente = ClienteSistemas(
        "http://teste", auditar, "pedido", transport=httpx.MockTransport(servidor)
    )
    cliente._esperar = sem_espera
    acesso = {"sistema": sistema, "recurso": RECURSOS[sistema], "sensivel": False}
    # Também desafia duplicação na entrada, sem depender de calcular().
    assert await cliente.provisionar(sistema, ALVO, [acesso, acesso]) == [
        f"{sistema}:{RECURSOS[sistema]}"
    ]
    escritas_antes = list(servidor.escritas)
    await cliente.provisionar(sistema, ALVO, [acesso])
    assert servidor.escritas == escritas_antes
    assert servidor.pessoas == {ALVO, OUTRO}
    assert await cliente.revogar(sistema, ALVO) == [f"{sistema}:{RECURSOS[sistema]}"]
    escritas_antes = list(servidor.escritas)
    assert await cliente.revogar(sistema, ALVO) == []
    assert servidor.escritas == escritas_antes
    assert servidor.pessoas == {OUTRO}
    assert [efeito for _, efeito in servidor.escritas if efeito != "nenhum"] == [
        "criado",
        "removido",
    ]
    assert len([d for d in trilha if d["metodo"] != "GET"]) == len(servidor.escritas)
    assert all({"metodo", "url", "corpo", "status", "resultado"} <= d.keys() for d in trilha)


@pytest.mark.asyncio
@pytest.mark.skipif(os.getenv("NIMBUS_INTEGRACAO") != "1", reason="Nimbus real destrutivo opt-in")
@pytest.mark.parametrize("sistema", RECURSOS)
@pytest.mark.parametrize("modo", ["grava_e_falha", "lento"])
async def test_matriz_falhas_reais(sistema, modo):
    """~15s para 8 casos; não rodar junto de outra suíte que usa /admin."""
    trilha = []

    async def auditar(etapa, detalhe):
        trilha.append({"etapa": etapa, "detalhe": detalhe})

    evidencia = {
        "inicio": datetime.now(UTC).isoformat(),
        "sistema": sistema,
        "modo": modo,
        "escopo": "Cliente HTTP e Nimbus reais, sem Gemini",
        "status": "executando",
    }
    destino = (
        Path(__file__).resolve().parents[1] / "docs/evidencias" / f"revisita-{sistema}-{modo}.json"
    )
    async with httpx.AsyncClient(base_url="http://localhost:8100", timeout=30) as admin:
        try:
            (await admin.post("/admin/reset")).raise_for_status()
            terceiro_antes = (
                await admin.get("/admin/estado", params={"email": "priscila.alencar@nimbus.dev"})
            ).json()
            cliente = ClienteSistemas("http://localhost:8100", auditar, "revisita-real")
            config = {"modo": modo, "vezes": 1, **({"ms": 100} if modo == "lento" else {})}
            (await admin.post("/admin/falhas", json={sistema: config})).raise_for_status()
            acesso = {"sistema": sistema, "recurso": RECURSOS[sistema], "sensivel": False}
            await cliente.provisionar(sistema, ALVO, [acesso])
            await cliente.provisionar(sistema, ALVO, [acesso])
            evidencia["estado_criado"] = (
                await admin.get("/admin/estado", params={"email": ALVO})
            ).json()
            (await admin.post("/admin/falhas", json={sistema: config})).raise_for_status()
            await cliente.revogar(sistema, ALVO)
            await cliente.revogar(sistema, ALVO)
            registro = (await admin.get("/admin/registro")).json()
            escritas = [r for r in registro if r["efeito"] != "nenhum"]
            assert [r["efeito"] for r in escritas] == ["criado", "removido"]
            assert all(r["sistema"] == sistema for r in escritas)
            assert (
                await admin.get("/admin/estado", params={"email": "priscila.alencar@nimbus.dev"})
            ).json() == terceiro_antes
            # Os GETs das repetições verificam ausência; também verificamos os efeitos reais.
            assert len([d for d in trilha if d["detalhe"]["metodo"] != "GET"]) == 2
            evidencia["estado_final"] = (
                await admin.get("/admin/estado", params={"email": ALVO})
            ).json()
            evidencia["status"] = "aprovado"
        except Exception as erro:
            evidencia.update(
                status="falhou", erro={"classe": type(erro).__name__, "mensagem": str(erro)}
            )
            raise
        finally:
            evidencia["fim"] = datetime.now(UTC).isoformat()
            evidencia["trilha"] = trilha
            try:
                evidencia["registro"] = (await admin.get("/admin/registro")).json()
            finally:
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_text(
                    json.dumps(evidencia, ensure_ascii=False, indent=2), encoding="utf-8"
                )

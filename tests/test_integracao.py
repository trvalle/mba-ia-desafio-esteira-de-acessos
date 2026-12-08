"""Opt-in: Nimbus/MCP reais e ADK real, modelo controlado; NÃO é E2E Gemini.

Exige serviços locais exclusivos: este teste restaura estado e configura falhas.
PowerShell: $env:NIMBUS_INTEGRACAO='1'; uv run pytest tests/test_integracao.py
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from esteira.api import criar_app
from esteira.interpretacao import Interpretador

pytestmark = pytest.mark.skipif(
    os.getenv("NIMBUS_INTEGRACAO") != "1", reason="Integração destrutiva local opt-in"
)
RAIZ = Path(__file__).resolve().parents[1]


class ModeloControlado(BaseLlm):
    model: str = "integracao-controlada-sem-gemini"

    async def generate_content_async(self, llm_request, stream=False):
        contexto = json.loads(llm_request.contents[-1].parts[0].text)
        # JSON de teste explícito: nenhuma simulação de compreensão de português.
        pedido = json.loads(contexto["texto_rh"])
        pedido = {**(contexto["pedido_anterior"] or {}), **pedido}
        pedido = {k: pedido.get(k) for k in ("tipo", "pessoa", "time", "cargo", "nivel")}
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text=json.dumps(pedido))])
        )


def test_fluxo_local_completo(tmp_path):
    evidencia = {
        "escopo": "ADK, MCP e sistemas reais; BaseLlm controlado, sem Gemini",
        "inicio": datetime.now(timezone.utc).isoformat(),
        "status": "em_execucao",
        "verificadores": [],
        "pedidos": {},
    }
    destino = RAIZ / "docs/evidencias/integracao-local.json"
    admin = httpx.Client(base_url="http://localhost:8100", timeout=30)

    def estado(email):
        r = admin.get("/admin/estado", params={"email": email})
        r.raise_for_status()
        return r.json()

    def verificar(email, time=None, cargo=None, nivel=None, sem=False):
        argumentos = [sys.executable, "-m", "nimbus.verificar", "--pessoa", email]
        argumentos += (
            ["--time", time, "--cargo", cargo, "--nivel", nivel] if time else ["--desligado"]
        )
        if sem:
            argumentos += ["--sem-sensiveis"]
        resultado = subprocess.run(
            argumentos, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace"
        )
        evidencia["verificadores"].append(
            {
                "pessoa": email,
                "codigo": resultado.returncode,
                "saida": resultado.stdout,
                "erro": resultado.stderr,
            }
        )
        assert resultado.returncode == 0, resultado.stdout + resultado.stderr

    def app():
        return criar_app(
            dados_dir=tmp_path,
            interpretador_factory=lambda d, a: Interpretador(d, a, ModeloControlado()),
        )

    def abrir(
        client, pessoa, time=None, nivel="pleno", cargo="engenheiro-de-software", tipo="admissao"
    ):
        pedido = {"tipo": tipo, "pessoa": pessoa, "time": time, "nivel": nivel, "cargo": cargo}
        r = client.post("/pedidos", json={"texto": json.dumps(pedido)})
        assert r.status_code == 201
        p = r.json()
        assert set(p) == {"pedido_id", "situacao", "pendencia", "pedido", "acessos"}
        assert p["situacao"] != "falhou", client.get(f"/pedidos/{p['pedido_id']}/trilha").json()
        evidencia["pedidos"][pessoa] = p
        return p

    def responder(client, p, resposta):
        r = client.post(
            f"/pedidos/{p['pedido_id']}/respostas",
            json={"pendencia_id": p["pendencia"]["id"], "resposta": resposta},
        )
        assert r.status_code == 200
        saida = r.json()
        assert saida["situacao"] != "falhou", client.get(f"/pedidos/{p['pedido_id']}/trilha").json()
        evidencia["pedidos"][saida["pedido"]["pessoa"]] = saida
        return saida

    try:
        admin.get("/admin/registro").raise_for_status()
        admin.post("/admin/reset").raise_for_status()
        assert estado("marcos.vieira@nimbus.dev")["email"]
        priscila = estado("priscila.alencar@nimbus.dev")
        log = RAIZ / "var/diretorio-consultas.log"
        log_inicio = log.stat().st_size if log.exists() else 0
        with TestClient(app()) as client:
            p = abrir(client, "Carla Mendes", "risco")
            assert p["situacao"] == "concluido" and p["pendencia"] is None
            verificar("carla.mendes@nimbus.dev", "risco", "engenheiro-de-software", "pleno")
            registro = admin.get("/admin/registro").json()
            escritas = [r for r in registro if r["efeito"] == "criado"]
            sobrepostos = [
                (a["sistema"], b["sistema"])
                for a in escritas
                for b in escritas
                if a["sistema"] != b["sistema"]
                and a["inicio"] < b["fim"]
                and b["inicio"] < a["fim"]
            ]
            assert sobrepostos
            assert set(s for par in sobrepostos for s in par) == {
                "email",
                "github",
                "chat",
                "nuvem",
            }
            evidencia["paralelismo"] = {"pares": sorted(set(sobrepostos)), "escritas": escritas}
            p = abrir(client, "Rodrigo Salles", cargo="analista-de-produto")
            assert p["pendencia"]["tipo"] == "dado_faltante"
            verificar("rodrigo.salles@nimbus.dev")
            p = responder(client, p, {"texto": json.dumps({"time": "Jurídico"})})
            assert p["situacao"] == "aguardando_resposta"
            verificar("rodrigo.salles@nimbus.dev")
            p = responder(client, p, {"texto": json.dumps({"time": "dados"})})
            assert p["situacao"] == "concluido"
            verificar("rodrigo.salles@nimbus.dev", "dados", "analista-de-produto", "pleno")
            p = abrir(client, "Beatriz Nunes", "plataforma", "senior")
            assert p["pendencia"]["tipo"] == "aprovacao"
            assert "Sofia Arantes" in json.dumps(p["pendencia"], ensure_ascii=False)
            verificar(
                "beatriz.nunes@nimbus.dev",
                "plataforma",
                "engenheiro-de-software",
                "senior",
                sem=True,
            )
            p = responder(client, p, {"aprovado": False})
            assert p["situacao"] == "concluido"
            verificar(
                "beatriz.nunes@nimbus.dev",
                "plataforma",
                "engenheiro-de-software",
                "senior",
                sem=True,
            )
            tiago = abrir(client, "Tiago Prado", "plataforma", "senior")
            assert tiago["pendencia"]["tipo"] == "aprovacao"
            trilha_antes = client.get(f"/pedidos/{tiago['pedido_id']}/trilha").json()
        with TestClient(app()) as client:
            assert client.get(f"/pedidos/{tiago['pedido_id']}").json() == tiago
            assert client.get(f"/pedidos/{tiago['pedido_id']}/trilha").json() == trilha_antes
            p = responder(client, tiago, {"aprovado": True})
            assert p["situacao"] == "concluido"
            verificar("tiago.prado@nimbus.dev", "plataforma", "engenheiro-de-software", "senior")
            antes_replay = admin.get("/admin/registro").json()
            assert (
                client.post(
                    f"/pedidos/{p['pedido_id']}/respostas",
                    json={"pendencia_id": tiago["pendencia"]["id"], "resposta": {"aprovado": True}},
                ).status_code
                == 409
            )
            assert admin.get("/admin/registro").json() == antes_replay
            admin.post(
                "/admin/falhas",
                json={
                    "chat": {"modo": "indisponivel", "vezes": 3},
                    "nuvem": {"modo": "grava_e_falha", "vezes": 1},
                },
            ).raise_for_status()
            p = abrir(client, "Renata Duarte", "pagamentos", "junior", "analista-de-produto")
            assert p["situacao"] == "concluido"
            verificar("renata.duarte@nimbus.dev", "pagamentos", "analista-de-produto", "junior")
            assert not any(r["efeito"] == "duplicado" for r in admin.get("/admin/registro").json())
            admin.post(
                "/admin/falhas", json={"chat": {"modo": "nenhum"}, "nuvem": {"modo": "nenhum"}}
            ).raise_for_status()
            p = abrir(client, "Marcos Vieira", tipo="desligamento")
            assert p["situacao"] == "concluido"
            verificar("marcos.vieira@nimbus.dev")
            assert estado("priscila.alencar@nimbus.dev") == priscila
            admin.post(
                "/admin/falhas", json={"email": {"modo": "indisponivel", "vezes": 2}}
            ).raise_for_status()
            p = abrir(client, "Priscila Alencar", tipo="desligamento")
            assert p["situacao"] == "concluido"
            verificar("priscila.alencar@nimbus.dev")
            trilha = client.get(f"/pedidos/{tiago['pedido_id']}/trilha").json()
            etapas = {evento["etapa"] for evento in trilha}
            assert {"pedido_extraido", "decisao_gestor", "sistema_http"} <= etapas
            assert all({"horario", "etapa", "detalhe"} <= set(evento) for evento in trilha)
            assert [e["horario"] for e in trilha] == sorted(e["horario"] for e in trilha)
            chamadas = [e["detalhe"] for e in trilha if e["etapa"] == "sistema_http"]
            assert chamadas and all(
                {"metodo", "url", "status", "resultado"} <= set(c) for c in chamadas
            )
            assert log.stat().st_size > log_inicio
            evidencia["trilha_tiago"] = trilha
            evidencia["mcp_consultas_acrescentadas_bytes"] = log.stat().st_size - log_inicio
            for rota in ("/pedidos/inexistente", "/pedidos/inexistente/trilha"):
                assert client.get(rota).status_code == 404
            assert (
                client.post(
                    "/pedidos/inexistente/respostas", json={"pendencia_id": "x", "resposta": {}}
                ).status_code
                == 404
            )
        evidencia["status"] = "aprovado"
    except Exception as erro:
        evidencia["status"] = "falhou"
        evidencia["falha"] = {"classe": type(erro).__name__, "detalhe": str(erro)}
        raise
    finally:
        try:
            evidencia["registro_sistemas"] = admin.get("/admin/registro").json()
        finally:
            admin.close()
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(
                json.dumps(evidencia, ensure_ascii=False, indent=2), encoding="utf-8"
            )

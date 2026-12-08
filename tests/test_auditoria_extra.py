"""Casos além do roteiro nominal; ADK real, fronteiras externas controladas."""

import json

import pytest
from fastapi.testclient import TestClient

from esteira.api import criar_app
from esteira.interpretacao import Interpretador
from tests.test_integracao import ModeloControlado
from tests.test_interpretacao import PEDIDO, DiretorioFake
from tests.test_workflow import app_teste


def criar_app_auditoria(tmp_path):
    return criar_app(
        dados_dir=tmp_path,
        diretorio_factory=lambda audit: DiretorioFake(),
        interpretador_factory=lambda d, a: Interpretador(d, a, ModeloControlado()),
    )


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("tipo", None),
        ("pessoa", None),
        ("pessoa", "Carla"),
        ("cargo", None),
        ("cargo", "inexistente"),
        ("nivel", None),
        ("nivel", "inexistente"),
    ],
)
def test_dados_invalidos_perguntam_sem_efeitos(tmp_path, monkeypatch, campo, valor):
    chamadas = []

    async def registrar(self, *args):
        chamadas.append(args)
        return []

    monkeypatch.setattr("esteira.workflow.ClienteSistemas.provisionar", registrar)
    monkeypatch.setattr("esteira.workflow.ClienteSistemas.revogar", registrar)
    with TestClient(criar_app_auditoria(tmp_path)) as cliente:
        r = cliente.post("/pedidos", json={"texto": json.dumps({**PEDIDO, campo: valor})})
        assert r.status_code == 201
        p = r.json()
        assert p["situacao"] == "aguardando_resposta"
        assert p["pendencia"]["tipo"] == "dado_faltante"
        assert campo in p["pendencia"]["mensagem"]
        assert chamadas == []


def test_espera_rh_reconstruida_preserva_contexto_trilha_e_replay(tmp_path, monkeypatch):
    chamadas = []

    async def registrar(self, sistema, email, acessos):
        recursos = [f"{sistema}:{a['recurso']}" for a in acessos if a["sistema"] == sistema]
        chamadas.extend(recursos)
        return recursos

    monkeypatch.setattr("esteira.workflow.ClienteSistemas.provisionar", registrar)
    with TestClient(criar_app_auditoria(tmp_path)) as cliente:
        p = cliente.post("/pedidos", json={"texto": json.dumps({**PEDIDO, "nivel": None})}).json()
        caminho = f"/pedidos/{p['pedido_id']}"
        trilha = cliente.get(caminho + "/trilha").json()
        assert chamadas == []
    with TestClient(criar_app_auditoria(tmp_path)) as cliente:
        assert cliente.get(caminho).json() == p
        assert cliente.get(caminho + "/trilha").json() == trilha
        corpo = {
            "pendencia_id": p["pendencia"]["id"],
            "resposta": {"texto": json.dumps({"nivel": "pleno"})},
        }
        r = cliente.post(caminho + "/respostas", json=corpo)
        assert r.status_code == 200 and r.json()["situacao"] == "concluido"
        assert r.json()["pedido"]["pessoa"] == PEDIDO["pessoa"]
        quantidade = len(chamadas)
        assert cliente.post(caminho + "/respostas", json=corpo).status_code == 409
        assert len(chamadas) == quantidade > 0
        etapas = {e["etapa"] for e in cliente.get(caminho + "/trilha").json()}
        assert {"pedido_extraido", "pergunta_rh", "resposta_rh", "workflow", "conclusao"} <= etapas


def test_aprovacao_invalida_nao_consume_pendencia(tmp_path, monkeypatch):
    async def registrar(self, *args):
        return []

    monkeypatch.setattr("esteira.workflow.ClienteSistemas.provisionar", registrar)
    with TestClient(app_teste(tmp_path)) as cliente:
        p = cliente.post("/pedidos", json={"texto": "plataforma"}).json()
        caminho = f"/pedidos/{p['pedido_id']}"
        for valor in ("true", 1, None):
            r = cliente.post(
                caminho + "/respostas",
                json={"pendencia_id": p["pendencia"]["id"], "resposta": {"aprovado": valor}},
            )
            assert r.status_code == 422
            assert cliente.get(caminho).json() == p
        r = cliente.post(
            caminho + "/respostas",
            json={"pendencia_id": p["pendencia"]["id"], "resposta": {"aprovado": False}},
        )
        assert r.status_code == 200 and r.json()["situacao"] == "concluido"

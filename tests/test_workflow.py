"""Integração do ADK real com extrator controlado; não é validação Gemini."""

from fastapi.testclient import TestClient

from esteira.api import criar_app


class DiretorioTeste:
    async def validar(self, pedido):
        erros = (
            []
            if pedido.get("time") in ("risco", "plataforma", "dados")
            else ["time: inválido ou ausente"]
        )
        return pedido, erros, {"nome": "Sofia Arantes"}


class ExtratorTeste:
    async def extrair(self, texto, anterior=None):
        if anterior:
            return {**anterior, "time": texto}
        return {
            "tipo": "admissao",
            "pessoa": "Pessoa Teste",
            "time": texto,
            "cargo": "engenheiro-de-software",
            "nivel": "senior" if texto == "plataforma" else "pleno",
        }


def app_teste(tmp_path):
    return criar_app(
        dados_dir=tmp_path,
        diretorio_factory=lambda audit: DiretorioTeste(),
        interpretador_factory=lambda d, a: ExtratorTeste(),
    )


def test_grafo_pausa_rh_retomada_e_conclusao(tmp_path, monkeypatch):
    async def criar(self, sistema, email, acessos):
        return [f"{sistema}:{a['recurso']}" for a in acessos if a["sistema"] == sistema]

    monkeypatch.setattr("esteira.workflow.ClienteSistemas.provisionar", criar)
    app = app_teste(tmp_path)
    with TestClient(app) as client:
        r = client.post("/pedidos", json={"texto": "ausente"})
        assert r.status_code == 201
        p = r.json()
        assert p["situacao"] == "aguardando_resposta", app.state.repo.trilha(p["pedido_id"])
        assert len(p) == 5
        for time in ("juridico", "dados"):
            r = client.post(
                f"/pedidos/{p['pedido_id']}/respostas",
                json={"pendencia_id": p["pendencia"]["id"], "resposta": {"texto": time}},
            )
            assert r.status_code == 200
            p = r.json()
        assert p["situacao"] == "concluido", app.state.repo.trilha(p["pedido_id"])
        assert p["pedido"]["time"] == "dados"


def test_aprovacao_duravel_sem_reexecutar_comuns(tmp_path, monkeypatch):
    chamadas = []

    async def criar(self, sistema, email, acessos):
        recursos = [f"{sistema}:{a['recurso']}" for a in acessos if a["sistema"] == sistema]
        chamadas.extend(recursos)
        return recursos

    monkeypatch.setattr("esteira.workflow.ClienteSistemas.provisionar", criar)
    app = app_teste(tmp_path)
    with TestClient(app) as client:
        p = client.post("/pedidos", json={"texto": "plataforma"}).json()
        assert p["situacao"] == "aguardando_resposta", app.state.repo.trilha(p["pedido_id"])
        assert p["pendencia"]["tipo"] == "aprovacao"
        assert p["acessos"]["criados"]
        assert "github:infraestrutura" not in chamadas
        resposta = {"pendencia_id": p["pendencia"]["id"], "resposta": {"aprovado": True}}
    # Nova aplicação e serviço de sessões: tudo precisa vir do SQLite.
    app = app_teste(tmp_path)
    with TestClient(app) as client:
        r = client.post(f"/pedidos/{p['pedido_id']}/respostas", json=resposta)
        assert r.status_code == 200
        assert r.json()["situacao"] == "concluido", app.state.repo.trilha(p["pedido_id"])
        assert "github:infraestrutura" in chamadas
        assert len(chamadas) == len(set(chamadas))
        assert client.post(f"/pedidos/{p['pedido_id']}/respostas", json=resposta).status_code == 409


def test_contrato_erros(tmp_path):
    with TestClient(app_teste(tmp_path)) as client:
        assert client.get("/pedidos/inexistente").status_code == 404
        assert client.get("/pedidos/inexistente/trilha").status_code == 404
        assert (
            client.post(
                "/pedidos/inexistente/respostas", json={"pendencia_id": "x", "resposta": {}}
            ).status_code
            == 404
        )
        assert client.post("/pedidos", json={"texto": ""}).status_code == 422

"""Testes offline: modelo injetado, sem chave ou chamadas ao Gemini."""

import json

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from esteira.interpretacao import Diretorio, Interpretador

CATALOGO = {
    "times": [{"id": "risco", "nome": "Risco", "gestor": {"nome": "Ana"}}],
    "cargos": [{"id": "engenheiro-de-software", "nome": "Engenheiro de Software"}],
    "niveis": ["junior", "pleno", "senior"],
}
PEDIDO = {
    "tipo": "admissao",
    "pessoa": "Carla Mendes",
    "time": "risco",
    "cargo": "engenheiro-de-software",
    "nivel": "pleno",
}


class DiretorioFake(Diretorio):
    def __init__(self):
        super().__init__("http://nao-usar.invalid/mcp")
        self.consultas = []

    async def _consultar(self, ferramenta, argumentos=None):
        self.consultas.append((ferramenta, argumentos))
        if ferramenta == "listar_times":
            return {"times": CATALOGO["times"]}
        if ferramenta == "listar_cargos":
            return {"cargos": CATALOGO["cargos"], "niveis": CATALOGO["niveis"]}
        if ferramenta == "consultar_time":
            return {"encontrado": True, **CATALOGO["times"][0]}
        if ferramenta == "consultar_colaborador":
            return {
                "encontrado": True,
                "nome": "Marcos Vieira",
                "email": "marcos.vieira@nimbus.dev",
                "time": "risco",
            }
        raise AssertionError(ferramenta)


class ModeloOffline(BaseLlm):
    model: str = "offline-test"
    resposta: str

    async def generate_content_async(self, llm_request, stream=False):
        # O Runner envia o contexto real ao modelo sem depender de rede.
        conteudo = llm_request.contents[-1].parts[0].text
        assert "catalogo" in conteudo
        assert "pedido_anterior" in conteudo
        yield LlmResponse(
            content=types.Content(role="model", parts=[types.Part(text=self.resposta)])
        )


@pytest.mark.asyncio
async def test_runner_captura_schema_e_audita_saida():
    trilha = []

    async def auditar(etapa, detalhe):
        trilha.append((etapa, detalhe))

    interpretador = Interpretador(
        DiretorioFake(),
        auditar=auditar,
        base_model=ModeloOffline(resposta=json.dumps(PEDIDO)),
    )
    assert await interpretador.extrair("Admissão da Carla", anterior=None) == PEDIDO
    assert ("pedido_extraido", PEDIDO) in trilha


@pytest.mark.asyncio
async def test_saida_invalida_nao_usa_fallback():
    interpretador = Interpretador(
        DiretorioFake(), base_model=ModeloOffline(resposta='{"tipo":"transferencia"}')
    )
    with pytest.raises(ValueError):
        await interpretador.extrair("Admissão da Carla")


@pytest.mark.asyncio
async def test_validacao_canonicaliza_e_consulta_gestor():
    diretorio = DiretorioFake()
    pedido, erros, gestor = await diretorio.validar(
        {
            **PEDIDO,
            "time": "RISCO",
            "cargo": "Engenheiro de Software",
            "nivel": "Pleno",
        }
    )
    assert pedido == PEDIDO
    assert erros == []
    assert gestor == {"nome": "Ana"}
    assert ("consultar_time", {"nome_ou_id": "risco"}) in diretorio.consultas


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "campo,valor",
    [("time", None), ("time", "Jurídico"), ("cargo", "diretor"), ("nivel", "especialista")],
)
async def test_valor_ausente_ou_desconhecido_exige_correcao(campo, valor):
    pedido, erros, _ = await DiretorioFake().validar({**PEDIDO, campo: valor})
    assert any(erro.startswith(campo + ":") for erro in erros)
    assert pedido[campo] == valor


@pytest.mark.asyncio
async def test_desligamento_resolve_identidade_no_diretorio():
    diretorio = DiretorioFake()
    pedido, erros, gestor = await diretorio.validar(
        {
            "tipo": "desligamento",
            "pessoa": "MARCOS VIEIRA",
        }
    )
    assert pedido["pessoa"] == "Marcos Vieira"
    assert pedido["email"] == "marcos.vieira@nimbus.dev"
    assert erros == [] and gestor is None
    assert diretorio.consultas == [("consultar_colaborador", {"nome_ou_email": "MARCOS VIEIRA"})]

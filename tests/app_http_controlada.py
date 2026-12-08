"""Factory somente de teste: nenhum modelo externo ou credencial é usado."""

from esteira.api import criar_app
from esteira.interpretacao import Interpretador
from tests.test_integracao import ModeloControlado


def criar_app_controlada():
    return criar_app(
        interpretador_factory=lambda diretorio, auditar: Interpretador(
            diretorio, auditar, ModeloControlado()
        )
    )

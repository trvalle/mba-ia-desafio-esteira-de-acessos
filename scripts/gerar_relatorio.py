"""Gera relatório autocontido usando evidências locais, sem rede ou credenciais."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def gerar():
    origem = RAIZ / "docs/evidencias/resumo.json"
    dados = json.loads(origem.read_text(encoding="utf-8-sig")) if origem.exists() else {}
    matriz = []
    for linha in (RAIZ / "docs/requisitos.md").read_text(encoding="utf-8").splitlines():
        campos = [c.strip() for c in linha.split("|")]
        if len(campos) > 4 and re.fullmatch(r"C\d{2}", campos[2]):
            matriz.append(
                {"id": campos[2], "descricao": campos[3], "status": "NOT RUN", "evidencia": ""}
            )
    recebidos = {c["id"]: c for c in dados.get("criterios", [])}
    dados["criterios"] = [dict(c, **recebidos.get(c["id"], {})) for c in matriz]
    dados.setdefault("commit", "Não informado nas evidências")
    dados.setdefault("data", "Não consolidada; validação em andamento")
    dados.setdefault("veredito", "NOT RUN — consolidação não disponível")
    dados.setdefault("testes", {})
    dados.setdefault("gates", [])
    projeto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8-sig"))
    dados["adk_version"] = next(
        (d for d in projeto["project"]["dependencies"] if d.startswith("google-adk")),
        "Consultar pyproject.toml",
    )
    dados.setdefault(
        "limitacoes",
        [
            "Validação Gemini não executada: chave e cota gratuita aguardam preparação pelo usuário.",
            "Integração completa e publicação precisam de evidência própria; execução offline não substitui Gemini.",
        ],
    )
    mcp = RAIZ / "docs/evidencias/mcp.json"
    dados["mcp"] = json.loads(mcp.read_text(encoding="utf-8-sig")) if mcp.exists() else None
    html = (RAIZ / "docs/relatorio-template.html").read_text(encoding="utf-8")
    payload = (
        json.dumps(dados, ensure_ascii=False)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )
    destino = RAIZ / "docs/relatorio-final.html"
    destino.write_text(html.replace("__EVIDENCIAS_JSON__", payload), encoding="utf-8")
    print(f"Relatório gerado: {destino}; {len(matriz)} critérios; resumo: {origem.exists()}")


if __name__ == "__main__":
    gerar()

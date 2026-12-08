"""Smoke da porta padrão em ambiente Linux isolado; não chama Gemini.

Execute com ``uv run python scripts/validar_porta_padrao.py`` em um clone
descartável, com as portas 8000/8100/8765 livres dentro do ambiente.
Docker é infraestrutura opcional de validação, não dependência do produto.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from esteira.interpretacao import Diretorio

RAIZ = Path(__file__).resolve().parents[1]


def comando(args: list[str]) -> dict:
    resultado = subprocess.run(args, cwd=RAIZ, capture_output=True, text=True, timeout=180)
    return {
        "comando": args,
        "codigo": resultado.returncode,
        "stdout": resultado.stdout,
        "stderr": resultado.stderr,
    }


def esperar(url: str, status: int = 200) -> dict:
    limite = time.monotonic() + 60
    while time.monotonic() < limite:
        try:
            resposta = httpx.get(url, timeout=2)
            if resposta.status_code == status:
                return {"url": url, "status": resposta.status_code, "resposta": resposta.json()}
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(0.25)
    raise RuntimeError(f"Serviço não respondeu conforme esperado: {url}")


async def mcp_real():
    diretorio = Diretorio("http://localhost:8765/mcp")
    limite = time.monotonic() + 60
    while True:
        try:
            return await diretorio.catalogo()
        except Exception:
            if time.monotonic() >= limite:
                raise
            await asyncio.sleep(0.5)


def main():
    if os.name != "posix":
        raise RuntimeError(
            "Este roteiro usa grupos de processos POSIX; execute no ambiente isolado."
        )
    os.chdir(RAIZ)
    # Clone de teste sem credenciais. Não reutilizar .env privado.
    if (RAIZ / ".env").exists():
        raise RuntimeError("Use um clone descartável sem .env preexistente")
    shutil.copyfile(RAIZ / ".env.example", RAIZ / ".env")
    ambiente = os.environ.copy()
    for chave in (
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "ESTEIRA_PORT",
        "ESTEIRA_DATA_DIR",
        "DIRETORIO_URL",
        "SISTEMAS_URL",
    ):
        ambiente.pop(chave, None)
    assert "GOOGLE_API_KEY=\n" in (RAIZ / ".env").read_text()
    saida = {
        "data_utc": datetime.now(UTC).isoformat(),
        "escopo": "Clone público em ambiente isolado; porta padrão 8000; sem Gemini",
        "commit": comando(["git", "rev-parse", "HEAD"])["stdout"].strip(),
        "origem": comando(["git", "remote", "get-url", "origin"])["stdout"].strip(),
        "gemini": "NOT RUN — nenhuma chamada de interpretação ou modelo",
        "docker": "Somente infraestrutura de teste; sem publicar portas no host",
        "comandos": [],
        "checks": {},
        "status": "RUNNING",
    }
    pasta = RAIZ / "docs/evidencias"
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / "revisita-porta8000.json"
    processos = []
    logs = []
    try:
        saida["comandos"].append(comando(["uv", "run", "pytest", "-q"]))
        assert saida["comandos"][-1]["codigo"] == 0
        for entrada in ("nimbus-sistemas", "nimbus-diretorio", "esteira-api"):
            logpath = pasta / f"porta8000-{entrada}.log"
            log = logpath.open("w")
            logs.append((log, logpath))
            proc = subprocess.Popen(
                ["uv", "run", entrada],
                cwd=RAIZ,
                env=ambiente,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            processos.append(proc)
            saida["comandos"].append({"comando": ["uv", "run", entrada], "pid": proc.pid})
        api = esperar("http://localhost:8000/openapi.json")
        saida["checks"]["api_openapi"] = {
            "url": api["url"],
            "status": api["status"],
            "info": api["resposta"]["info"],
            "rotas": list(api["resposta"]["paths"]),
        }
        saida["checks"]["api_404"] = esperar("http://localhost:8000/pedidos/inexistente", 404)
        saida["checks"]["sistemas"] = esperar(
            "http://localhost:8100/admin/estado?email=marcos.vieira@nimbus.dev"
        )
        saida["checks"]["mcp"] = asyncio.run(mcp_real())
        saida["status"] = "PASS"
        saida["conclusao"] = (
            "Os três entrypoints documentados iniciam com a API na porta padrão 8000."
        )
    except Exception as erro:
        saida["status"] = "FAIL"
        saida["erro"] = type(erro).__name__ + ": " + str(erro)
        raise
    finally:
        for proc in processos:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
        for proc in processos:
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=5)
        for log, logpath in logs:
            log.close()
            saida.setdefault("logs_servicos", {})[logpath.name] = logpath.read_text()
        arquivo.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
        print(
            json.dumps(
                {"status": saida["status"], "arquivo": str(arquivo), "commit": saida["commit"]},
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()

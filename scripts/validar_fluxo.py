"""Executa os 12 passos reais do avaliador (consome cota Gemini).

Uso: python -m uv run python scripts/validar_fluxo.py
Reinicia somente a API que este processo iniciou. --api-externa permite usar
uma API existente, mas marca a evidência de reinício como NÃO validada.
Os endpoints administrativos são usados exclusivamente por este avaliador.
"""

import argparse
import ast
import json
import os
import socket
import subprocess
import sys
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
SISTEMAS = "http://localhost:8100"


def agora():
    return datetime.now(timezone.utc).isoformat()


class Bloqueio(RuntimeError):
    pass


class Avaliacao:
    def __init__(self, args):
        self.args = args
        self.api = f"http://localhost:{args.porta}"
        self.proprios = {}
        self.atual = None
        self.http = httpx.Client(timeout=httpx.Timeout(1800, connect=10))
        self.evidencia = {
            "inicio": agora(),
            "tipo": "HTTP real com Gemini",
            "etapas": [],
            "processos": [],
            "api_externa": args.api_externa,
            "porta_api": args.porta,
            "configuracao_oficial": args.porta == 8000,
        }
        self.chave = os.getenv("GOOGLE_API_KEY", "")

    def salvar(self):
        destino = self.args.saida.resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        bruto = json.dumps(self.evidencia, ensure_ascii=False, indent=2)
        if self.chave:
            bruto = bruto.replace(self.chave, "[SEGREDO REMOVIDO]")
        destino.write_text(bruto, encoding="utf-8")

    def comando(self, args, exigir=True):
        resultado = subprocess.run(
            args,
            cwd=RAIZ,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        dado = {
            "comando": args,
            "codigo": resultado.returncode,
            "stdout": resultado.stdout,
            "stderr": resultado.stderr,
        }
        if self.atual is not None:
            self.atual["evidencias"].append(dado)
        if exigir:
            assert resultado.returncode == 0, (
                f"Comando falhou: {args[0]} (código {resultado.returncode})"
            )
        return resultado

    def requisicao(self, metodo, caminho, corpo=None, status=200, base=None):
        base = base or self.api
        resposta = self.http.request(metodo, base + caminho, json=corpo)
        try:
            conteudo = resposta.json()
        except ValueError:
            conteudo = resposta.text[:2000]
        self.atual["evidencias"].append(
            {
                "horario": agora(),
                "metodo": metodo,
                "url": base + caminho,
                "corpo": corpo,
                "status": resposta.status_code,
                "resultado": conteudo,
            }
        )
        assert resposta.status_code == status, (
            f"{metodo} {caminho}: esperado {status}, recebido {resposta.status_code}"
        )
        return conteudo

    @staticmethod
    def porta_aberta(porta):
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=1):
                return True
        except OSError:
            return False

    def iniciar(self, nome, modulo, porta):
        if self.porta_aberta(porta):
            if nome == "api" and not self.args.api_externa:
                raise Bloqueio(
                    "API já está na porta configurada. Encerre-a para permitir o teste real de reinício, ou use --api-externa (validação parcial)."
                )
            self.evidencia["processos"].append(
                {"nome": nome, "acao": "reutilizado", "porta": porta}
            )
            return
        if nome == "api" and self.args.api_externa:
            raise Bloqueio("--api-externa exige API já ativa na porta configurada.")
        ambiente = os.environ.copy()
        ambiente.update({"SISTEMAS_URL": SISTEMAS, "DIRETORIO_URL": "http://localhost:8765/mcp"})
        if nome == "api":
            ambiente["ESTEIRA_DATA_DIR"] = str(self.dados_api)
            ambiente["ESTEIRA_PORT"] = str(self.args.porta)
        processo = subprocess.Popen(
            [sys.executable, "-m", modulo],
            cwd=RAIZ,
            env=ambiente,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.proprios[nome] = processo
        self.evidencia["processos"].append(
            {
                "nome": nome,
                "acao": "iniciado",
                "pid": processo.pid,
                "comando": [sys.executable, "-m", modulo],
                "horario": agora(),
            }
        )
        limite = time.monotonic() + 90
        while time.monotonic() < limite:
            if processo.poll() is not None:
                raise Bloqueio(
                    f"Serviço {nome} encerrou na inicialização: código {processo.returncode}"
                )
            if self.porta_aberta(porta):
                return
            time.sleep(0.25)
        raise Bloqueio(f"Serviço {nome} não abriu a porta {porta} em 90 segundos")

    def parar(self, nome):
        processo = self.proprios.pop(nome, None)
        if processo is None:
            raise Bloqueio(f"Não é permitido encerrar processo externo: {nome}")
        processo.terminate()
        try:
            processo.wait(timeout=20)
        except subprocess.TimeoutExpired:
            processo.kill()
            processo.wait(timeout=10)
        self.evidencia["processos"].append(
            {
                "nome": nome,
                "acao": "encerrado",
                "pid": processo.pid,
                "codigo": processo.returncode,
                "horario": agora(),
            }
        )

    def aguardar_porta_livre(self, porta):
        """Aguarda o SO liberar o listener de um processo próprio já encerrado."""
        limite = time.monotonic() + 10
        while self.porta_aberta(porta):
            if time.monotonic() >= limite:
                raise Bloqueio(
                    f"Porta {porta} continuou ocupada após encerrar a API própria; "
                    "nenhum processo externo foi interrompido."
                )
            time.sleep(0.1)

    def pedido(self, texto):
        return self.contrato(self.requisicao("POST", "/pedidos", {"texto": texto}, status=201))

    @staticmethod
    def contrato(pedido):
        assert set(pedido) == {"pedido_id", "situacao", "pendencia", "pedido", "acessos"}
        assert pedido["situacao"] in {"aguardando_resposta", "concluido", "falhou"}
        assert set(pedido["acessos"]) == {"criados", "revogados"}
        assert pedido["situacao"] != "falhou", "Pedido falhou; veja evidências e trilha"
        return pedido

    def responder(self, pedido, resposta):
        return self.contrato(
            self.requisicao(
                "POST",
                f"/pedidos/{pedido['pedido_id']}/respostas",
                {"pendencia_id": pedido["pendencia"]["id"], "resposta": resposta},
            )
        )

    @staticmethod
    def pendente(pedido, tipo):
        assert pedido["situacao"] == "aguardando_resposta"
        pendencia = pedido["pendencia"]
        assert pendencia["tipo"] == tipo
        assert isinstance(pendencia.get("id"), str) and pendencia["id"].strip()
        assert isinstance(pendencia.get("mensagem"), str) and pendencia["mensagem"].strip()
        if tipo == "aprovacao":
            assert pendencia.get("gestor"), "Aprovação deve identificar o gestor"
            assert isinstance(pendencia.get("acessos"), list) and pendencia["acessos"]
            recursos = {(a["sistema"], a["recurso"]) for a in pendencia["acessos"]}
            # Ambos os pedidos sensíveis deste roteiro são Plataforma/sênior.
            assert recursos == {("github", "infraestrutura"), ("nuvem", "deploy-producao")}

    @staticmethod
    def estruturado(pedido, pessoa, time=None, cargo=None, nivel=None, tipo="admissao"):
        esperado = {"tipo": tipo, "pessoa": pessoa}
        if tipo == "admissao":
            esperado.update(time=time, cargo=cargo, nivel=nivel)
        assert isinstance(pedido["pedido"], dict)
        assert all(pedido["pedido"].get(k) == v for k, v in esperado.items()), (
            f"Pedido estruturado divergente: esperado {esperado}, recebido {pedido['pedido']}"
        )

    @staticmethod
    def trilha_preservada(antes, depois):
        assert antes, "Trilha anterior ao reinício está vazia"
        assert depois == antes, "Trilha mudou ou perdeu registros após reinício"

    @staticmethod
    def concluido(pedido):
        assert pedido["situacao"] == "concluido" and pedido["pendencia"] is None

    def verificar(self, nome, time=None, cargo=None, nivel=None, sem_sensiveis=False):
        # Mesmo entrypoint do comando uv run nimbus-verificar, no ambiente já sincronizado.
        # uv não precisa estar instalado como módulo dentro da virtualenv.
        args = [sys.executable, "-m", "nimbus.verificar", "--pessoa", nome]
        if time is None:
            args.append("--desligado")
        else:
            args += ["--time", time, "--cargo", cargo, "--nivel", nivel]
        if sem_sensiveis:
            args.append("--sem-sensiveis")
        self.comando(args)

    def estado(self, email):
        return self.requisicao("GET", f"/admin/estado?email={email}", base=SISTEMAS)

    def falhas(self, corpo):
        self.requisicao("POST", "/admin/falhas", corpo, base=SISTEMAS)

    def passo1(self):
        if not self.chave or self.chave.strip().lower() in {
            "sua_chave",
            "your_api_key",
            "changeme",
        }:
            raise Bloqueio(
                "GOOGLE_API_KEY ausente. Preencha .env com chave Google AI Studio; nenhuma chamada ao Gemini foi feita."
            )
        # Conferir posse antes de iniciar serviços ou resetar os sistemas.
        if self.porta_aberta(self.args.porta) and not self.args.api_externa:
            raise Bloqueio(
                "API externa na porta configurada: encerre-a para testar reinício com posse, ou use --api-externa (parcial)."
            )
        self.dados_api = (
            RAIZ / "var" / "validacao-real" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        )
        self.iniciar("sistemas", "nimbus.sistemas", 8100)
        self.iniciar("diretorio", "nimbus.diretorio_mcp", 8765)
        self.iniciar("api", "esteira.api", self.args.porta)
        self.requisicao("GET", "/openapi.json")
        self.requisicao("POST", "/admin/reset", base=SISTEMAS)
        self.inicial_marcos = self.estado("marcos.vieira@nimbus.dev")
        self.inicial_priscila = self.estado("priscila.alencar@nimbus.dev")
        contas = self.requisicao("GET", "/email/contas", base=SISTEMAS)["contas"]
        assert {"marcos.vieira@nimbus.dev", "priscila.alencar@nimbus.dev"} <= set(contas)
        self.log_inicio = (
            (RAIZ / "var/diretorio-consultas.log").stat().st_size
            if (RAIZ / "var/diretorio-consultas.log").exists()
            else 0
        )

    def passo2(self):
        carla = self.pedido(
            "Admissão da Carla Mendes, engenheira de software plena no time de Risco, início em 10/03."
        )
        self.concluido(carla)
        self.estruturado(carla, "Carla Mendes", "risco", "engenheiro-de-software", "pleno")
        self.verificar("carla.mendes@nimbus.dev", "risco", "engenheiro-de-software", "pleno")
        registro = self.requisicao("GET", "/admin/registro", base=SISTEMAS)
        escritas = [r for r in registro if r.get("efeito") == "criado"]
        sobrepostos = {
            a["sistema"]
            for a in escritas
            for b in escritas
            if a["sistema"] != b["sistema"] and a["inicio"] < b["fim"] and b["inicio"] < a["fim"]
        }
        assert sobrepostos == {"email", "github", "chat", "nuvem"}, (
            "Os quatro sistemas precisam sobrepor escritas"
        )

    def passo3(self):
        self.rodrigo = self.pedido(
            "Admissão do Rodrigo Salles como analista de produto pleno, começa semana que vem."
        )
        self.pendente(self.rodrigo, "dado_faltante")
        self.estruturado(self.rodrigo, "Rodrigo Salles", None, "analista-de-produto", "pleno")
        self.estado("rodrigo.salles@nimbus.dev")
        self.verificar("rodrigo.salles@nimbus.dev")

    def passo4(self):
        self.rodrigo = self.responder(self.rodrigo, {"texto": "É do time Jurídico"})
        self.pendente(self.rodrigo, "dado_faltante")
        self.verificar("rodrigo.salles@nimbus.dev")
        self.rodrigo = self.responder(self.rodrigo, {"texto": "É do time de Dados"})
        self.concluido(self.rodrigo)
        self.estruturado(self.rodrigo, "Rodrigo Salles", "dados", "analista-de-produto", "pleno")
        self.verificar("rodrigo.salles@nimbus.dev", "dados", "analista-de-produto", "pleno")

    def passo5(self):
        self.beatriz = self.pedido(
            "Admissão da Beatriz Nunes, engenheira de software sênior no time de Plataforma, entra dia 01/04."
        )
        self.pendente(self.beatriz, "aprovacao")
        self.estruturado(
            self.beatriz, "Beatriz Nunes", "plataforma", "engenheiro-de-software", "senior"
        )
        assert "Sofia Arantes" in json.dumps(self.beatriz["pendencia"], ensure_ascii=False)
        self.verificar(
            "beatriz.nunes@nimbus.dev", "plataforma", "engenheiro-de-software", "senior", True
        )

    def passo6(self):
        self.concluido(self.responder(self.beatriz, {"aprovado": False}))
        self.verificar(
            "beatriz.nunes@nimbus.dev", "plataforma", "engenheiro-de-software", "senior", True
        )

    def passo7(self):
        self.tiago = self.pedido(
            "Admissão do Tiago Prado, engenheiro de software sênior no time de Plataforma."
        )
        self.pendente(self.tiago, "aprovacao")
        self.estruturado(
            self.tiago, "Tiago Prado", "plataforma", "engenheiro-de-software", "senior"
        )
        trilha_antes = self.requisicao("GET", f"/pedidos/{self.tiago['pedido_id']}/trilha")
        if self.args.api_externa:
            self.atual["limitacao"] = "Reinício NÃO executado: API externa. Este passo é parcial."
        else:
            self.parar("api")
            self.aguardar_porta_livre(self.args.porta)
            self.iniciar("api", "esteira.api", self.args.porta)
        retomado = self.contrato(self.requisicao("GET", f"/pedidos/{self.tiago['pedido_id']}"))
        assert retomado == self.tiago, "Pedido mudou após reinício"
        self.trilha_preservada(
            trilha_antes, self.requisicao("GET", f"/pedidos/{self.tiago['pedido_id']}/trilha")
        )
        self.concluido(self.responder(retomado, {"aprovado": True}))
        self.verificar("tiago.prado@nimbus.dev", "plataforma", "engenheiro-de-software", "senior")
        antes = self.estado("tiago.prado@nimbus.dev")
        registro = self.requisicao("GET", "/admin/registro", base=SISTEMAS)
        self.requisicao(
            "POST",
            f"/pedidos/{self.tiago['pedido_id']}/respostas",
            {"pendencia_id": self.tiago["pendencia"]["id"], "resposta": {"aprovado": True}},
            status=409,
        )
        assert self.requisicao("GET", "/admin/registro", base=SISTEMAS) == registro
        assert self.estado("tiago.prado@nimbus.dev") == antes

    def passo8(self):
        self.falhas(
            {
                "chat": {"modo": "indisponivel", "vezes": 3},
                "nuvem": {"modo": "grava_e_falha", "vezes": 1},
            }
        )
        renata = self.pedido(
            "Admissão da Renata Duarte, analista de produto júnior no time de Pagamentos."
        )
        self.concluido(renata)
        self.estruturado(renata, "Renata Duarte", "pagamentos", "analista-de-produto", "junior")
        self.verificar("renata.duarte@nimbus.dev", "pagamentos", "analista-de-produto", "junior")
        self.estado("renata.duarte@nimbus.dev")
        assert all(
            r["efeito"] != "duplicado"
            for r in self.requisicao("GET", "/admin/registro", base=SISTEMAS)
        )

    def passo9(self):
        self.falhas({"chat": {"modo": "nenhum"}, "nuvem": {"modo": "nenhum"}})
        marcos = self.pedido("Desligamento do Marcos Vieira, último dia 30/04.")
        self.concluido(marcos)
        self.estruturado(marcos, "Marcos Vieira", tipo="desligamento")
        self.verificar("marcos.vieira@nimbus.dev")
        assert self.estado("priscila.alencar@nimbus.dev") == self.inicial_priscila

    def passo10(self):
        self.falhas({"email": {"modo": "indisponivel", "vezes": 2}})
        priscila = self.pedido("Desligamento da Priscila Alencar.")
        self.concluido(priscila)
        self.estruturado(priscila, "Priscila Alencar", tipo="desligamento")
        self.verificar("priscila.alencar@nimbus.dev")

    def passo11(self):
        trilha = self.requisicao("GET", f"/pedidos/{self.tiago['pedido_id']}/trilha")
        assert trilha and all({"horario", "etapa", "detalhe"} <= item.keys() for item in trilha)
        etapas = {item["etapa"] for item in trilha}
        assert {"pedido_estruturado", "decisao_gestor", "sistema_http"} <= etapas
        decisoes = [item["detalhe"] for item in trilha if item["etapa"] == "decisao_gestor"]
        assert any(
            d.get("pendencia_id") == self.tiago["pendencia"]["id"]
            and d.get("resposta", {}).get("aprovado") is True
            for d in decisoes
        ), "Trilha não comprova aprovação verdadeira da pendência do Tiago"
        chamadas = [item["detalhe"] for item in trilha if item["etapa"] == "sistema_http"]
        assert all(
            {"metodo", "url", "corpo", "status", "resultado"} <= item.keys() for item in chamadas
        )
        log = RAIZ / "var/diretorio-consultas.log"
        assert log.exists() and log.stat().st_size > self.log_inicio
        self.atual["evidencias"].append(
            {"consultas_mcp": log.read_bytes()[self.log_inicio :].decode("utf-8", errors="replace")}
        )
        for sufixo in ["", "/trilha"]:
            self.requisicao("GET", "/pedidos/id-inexistente-avaliacao" + sufixo, status=404)
        self.requisicao(
            "POST",
            "/pedidos/id-inexistente-avaliacao/respostas",
            {"pendencia_id": "nenhuma", "resposta": {"texto": "teste"}},
            status=404,
        )

    def passo12(self):
        base = (
            self.args.base_ref
            or self.comando(["git", "rev-list", "--max-parents=0", "HEAD"]).stdout.splitlines()[0]
        )
        self.atual["base_protegidos"] = base
        diff = self.comando(["git", "diff", "--exit-code", base, "--", "dados", "nimbus", "testes"])
        assert not diff.stdout
        assert not self.comando(["git", "ls-files", ".env"]).stdout.strip(), ".env está versionado"
        config = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
        adk = [d for d in config["project"]["dependencies"] if d.startswith("google-adk==")]
        assert len(adk) == 1 and tuple(map(int, adk[0].split("==")[1].split("."))) >= (2, 2, 0)
        assert adk[0].split("==")[1].split(".")[0] == "2"
        for arquivo in (RAIZ / "esteira").glob("*.py"):
            codigo = arquivo.read_text(encoding="utf-8")
            assert "dados/diretorio.json" not in codigo and "dados\\diretorio.json" not in codigo
            for no in ast.walk(ast.parse(codigo)):
                nomes = (
                    [n.name for n in no.names]
                    if isinstance(no, ast.Import)
                    else [no.module or ""]
                    if isinstance(no, ast.ImportFrom)
                    else []
                )
                assert not any(n == "nimbus" or n.startswith("nimbus.") for n in nomes)
        readme = (RAIZ / "README.md").read_text(encoding="utf-8")
        assert all(titulo in readme for titulo in ["Arquitetura", "Garantias", "Como rodar"])
        exemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
        assert "GOOGLE_API_KEY=" in exemplo
        # Somente nomes de arquivos são exibidos, jamais valores encontrados.
        segredos = self.comando(
            ["git", "grep", "-l", "-E", "AIza[0-9A-Za-z_-]{35}", "--", ".", ":(exclude)uv.lock"],
            exigir=False,
        )
        assert segredos.returncode == 1, "Possível chave versionada ou falha na inspeção git grep"
        self.atual["evidencias"].append(
            {
                "adk": adk[0],
                "inspecao_estatica": "aprovada",
                "limite": "Inspeção estática complementa os testes; não prova ausência de todo segredo possível.",
            }
        )

    def executar(self):
        codigo = 0
        try:
            self.evidencia["commit"] = self.comando(["git", "rev-parse", "HEAD"]).stdout.strip()
            self.evidencia["git_status"] = self.comando(["git", "status", "--short"]).stdout
            for numero in range(1, 13):
                self.atual = {
                    "passo": numero,
                    "inicio": agora(),
                    "status": "executando",
                    "evidencias": [],
                }
                self.evidencia["etapas"].append(self.atual)
                self.salvar()
                print(f"Passo {numero}/12", flush=True)
                try:
                    getattr(self, f"passo{numero}")()
                    self.atual["status"] = "parcial" if "limitacao" in self.atual else "aprovado"
                except Exception as erro:
                    self.atual["status"] = "bloqueado" if isinstance(erro, Bloqueio) else "falhou"
                    self.atual["erro"] = {"classe": type(erro).__name__, "mensagem": str(erro)}
                    codigo = 2 if isinstance(erro, Bloqueio) else 1
                    break
                finally:
                    self.atual["fim"] = agora()
                    self.salvar()
        except KeyboardInterrupt:
            codigo = 130
            self.evidencia["erro"] = "Execução interrompida pelo usuário"
        except Exception as erro:
            codigo = 1
            self.evidencia["erro"] = {"classe": type(erro).__name__, "mensagem": str(erro)}
        finally:
            for nome in list(self.proprios):
                self.parar(nome)
            self.http.close()
            feitos = {p["passo"] for p in self.evidencia["etapas"]}
            self.evidencia["etapas"].extend(
                {"passo": n, "status": "nao_executado"} for n in range(1, 13) if n not in feitos
            )
            self.evidencia["fim"] = agora()
            self.evidencia["resultado"] = (
                "bloqueado"
                if codigo == 2
                else "falhou"
                if codigo
                else "parcial"
                if self.args.api_externa or self.args.porta != 8000
                else "aprovado"
            )
            self.salvar()
            print(f"Resultado: {self.evidencia['resultado']}. Evidência: {self.args.saida}")
        return codigo or (3 if self.args.api_externa or self.args.porta != 8000 else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--porta",
        type=int,
        default=8000,
        help="Porta da API; padrão oficial 8000. 8088 para validação local autorizada.",
    )
    parser.add_argument(
        "--api-externa", action="store_true", help="Não reinicia API: resultado sempre parcial"
    )
    parser.add_argument(
        "--base-ref",
        help="Commit original para comparar diretórios protegidos; padrão: primeiro commit",
    )
    parser.add_argument("--saida", type=Path, default=RAIZ / "docs/evidencias/fluxo-real.json")
    args = parser.parse_args()
    load_dotenv(RAIZ / ".env")
    return Avaliacao(args).executar()


if __name__ == "__main__":
    raise SystemExit(main())

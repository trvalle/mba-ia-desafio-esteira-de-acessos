"""Projeção HTTP e trilha durável, separadas dos eventos internos do ADK."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4


class Repositorio:
    def __init__(self, caminho: str):
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        self.caminho = caminho
        with self.conectar() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS pedidos (
                    id TEXT PRIMARY KEY, texto TEXT NOT NULL, objeto TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS trilha (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, pedido_id TEXT NOT NULL,
                    horario TEXT NOT NULL, etapa TEXT NOT NULL, detalhe TEXT NOT NULL
                );
            """)

    @contextmanager
    def conectar(self):
        db = sqlite3.connect(self.caminho, timeout=30)
        try:
            with db:
                yield db
        finally:
            db.close()

    def criar(self, texto):
        pedido_id = str(uuid4())
        objeto = dict(
            pedido_id=pedido_id,
            situacao="aguardando_resposta",
            pendencia=None,
            pedido=None,
            acessos={"criados": [], "revogados": []},
        )
        with self.conectar() as db:
            db.execute("INSERT INTO pedidos VALUES (?,?,?)", (pedido_id, texto, json.dumps(objeto)))
        return objeto

    def obter(self, pedido_id):
        with self.conectar() as db:
            linha = db.execute("SELECT objeto FROM pedidos WHERE id=?", (pedido_id,)).fetchone()
        return json.loads(linha[0]) if linha else None

    def texto(self, pedido_id):
        with self.conectar() as db:
            return db.execute("SELECT texto FROM pedidos WHERE id=?", (pedido_id,)).fetchone()[0]

    def atualizar(self, pedido_id, **campos):
        with self.conectar() as db:
            db.execute("BEGIN IMMEDIATE")
            objeto = json.loads(
                db.execute("SELECT objeto FROM pedidos WHERE id=?", (pedido_id,)).fetchone()[0]
            )
            objeto.update(campos)
            db.execute(
                "UPDATE pedidos SET objeto=? WHERE id=?",
                (json.dumps(objeto, ensure_ascii=False), pedido_id),
            )

    def acessos(self, pedido_id, operacao, recursos):
        with self.conectar() as db:
            db.execute("BEGIN IMMEDIATE")
            objeto = json.loads(
                db.execute("SELECT objeto FROM pedidos WHERE id=?", (pedido_id,)).fetchone()[0]
            )
            objeto["acessos"][operacao] = sorted(set(objeto["acessos"][operacao]) | set(recursos))
            db.execute("UPDATE pedidos SET objeto=? WHERE id=?", (json.dumps(objeto), pedido_id))

    async def auditar(self, pedido_id, etapa, detalhe):
        with self.conectar() as db:
            db.execute(
                "INSERT INTO trilha (pedido_id,horario,etapa,detalhe) VALUES (?,?,?,?)",
                (
                    pedido_id,
                    datetime.now(UTC).isoformat(),
                    etapa,
                    json.dumps(detalhe, ensure_ascii=False, default=str),
                ),
            )

    def trilha(self, pedido_id):
        with self.conectar() as db:
            linhas = db.execute(
                "SELECT horario,etapa,detalhe FROM trilha WHERE pedido_id=? ORDER BY seq",
                (pedido_id,),
            ).fetchall()
        return [dict(horario=h, etapa=e, detalhe=json.loads(d)) for h, e, d in linhas]

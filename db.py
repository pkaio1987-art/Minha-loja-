import sqlite3
import os
from flask import g

DB_PATH = os.path.join(os.path.dirname(__file__), "loja.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")

CATEGORIAS_PADRAO = [
    ("🚗", "Carros, Motos e Outros"),
    ("📱", "Celulares e Telefones"),
    ("💻", "Informática"),
    ("🏠", "Casa, Móveis e Decoração"),
    ("🧊", "Eletrodomésticos"),
    ("👕", "Calçados, Roupas e Bolsas"),
    ("🎮", "Games"),
    ("🎧", "Eletrônicos, Áudio e Vídeo"),
    ("💄", "Beleza e Cuidado Pessoal"),
    ("🏋️", "Esportes e Fitness"),
    ("🐶", "Pet Shop"),
    ("🧸", "Brinquedos e Hobbies"),
    ("⌚", "Joias e Relógios"),
    ("🛠️", "Ferramentas"),
    ("📚", "Livros"),
    ("🛒", "Supermercado"),
    ("🏗️", "Construção"),
    ("🎸", "Instrumentos Musicais"),
    ("🏢", "Imóveis"),
    ("🌾", "Agro"),
    ("🎨", "Arte e Papelaria"),
    ("🍼", "Bebês"),
]


def slugify(texto):
    import re
    import unicodedata
    nfkd = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", sem_acento).strip("-").lower()
    return slug


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app):
    with app.app_context():
        db = sqlite3.connect(DB_PATH)
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            db.executescript(f.read())
        cur = db.execute("SELECT COUNT(*) FROM categoria")
        if cur.fetchone()[0] == 0:
            for emoji, nome in CATEGORIAS_PADRAO:
                db.execute(
                    "INSERT INTO categoria (nome, emoji, slug) VALUES (?, ?, ?)",
                    (nome, emoji, slugify(nome)),
                )
        db.commit()
        db.close()
    app.teardown_appcontext(close_db)

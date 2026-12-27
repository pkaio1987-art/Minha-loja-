import os
import functools
import requests
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, g, flash, jsonify, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from db import get_db, init_db, slugify

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "troque-esta-chave-em-producao")

# --- Configuração ---
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD_HASH = os.environ.get(
    "ADMIN_PASSWORD_HASH",
    generate_password_hash(os.environ.get("ADMIN_PASSWORD", "mude-esta-senha")),
)
MP_ACCESS_TOKEN = os.environ.get("MP_ACCESS_TOKEN", "")
SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:5000")
NOME_DA_LOJA = os.environ.get("NOME_DA_LOJA", "Minha Loja")

init_db(app)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logado"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def get_categorias():
    return get_db().execute("SELECT * FROM categoria ORDER BY nome").fetchall()


def get_carrinho():
    return session.get("carrinho", {})  # {produto_id_str: quantidade}


def salvar_carrinho(carrinho):
    session["carrinho"] = carrinho
    session.modified = True


@app.context_processor
def inject_globals():
    carrinho = get_carrinho()
    qtd_carrinho = sum(carrinho.values())
    return dict(
        categorias_nav=get_categorias(),
        qtd_carrinho=qtd_carrinho,
        nome_da_loja=NOME_DA_LOJA,
    )


# ---------------------------------------------------------------------------
# Loja pública
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    db = get_db()
    busca = request.args.get("q", "").strip()
    if busca:
        produtos = db.execute(
            "SELECT * FROM produto WHERE ativo = 1 AND nome LIKE ? ORDER BY criado_em DESC LIMIT 60",
            (f"%{busca}%",),
        ).fetchall()
    else:
        produtos = db.execute(
            "SELECT * FROM produto WHERE ativo = 1 ORDER BY criado_em DESC LIMIT 24"
        ).fetchall()
    return render_template("index.html", produtos=produtos, busca=busca)


@app.route("/categoria/<slug>")
def categoria(slug):
    db = get_db()
    cat = db.execute("SELECT * FROM categoria WHERE slug = ?", (slug,)).fetchone()
    if not cat:
        abort(404)
    page = max(int(request.args.get("page", 1)), 1)
    por_pagina = 24
    offset = (page - 1) * por_pagina
    produtos = db.execute(
        "SELECT * FROM produto WHERE ativo = 1 AND categoria_id = ? "
        "ORDER BY criado_em DESC LIMIT ? OFFSET ?",
        (cat["id"], por_pagina, offset),
    ).fetchall()
    total = db.execute(
        "SELECT COUNT(*) FROM produto WHERE ativo = 1 AND categoria_id = ?", (cat["id"],)
    ).fetchone()[0]
    tem_mais = offset + por_pagina < total
    return render_template(
        "categoria.html", categoria=cat, produtos=produtos, page=page, tem_mais=tem_mais
    )


@app.route("/produto/<int:produto_id>")
def produto(produto_id):
    db = get_db()
    p = db.execute(
        "SELECT produto.*, categoria.nome AS categoria_nome, categoria.slug AS categoria_slug "
        "FROM produto JOIN categoria ON produto.categoria_id = categoria.id "
        "WHERE produto.id = ? AND produto.ativo = 1",
        (produto_id,),
    ).fetchone()
    if not p:
        abort(404)
    return render_template("produto.html", p=p)


@app.route("/carrinho/adicionar/<int:produto_id>", methods=["POST"])
def carrinho_adicionar(produto_id):
    db = get_db()
    p = db.execute("SELECT id, estoque FROM produto WHERE id = ? AND ativo = 1", (produto_id,)).fetchone()
    if not p:
        abort(404)
    carrinho = get_carrinho()
    chave = str(produto_id)
    quantidade_atual = carrinho.get(chave, 0)
    if quantidade_atual + 1 > p["estoque"]:
        return jsonify({"erro": "Sem estoque suficiente."}), 400
    carrinho[chave] = quantidade_atual + 1
    salvar_carrinho(carrinho)
    return jsonify({"ok": True, "qtd_carrinho": sum(carrinho.values())})


@app.route("/carrinho/remover/<int:produto_id>", methods=["POST"])
def carrinho_remover(produto_id):
    carrinho = get_carrinho()
    carrinho.pop(str(produto_id), None)
    salvar_carrinho(carrinho)
    return redirect(url_for("carrinho_ver"))


@app.route("/carrinho/atualizar/<int:produto_id>", methods=["POST"])
def carrinho_atualizar(produto_id):
    quantidade = max(int(request.form.get("quantidade", 1)), 0)
    carrinho = get_carrinho()
    if quantidade == 0:
        carrinho.pop(str(produto_id), None)
    else:
        carrinho[str(produto_id)] = quantidade
    salvar_carrinho(carrinho)
    return redirect(url_for("carrinho_ver"))


def _itens_do_carrinho():
    carrinho = get_carrinho()
    if not carrinho:
        return [], 0.0
    db = get_db()
    ids = list(carrinho.keys())
    placeholders = ",".join("?" * len(ids))
    produtos = db.execute(
        f"SELECT * FROM produto WHERE id IN ({placeholders})", ids
    ).fetchall()
    itens = []
    total = 0.0
    for p in produtos:
        qtd = carrinho.get(str(p["id"]), 0)
        if qtd <= 0:
            continue
        subtotal = p["preco"] * qtd
        total += subtotal
        itens.append({"produto": p, "quantidade": qtd, "subtotal": subtotal})
    return itens, total


@app.route("/carrinho")
def carrinho_ver():
    itens, total = _itens_do_carrinho()
    return render_template("carrinho.html", itens=itens, total=total)


@app.route("/checkout", methods=["POST"])
def checkout():
    nome_cliente = request.form.get("nome", "").strip()
    telefone_cliente = request.form.get("telefone", "").strip()
    if not nome_cliente:
        flash("Informe seu nome para continuar.")
        return redirect(url_for("carrinho_ver"))

    itens, total = _itens_do_carrinho()
    if not itens:
        flash("Seu carrinho está vazio.")
        return redirect(url_for("carrinho_ver"))

    db = get_db()
    cur = db.execute(
        "INSERT INTO pedido (nome_cliente, telefone_cliente, total, status) VALUES (?, ?, ?, 'pendente')",
        (nome_cliente, telefone_cliente, total),
    )
    pedido_id = cur.lastrowid
    for item in itens:
        db.execute(
            "INSERT INTO pedido_item (pedido_id, produto_id, nome_produto, preco_unitario, quantidade) "
            "VALUES (?, ?, ?, ?, ?)",
            (pedido_id, item["produto"]["id"], item["produto"]["nome"],
             item["produto"]["preco"], item["quantidade"]),
        )
    db.commit()

    if not MP_ACCESS_TOKEN:
        flash("Pagamento online ainda não configurado (falta MP_ACCESS_TOKEN). Pedido salvo como pendente.")
        return redirect(url_for("pedido_status", pedido_id=pedido_id))

    preference = {
        "items": [
            {
                "title": item["produto"]["nome"][:250],
                "quantity": item["quantidade"],
                "unit_price": item["produto"]["preco"],
                "currency_id": "BRL",
            }
            for item in itens
        ],
        "payer": {"name": nome_cliente},
        "back_urls": {
            "success": f"{SITE_URL}{url_for('pedido_status', pedido_id=pedido_id)}",
            "pending": f"{SITE_URL}{url_for('pedido_status', pedido_id=pedido_id)}",
            "failure": f"{SITE_URL}{url_for('pedido_status', pedido_id=pedido_id)}",
        },
        "auto_return": "approved",
        "notification_url": f"{SITE_URL}{url_for('mp_webhook')}",
        "external_reference": str(pedido_id),
    }

    try:
        resp = requests.post(
            "https://api.mercadopago.com/checkout/preferences",
            json=preference,
            headers={"Authorization": f"Bearer {MP_ACCESS_TOKEN}"},
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        flash(f"Erro ao iniciar o pagamento: {e}")
        return redirect(url_for("pedido_status", pedido_id=pedido_id))

    db.execute(
        "UPDATE pedido SET mp_preference_id = ? WHERE id = ?", (data.get("id"), pedido_id)
    )
    db.commit()

    salvar_carrinho({})  # esvazia o carrinho
    checkout_url = data.get("init_point") or data.get("sandbox_init_point")
    return redirect(checkout_url)


@app.route("/pedido/<int:pedido_id>")
def pedido_status(pedido_id):
    db = get_db()
    pedido = db.execute("SELECT * FROM pedido WHERE id = ?", (pedido_id,)).fetchone()
    if not pedido:
        abort(404)
    itens = db.execute("SELECT * FROM pedido_item WHERE pedido_id = ?", (pedido_id,)).fetchall()
    return render_template("pedido_status.html", pedido=pedido, itens=itens)


@app.route("/webhook/mercadopago", methods=["POST"])
def mp_webhook():
    """Recebe notificações do Mercado Pago e atualiza o status do pedido."""
    payment_id = request.args.get("data.id") or (request.get_json(silent=True) or {}).get("data", {}).get("id")
    if not payment_id or not MP_ACCESS_TOKEN:
        return "", 200
    try:
        resp = requests.get(
            f"https://api.mercadopago.com/v1/payments/{payment_id}",
            headers={"Authorization": f"Bearer {MP_ACCESS_TOKEN}"},
            timeout=15,
        )
        resp.raise_for_status()
        pagamento = resp.json()
    except requests.exceptions.RequestException:
        return "", 200

    pedido_id = pagamento.get("external_reference")
    status_mp = pagamento.get("status")  # approved, pending, rejected, etc.
    if pedido_id:
        db = get_db()
        db.execute(
            "UPDATE pedido SET status = ?, mp_payment_id = ? WHERE id = ?",
            (status_mp, str(payment_id), pedido_id),
        )
        db.commit()
    return "", 200


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        usuario = request.form.get("usuario", "")
        senha = request.form.get("senha", "")
        if usuario == ADMIN_USER and check_password_hash(ADMIN_PASSWORD_HASH, senha):
            session["admin_logado"] = True
            return redirect(request.args.get("next") or url_for("admin_dashboard"))
        flash("Usuário ou senha inválidos.")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logado", None)
    return redirect(url_for("admin_login"))


@app.route("/admin")
@login_required
def admin_dashboard():
    db = get_db()
    produtos = db.execute(
        "SELECT produto.*, categoria.nome AS categoria_nome FROM produto "
        "JOIN categoria ON produto.categoria_id = categoria.id ORDER BY produto.criado_em DESC"
    ).fetchall()
    pedidos = db.execute("SELECT * FROM pedido ORDER BY criado_em DESC LIMIT 50").fetchall()
    return render_template("admin/dashboard.html", produtos=produtos, pedidos=pedidos)


@app.route("/admin/produto/novo", methods=["GET", "POST"])
@login_required
def admin_produto_novo():
    if request.method == "POST":
        _salvar_produto(request.form)
        flash("Produto cadastrado.")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin/produto_form.html", produto=None, categorias=get_categorias())


@app.route("/admin/produto/<int:produto_id>/editar", methods=["GET", "POST"])
@login_required
def admin_produto_editar(produto_id):
    db = get_db()
    p = db.execute("SELECT * FROM produto WHERE id = ?", (produto_id,)).fetchone()
    if not p:
        abort(404)
    if request.method == "POST":
        _salvar_produto(request.form, produto_id=produto_id)
        flash("Produto atualizado.")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin/produto_form.html", produto=p, categorias=get_categorias())


@app.route("/admin/produto/<int:produto_id>/excluir", methods=["POST"])
@login_required
def admin_produto_excluir(produto_id):
    db = get_db()
    db.execute("UPDATE produto SET ativo = 0 WHERE id = ?", (produto_id,))
    db.commit()
    flash("Produto removido da loja.")
    return redirect(url_for("admin_dashboard"))


def _salvar_produto(form, produto_id=None):
    nome = form.get("nome", "").strip()
    descricao = form.get("descricao", "").strip()
    preco = float(form.get("preco", 0) or 0)
    preco_antigo_raw = form.get("preco_antigo", "").strip()
    preco_antigo = float(preco_antigo_raw) if preco_antigo_raw else None
    estoque = int(form.get("estoque", 0) or 0)
    categoria_id = int(form.get("categoria_id"))
    imagem_url = form.get("imagem_url", "").strip()

    db = get_db()
    if produto_id:
        db.execute(
            "UPDATE produto SET nome=?, descricao=?, preco=?, preco_antigo=?, estoque=?, "
            "categoria_id=?, imagem_url=? WHERE id=?",
            (nome, descricao, preco, preco_antigo, estoque, categoria_id, imagem_url, produto_id),
        )
    else:
        db.execute(
            "INSERT INTO produto (nome, descricao, preco, preco_antigo, estoque, categoria_id, imagem_url) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (nome, descricao, preco, preco_antigo, estoque, categoria_id, imagem_url),
        )
    db.commit()


if __name__ == "__main__":
    app.run(debug=True, port=5000)

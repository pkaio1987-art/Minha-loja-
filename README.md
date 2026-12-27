# Minha Loja — site de vendas com visual estilo Mercado Livre

Loja completa: catálogo com busca e 22 categorias, carrinho, pagamento
online via Mercado Pago (Pix/cartão/boleto) e painel administrativo para
cadastrar produtos aos poucos.

## O que já vem pronto

- Página inicial com busca e novidades
- Páginas de categoria (as 22 categorias que você pediu já estão cadastradas)
- Página de produto com imagem, preço, desconto e estoque
- Carrinho (adicionar, atualizar quantidade, remover)
- Checkout que cria uma preferência de pagamento no Mercado Pago (Pix, cartão, boleto)
- Confirmação automática de pagamento via webhook do Mercado Pago
- Painel admin (`/admin`) protegido por login, para cadastrar, editar e remover produtos
- Visual próprio inspirado no Mercado Livre (amarelo/azul), responsivo para celular

## Como rodar na sua máquina (teste local)

**Você vai precisar de um computador com Python para este passo** — mesmo
que a loja depois rode hospedada na nuvem e você só acesse pelo celular.

```bash
pip install -r requirements.txt
cp .env.example .env     # depois edite o .env com seus dados
python app.py
```

Abra **http://127.0.0.1:5000** — a loja já aparece com as 22 categorias
cadastradas, só falta você adicionar produtos pelo `/admin`.

**Login padrão do admin:** usuário `admin`, senha a que você definir em
`ADMIN_PASSWORD` no `.env` (ou `mude-esta-senha` se não configurar nada —
troque isso antes de colocar no ar).

## Como colocar no ar (sem precisar de computador depois de configurado)

Recomendo o **Render.com** (tem plano gratuito, mexe tudo pelo navegador,
inclusive do celular):

1. Suba esses arquivos para um repositório no GitHub (dá para fazer pelo
   app do GitHub no celular, ou peça para alguém te ajudar nesse passo único).
2. No Render: **New → Web Service**, conecte o repositório.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `gunicorn app:app`
5. Em **Environment**, adicione as variáveis do `.env.example`
   (`NOME_DA_LOJA`, `ADMIN_USER`, `ADMIN_PASSWORD`, `SECRET_KEY`,
   `MP_ACCESS_TOKEN`, `SITE_URL` com a URL que o Render vai te dar).
6. Depois do primeiro deploy, acesse `https://sua-loja.onrender.com/admin`
   pelo celular mesmo, e comece a cadastrar os produtos.

## Configurando o Mercado Pago

1. Crie uma conta de desenvolvedor em
   https://www.mercadopago.com.br/developers/panel
2. Pegue o **Access Token** (comece pelo de teste) e coloque em
   `MP_ACCESS_TOKEN`.
3. Quando quiser receber pagamentos de verdade, troque pelo Access Token
   de **produção** (precisa de conta Mercado Pago verificada).
4. Não precisa configurar nada manualmente no painel do Mercado Pago para
   o webhook — o app já envia a `notification_url` automaticamente em
   cada pagamento.

## Banco de dados

Usa SQLite (`loja.db`), criado automaticamente na primeira vez que o app
roda — não precisa instalar nenhum banco separado. Para 1000 produtos
isso é mais que suficiente; se a loja crescer muito, dá para migrar para
Postgres depois.

## Limitações desta primeira versão

- Sem cadastro/login de cliente (checkout é feito só com nome e WhatsApp).
- Sem cálculo de frete automático.
- Um admin só (sem múltiplos usuários com permissões diferentes).
- Imagem do produto é informada por URL (link de uma imagem já hospedada),
  não há upload de arquivo direto no painel ainda.

Qualquer uma dessas é possível adicionar depois — é só pedir.

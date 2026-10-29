"""
Teste de fluxo completo da API (rodar dentro de backend/):  python teste_fluxo.py

Usa um banco SQLite temporário: não mexe no banco.db nem no DATABASE_URL do .env.
"""
import os
import tempfile
from datetime import datetime, timedelta

# Precisa ser definido ANTES de importar o app
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/teste.db"
os.environ["SECRET_KEY"] = "chave-de-teste"
os.environ["COOKIE_SECURE"] = "false"  # o TestClient usa http
os.environ["ADMIN_EMAIL"] = "admin@restaurante.com"
os.environ["ADMIN_SENHA"] = "admin123"

from fastapi.testclient import TestClient  # noqa: E402

import security  # noqa: E402
from main import app  # noqa: E402

CSRF = {"X-Requested-With": "fetch"}


def esperar(cond, msg):
    print(f"[{'OK ' if cond else 'FALHOU'}] {msg}")
    if not cond:
        raise SystemExit(1)


def entrar_bearer(client, email, senha):
    r = client.post("/auth/login-form", data={"username": email, "password": senha})
    esperar(r.status_code == 200, f"Login ({email})")
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


amanha = (datetime.now() + timedelta(days=1)).replace(hour=20, minute=0, second=0, microsecond=0).isoformat()

with TestClient(app) as client:
    # --- Admin padrão e comandas criadas no start --------------------------
    admin = entrar_bearer(client, "admin@restaurante.com", "admin123")
    r = client.get("/comandas/", headers=admin)
    esperar(r.status_code == 200 and len(r.json()) == 20, "20 comandas criadas automaticamente")

    # --- Cadastro público (sempre CLIENTE) ---------------------------------
    r = client.post("/auth/criar_conta", json={"nome": "João", "email": "joao@teste.com", "senha": "123456"})
    esperar(r.status_code == 200 and r.json()["tipo"] == 0, "Cadastro público entra como CLIENTE")
    r = client.post("/auth/criar_conta", json={"nome": "X", "email": "x@teste.com", "senha": "123"})
    esperar(r.status_code == 422, "Senha curta é recusada")
    joao = entrar_bearer(client, "joao@teste.com", "123456")

    r = client.post("/comandas/abrir", json={}, headers=joao)
    esperar(r.status_code == 400, "Sem reserva não abre comanda")

    # --- Mesa e reserva ----------------------------------------------------
    r = client.post("/mesas/", json={"numero": 5, "capacidade": 4}, headers=admin)
    esperar(r.status_code == 200, "Admin cria mesa")
    id_mesa = r.json()["id"]
    r = client.post("/mesas/", json={"numero": 6, "capacidade": 2}, headers=joao)
    esperar(r.status_code == 403, "Cliente não cria mesa")

    r = client.post("/reservas/", json={"id_mesa": id_mesa, "data_reserva": amanha}, headers=joao)
    esperar(r.status_code == 400, "Primeira reserva sem contato é recusada")
    r = client.post("/reservas/", json={"id_mesa": id_mesa, "data_reserva": amanha, "contato": "11999999999"}, headers=joao)
    esperar(r.status_code == 200, "Reserva com contato cria o cliente formal")
    r = client.get("/mesas/", params={"data_reserva": amanha}, headers=joao)
    esperar(next(m for m in r.json() if m["id"] == id_mesa)["status"] == 0, "Mesa aparece reservada naquele horário")

    # --- Comanda e pedido --------------------------------------------------
    r = client.post("/comandas/abrir", json={}, headers=joao)
    esperar(r.status_code == 200 and r.json()["numero"] == 1, "Abre a primeira comanda livre")
    r = client.post("/comandas/abrir", json={}, headers=joao)
    esperar(r.status_code == 400, "Não abre segunda comanda para o mesmo cliente")

    r = client.post("/produtos/", json={"nome": "Filé", "preco": 59.9, "tipo": 0}, headers=admin)
    esperar(r.status_code == 200, "Admin cria produto")
    id_produto = r.json()["id"]
    esperar(client.get("/produtos/").status_code == 200, "Cardápio é público")

    r = client.post("/pedidos/", json={}, headers=joao)
    esperar(r.status_code == 200 and r.json()["id_comanda"] == 1, "Cliente cria pedido na própria comanda")
    id_pedido = r.json()["id"]

    r = client.post(f"/pedidos/{id_pedido}/itens", json={"id_produto": id_produto, "quantidade": 0}, headers=joao)
    esperar(r.status_code == 422, "Quantidade zero é recusada")
    r = client.post(f"/pedidos/{id_pedido}/itens", json={"id_produto": id_produto, "quantidade": 2}, headers=joao)
    esperar(r.status_code == 200 and float(r.json()["total"]) == 119.8, "Total calculado corretamente")

    # --- Permissões e transições -------------------------------------------
    r = client.post("/auth/criar_funcionario", json={"nome": "Maria", "email": "maria@r.com", "senha": "123456", "tipo": 1}, headers=joao)
    esperar(r.status_code == 403, "Cliente não cria funcionário")
    r = client.post("/auth/criar_funcionario", json={"nome": "Maria", "email": "maria@r.com", "senha": "123456", "tipo": 1}, headers=admin)
    esperar(r.status_code == 200, "Admin cria funcionário")
    maria = entrar_bearer(client, "maria@r.com", "123456")

    esperar(client.post(f"/pedidos/{id_pedido}/concluir", headers=maria).status_code == 400, "Não conclui pedido que não está em preparo")
    esperar(client.post(f"/pedidos/{id_pedido}/andamento", headers=maria).status_code == 200, "Funcionário inicia o preparo")
    esperar(client.post(f"/pedidos/{id_pedido}/andamento", headers=maria).status_code == 400, "Não inicia o preparo duas vezes")
    esperar(client.delete(f"/pedidos/{id_pedido}", headers=maria).status_code == 403, "Funcionário não deleta pedido")
    esperar(client.delete("/auth/usuarios/999", headers=maria).status_code == 403, "Funcionário não deleta usuário")

    # --- Extrato ignora pedido cancelado -----------------------------------
    r = client.post(f"/pedidos/{id_pedido}/cancelar", headers=joao)
    esperar(r.status_code == 200, "Cliente cancela o próprio pedido em preparo")
    r = client.get("/comandas/1/extrato", headers=joao)
    esperar(r.status_code == 200 and r.json()["total_consumido"] == 0, "Extrato não soma pedido cancelado")
    esperar(client.post(f"/pedidos/{id_pedido}/cancelar", headers=joao).status_code == 400, "Não cancela duas vezes")

    esperar(client.delete(f"/pedidos/{id_pedido}", headers=admin).status_code == 200, "Admin deleta pedido")

    # --- Excluir cliente libera a comanda dele -----------------------------
    id_joao = next(u["id"] for u in client.get("/auth/usuarios", headers=admin).json() if u["email"] == "joao@teste.com")
    esperar(client.delete(f"/auth/usuarios/{id_joao}", headers=admin).status_code == 200, "Admin exclui cliente")
    comanda1 = next(c for c in client.get("/comandas/", headers=admin).json() if c["numero"] == 1)
    esperar(comanda1["status"] == 1 and comanda1["id_cliente"] is None, "Comanda do cliente excluído voltou a ficar livre")

    # --- Recuperação de senha: não revela se o e-mail existe ---------------
    r = client.post("/auth/solicitar-reset", json={"email": "ninguem@teste.com"})
    esperar(r.status_code == 200, "Reset para e-mail inexistente responde igual (sem vazar)")
    r = client.post("/auth/redefinir-senha", json={"email": "ninguem@teste.com", "codigo": "000000", "nova_senha": "abcdef"})
    esperar(r.status_code == 400, "Redefinir com código inválido é recusado")

    # --- Tokens: refresh não vale como access ------------------------------
    esperar(
        client.get("/auth/me", headers={"Authorization": f"Bearer {security.criar_token(1, security.RENOVACAO)}"}).status_code == 401,
        "Refresh token não funciona como access token",
    )

# ---------------------------------------------------------------------------
# Login por COOKIE (como o site faz)
# ---------------------------------------------------------------------------
with TestClient(app) as site:
    r = site.post("/auth/login", json={"email": "admin@restaurante.com", "senha": "admin123"})
    esperar(r.status_code == 200 and "access_token" not in r.json(), "Login por cookie não devolve token no corpo")
    esperar("access_token" in site.cookies, "Cookie de acesso foi gravado")
    esperar("httponly" in r.headers["set-cookie"].lower(), "Cookie é HttpOnly")

    esperar(site.get("/auth/me").status_code == 200, "GET autenticado só com cookie")
    r = site.post("/mesas/", json={"numero": 90, "capacidade": 2})
    esperar(r.status_code == 403, "POST por cookie sem cabeçalho CSRF é bloqueado")
    r = site.post("/mesas/", json={"numero": 90, "capacidade": 2}, headers=CSRF)
    esperar(r.status_code == 200, "POST por cookie com cabeçalho CSRF funciona")

    esperar(site.post("/auth/refresh").status_code == 403, "Refresh sem cabeçalho CSRF é bloqueado")
    esperar(site.post("/auth/refresh", headers=CSRF).status_code == 200, "Refresh renova a sessão")

    esperar(site.post("/auth/logout", headers=CSRF).status_code == 200, "Logout")
    esperar(site.get("/auth/me").status_code == 401, "Depois do logout o cookie não vale mais")

print()
print("TODOS OS TESTES PASSARAM COM SUCESSO!")

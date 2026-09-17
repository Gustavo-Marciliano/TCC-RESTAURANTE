"""
Script de teste manual (não faz parte da entrega final) para validar o fluxo
completo da API antes de empacotar o projeto.
"""
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def esperar(cond, msg):
    status = "OK " if cond else "FALHOU"
    print(f"[{status}] {msg}")
    if not cond:
        raise SystemExit(1)


with client:
    # -----------------------------------------------------------------
    # 1) Login como admin padrão (criado automaticamente no startup)
    # -----------------------------------------------------------------
    r = client.post("/auth/login", json={"email": "admin@restaurante.com", "senha": "admin123"})
    esperar(r.status_code == 200, f"Login admin padrão funciona ({r.status_code})")
    admin_token = r.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    r = client.get("/comandas/", headers=admin_headers)
    esperar(r.status_code == 200 and len(r.json()) == 20, f"20 comandas foram criadas automaticamente ({len(r.json())})")

    # -----------------------------------------------------------------
    # 2) Cadastro de um usuário comum (vira CLIENTE, tipo=0)
    # -----------------------------------------------------------------
    r = client.post("/auth/criar_conta", json={"nome": "João Cliente", "email": "joao@teste.com", "senha": "123456"})
    esperar(r.status_code == 200 and r.json()["tipo"] == 0, f"Cadastro público entra como tipo CLIENTE (0) ({r.json()})")

    r = client.post("/auth/login", json={"email": "joao@teste.com", "senha": "123456"})
    esperar(r.status_code == 200, "Login do cliente funciona")
    joao_token = r.json()["access_token"]
    joao_headers = {"Authorization": f"Bearer {joao_token}"}

    # -----------------------------------------------------------------
    # 3) João ainda NÃO é cliente formal -> não pode abrir comanda
    # -----------------------------------------------------------------
    r = client.post("/comandas/abrir", json={}, headers=joao_headers)
    esperar(r.status_code == 400, f"Sem reserva, não pode abrir comanda ({r.status_code}: {r.json()['detail']})")

    # -----------------------------------------------------------------
    # 4) Admin cria uma mesa
    # -----------------------------------------------------------------
    r = client.post("/mesas/", json={"numero": 5, "capacidade": 4}, headers=admin_headers)
    esperar(r.status_code == 200, f"Admin cria mesa ({r.json()})")
    id_mesa = r.json()["id"]

    r = client.post("/mesas/", json={"numero": 5, "capacidade": 2}, headers=joao_headers)
    esperar(r.status_code == 401 or r.status_code == 403, f"Cliente comum NÃO pode criar mesa ({r.status_code})")

    # -----------------------------------------------------------------
    # 5) João faz a primeira reserva -> vira cliente formal + mesa reservada
    # -----------------------------------------------------------------
    r = client.post(
        "/reservas/",
        json={"id_mesa": id_mesa, "data_reserva": "2026-09-01T20:00:00"},
        headers=joao_headers,
    )
    esperar(r.status_code == 400, f"Primeira reserva sem contato falha pedindo telefone ({r.json()['detail']})")

    r = client.post(
        "/reservas/",
        json={"id_mesa": id_mesa, "data_reserva": "2026-09-01T20:00:00", "contato": "11999999999"},
        headers=joao_headers,
    )
    esperar(r.status_code == 200, f"Reserva com contato cria o cliente formal ({r.json()})")

    r = client.get("/mesas/", headers=joao_headers)
    mesa5 = next(m for m in r.json() if m["id"] == id_mesa)
    esperar(mesa5["status"] == 0, f"Mesa fica com status RESERVADA (0) ({mesa5})")

    # -----------------------------------------------------------------
    # 6) Agora João já é cliente formal -> consegue abrir comanda
    #    (o sistema atribui automaticamente a primeira comanda livre, nº 1)
    # -----------------------------------------------------------------
    r = client.post("/comandas/abrir", json={}, headers=joao_headers)
    esperar(
        r.status_code == 200 and r.json()["numero"] == 1,
        f"Cliente formal abre automaticamente a primeira comanda livre ({r.json()})",
    )

    r = client.post("/comandas/abrir", json={}, headers=joao_headers)
    esperar(r.status_code == 400, f"Não deixa abrir uma segunda comanda pro mesmo cliente ({r.json()['detail']})")

    r = client.get("/comandas/minha", headers=joao_headers)
    esperar(r.status_code == 200 and r.json()["numero"] == 1, "GET /comandas/minha retorna a comanda aberta")

    # -----------------------------------------------------------------
    # 7) Admin cadastra um produto no cardápio
    # -----------------------------------------------------------------
    r = client.post(
        "/produtos/",
        json={"nome": "Filé à Parmegiana", "preco": 59.9, "tipo": 0, "descricao": "Com fritas"},
        headers=admin_headers,
    )
    esperar(r.status_code == 200, f"Admin cria produto no cardápio ({r.json()})")
    id_produto = r.json()["id"]

    r = client.get("/produtos/")
    esperar(r.status_code == 200 and len(r.json()) >= 1, "Cardápio é público (sem token)")

    # -----------------------------------------------------------------
    # 8) João faz um pedido na sua comanda (sem precisar informar o número,
    #    o sistema detecta automaticamente a comanda que ele tem aberta)
    #    e adiciona um item
    # -----------------------------------------------------------------
    r = client.post("/pedidos/", json={}, headers=joao_headers)
    esperar(r.status_code == 200 and r.json()["id_comanda"] == 1, f"João cria pedido sem informar numero_comanda ({r.json()})")
    id_pedido = r.json()["id"]

    r = client.post(
        f"/pedidos/{id_pedido}/itens",
        json={"id_produto": id_produto, "quantidade": 2, "observacao": "sem cebola"},
        headers=joao_headers,
    )
    esperar(r.status_code == 200 and float(r.json()["total"]) == 119.8, f"Total do pedido calculado corretamente ({r.json()['total']})")

    # -----------------------------------------------------------------
    # 9) Cria conta de FUNCIONARIO (só admin pode) e testa permissões
    # -----------------------------------------------------------------
    r = client.post(
        "/auth/criar_funcionario",
        json={"nome": "Maria Garçonete", "email": "maria@restaurante.com", "senha": "123456", "tipo": 1},
        headers=joao_headers,
    )
    esperar(r.status_code == 403, f"Cliente comum NÃO pode criar funcionário ({r.status_code})")

    r = client.post(
        "/auth/criar_funcionario",
        json={"nome": "Maria Garçonete", "email": "maria@restaurante.com", "senha": "123456", "tipo": 1},
        headers=admin_headers,
    )
    esperar(r.status_code == 200, f"Admin cria conta de funcionário ({r.json()})")

    r = client.post("/auth/login", json={"email": "maria@restaurante.com", "senha": "123456"})
    maria_token = r.json()["access_token"]
    maria_headers = {"Authorization": f"Bearer {maria_token}"}

    # Funcionário PODE marcar andamento/concluir pedido
    r = client.post(f"/pedidos/{id_pedido}/andamento", headers=maria_headers)
    esperar(r.status_code == 200, f"Funcionário marca pedido como 'em andamento' ({r.json()})")

    # Funcionário NÃO PODE deletar pedido (regra explícita do restaurante)
    r = client.delete(f"/pedidos/{id_pedido}", headers=maria_headers)
    esperar(r.status_code == 403, f"Funcionário NÃO pode deletar pedido ({r.status_code}: {r.json()['detail']})")

    # Funcionário NÃO PODE deletar cadastro de usuário
    r = client.delete("/auth/usuarios/999", headers=maria_headers)
    esperar(r.status_code == 403, f"Funcionário NÃO pode deletar cadastros ({r.status_code})")

    # Admin PODE deletar o pedido
    r = client.delete(f"/pedidos/{id_pedido}", headers=admin_headers)
    esperar(r.status_code == 200, f"Admin consegue deletar pedido ({r.json()})")

    print()
    print("TODOS OS TESTES PASSARAM COM SUCESSO!")

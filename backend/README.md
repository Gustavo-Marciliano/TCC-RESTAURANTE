## Como rodar

```bash
pip install -r requirements.txt

# cria/atualiza as tabelas do banco (só precisa rodar isso na primeira vez
# ou quando o schema mudar)
alembic upgrade head

uvicorn main:app --reload
```

A documentação interativa (Swagger) fica em `http://127.0.0.1:8000/docs`.

> Nota: ao rodar, pode aparecer no console um aviso
> `(trapped) error reading bcrypt version`. É só um conflito de versão entre
> `passlib` e `bcrypt` na hora de detectar a versão instalada — não afeta o
> hash/verificação de senha, o login funciona normalmente.

## Conta admin padrão

Ao iniciar a API pela primeira vez (quando não existe nenhum usuário com
`tipo = ADMIN` no banco), uma conta admin é criada automaticamente:

```
email: admin@restaurante.com
senha: admin123
```

Essas credenciais ficam definidas em `main.py`, na constante `ADMIN_PADRAO`,
bem no topo do arquivo — **troque a senha assim que possível**, seja editando
essa constante antes do primeiro deploy, seja criando outra conta admin
(`POST /auth/criar_funcionario`) e desativando essa.

Junto com o admin, o sistema também cria automaticamente **20 comandas**
(números 1 a 20) na primeira execução. Dá pra mudar essa quantidade na
constante `TOTAL_COMANDAS` em `constants.py`.

## Tipos de usuário

Vindo de `constants.py` (igual ao que já existia no projeto original):

| Valor | Tipo | Poder |
|---|---|---|
| 0 | Cliente | Cadastro público. Vê cardápio/mesas, faz reservas, e depois de virar cliente formal faz pedidos. |
| 1 | Funcionário | "Cargo vazio" — não tem poder de deletar nada. Serve pra operação do dia a dia: gerenciar cardápio, comandas, avançar status de pedido. |
| 2 | Admin | Acesso total, incluindo deletar cadastros, mesas, produtos e pedidos. |

## A regra mais importante: usuário → cliente

Todo cadastro feito em `POST /auth/criar_conta` entra sempre como
**usuário do tipo CLIENTE (0)** — mas isso ainda não é o suficiente pra fazer
pedidos.

O usuário só vira **cliente de fato** (ganha um registro na tabela
`clientes`, com telefone de contato) na **primeira vez que faz uma reserva**
(`POST /reservas/`). É esse registro em `clientes` que dá a ele permissão
pra abrir comanda e fazer pedidos — sem reserva, essas rotas devolvem erro
400 avisando que é preciso reservar primeiro.

Fluxo resumido:

1. `POST /auth/criar_conta` → cria o usuário (tipo CLIENTE, ainda não é cliente formal)
2. `POST /auth/login` → pega o token JWT
3. `POST /reservas/` (informando `id_mesa`, `data_reserva` e, na primeira vez, `contato`) → cria a reserva, **cria o cliente formal automaticamente** e marca a mesa como reservada
4. `POST /comandas/abrir` → abre automaticamente a primeira comanda livre (menor número) pra esse cliente — ele não escolhe o número, o sistema atribui
5. `POST /pedidos/` → cria um pedido; o cliente não precisa informar `numero_comanda`, o sistema já sabe qual é a comanda aberta dele
6. `POST /pedidos/{id}/itens` → adiciona itens do cardápio ao pedido (o total é recalculado automaticamente)

## Comandas (sem sistema de pagamento)

Como não existe pagamento no sistema, o "fechamento da conta" funciona assim:
existem comandas físicas fixas (por padrão 20, numeradas de 1 a 20). Uma
comanda fica **livre** até um cliente "abrir" ela pra si — a partir daí, os
pedidos daquele atendimento ficam vinculados a essa comanda. Quando o
atendimento termina, um funcionário/admin **fecha** a comanda (ela só fecha
se não tiver pedido pendente/em andamento), liberando o número pro próximo
cliente.

Ao abrir, o cliente **não escolhe o número** — o sistema atribui
automaticamente a primeira comanda livre disponível (a de menor número). Se
o cliente já estiver com uma comanda aberta, a rota bloqueia e avisa qual é
o número dela, em vez de abrir uma segunda.

- `GET /comandas/` — lista todas as comandas (funcionário/admin)
- `GET /comandas/minha` — a comanda aberta do cliente logado
- `POST /comandas/abrir` — abre automaticamente a primeira comanda livre (cliente abre pra si mesmo; funcionário/admin abre em nome de um cliente informando `id_cliente` no corpo)
- `POST /comandas/{numero}/fechar` — libera a comanda (funcionário/admin)
- `GET /comandas/{numero}/extrato` — resumo dos pedidos e total consumido na comanda

## Regras de permissão que valem a pena destacar

- **Funcionário nunca deleta nada.** Ele é literalmente um "cargo vazio" além
  das ações operacionais (marcar pedido em andamento/concluído, abrir/fechar
  comanda, gerenciar cardápio). Qualquer `DELETE` (pedidos, cadastros de
  usuário, mesas, produtos, reservas) é restrito a `verificar_admin`.
- `POST /auth/criar_funcionario` (cria conta de funcionário ou admin) também
  é admin-only, por segurança — só quem já é admin cria contas privilegiadas.
- Um cliente só vê/edita os próprios pedidos, reservas e comanda; funcionário
  e admin enxergam tudo.

## Estrutura de arquivos

```
constants.py        tipos e status (cliente/funcionário/admin, status de pedido, mesa, etc.)
models.py            tabelas SQLAlchemy (Usuario, Mesas, Clientes, Reserva, Comanda, Produto, Pedido, ItemPedido, Restaurante)
schemas.py            schemas Pydantic de entrada/saída
dependencies.py      sessão do banco + verificação de token JWT + checagem de permissão (admin / staff)
main.py               criação da API, JWT, seed automático de admin/comandas no startup
auth_routes.py        cadastro, login, criar funcionário/admin, listar/excluir usuários
mesas_routes.py       CRUD de mesas
reservas_routes.py   criação/cancelamento de reservas (aqui o usuário vira cliente formal)
produtos_routes.py    CRUD do cardápio
comandas_routes.py    abrir/fechar comanda, extrato
order_routes.py       pedidos e itens de pedido
teste_fluxo.py         script de teste manual que roda o fluxo inteiro ponta a ponta (opcional, não é parte da API)
```

## Rodando o teste de fluxo completo (opcional)

Incluí um script (`teste_fluxo.py`) que simula o fluxo inteiro — cadastro,
login, tentativa de pedido sem ser cliente, reserva, virar cliente, abrir
comanda, fazer pedido, testar que funcionário não deleta nada, etc. Ele já
foi rodado durante o desenvolvimento e todos os testes passam. Pra rodar de
novo (usa um banco de teste em memória através do próprio `banco.db`, então
recomendo rodar em um banco separado ou resetar depois):

```bash
python teste_fluxo.py
```

## Próximos passos sugeridos (não implementados, fica a seu critério)

- Endpoint pra trocar a própria senha (`PUT /auth/me/senha`)
- Editar dados de mesa/produto sem recriar tudo do zero (`PATCH` parcial)
- Filtro de reservas/pedidos por data
- Notificação (e-mail/WhatsApp) quando o pedido muda de status

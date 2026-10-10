# ---------------------------------------------------------------------------
# Tipos de usuário
# ---------------------------------------------------------------------------
CLIENTE = 0
FUNCIONARIO = 1
ADMIN = 2

# ---------------------------------------------------------------------------
# Ativo / Inativo (usado no campo "ativo" do usuário)
# ---------------------------------------------------------------------------
ATIVO = 1
INATIVO = 0

# ---------------------------------------------------------------------------
# Status de mesa
# ---------------------------------------------------------------------------
MESA_DISPONIVEL = 1
MESA_RESERVADA = 0

# ---------------------------------------------------------------------------
# Status de reserva
# ---------------------------------------------------------------------------
RESERVA_ATIVA = 1
RESERVA_CANCELADA = 0

# Janela (em horas), antes e depois do horário pedido, considerada ao checar
# se uma mesa já está ocupada por outra reserva ativa. Duas reservas para a
# MESMA mesa só conflitam se caírem dentro dessa janela uma da outra —
# reservas em dias diferentes nunca conflitam.
RESERVA_DURACAO_HORAS = 2

# ---------------------------------------------------------------------------
# Status de comanda
# ---------------------------------------------------------------------------
COMANDA_LIVRE = 1
COMANDA_OCUPADA = 0

# Quantidade de comandas físicas do restaurante.
# São criadas automaticamente (números 1 a TOTAL_COMANDAS) na primeira
# execução da API, caso ainda não exista nenhuma no banco.
TOTAL_COMANDAS = 20

# ---------------------------------------------------------------------------
# Tipo de produto (cardápio)
# ---------------------------------------------------------------------------
# ATENÇÃO: estes números são os que estão gravados no banco (coluna produtos.tipo)
# e os que o frontend usa (api.js). Não mude sem converter os produtos existentes.
PRATO = 0
BEBIDA = 1
SOBREMESA = 2
ENTRADA = 3


# ---------------------------------------------------------------------------
# Status de pedido
# ---------------------------------------------------------------------------
PEDIDO_PENDENTE = 0
PEDIDO_ANDAMENTO = 1
PEDIDO_CONCLUIDO = 2
PEDIDO_CANCELADO = 3

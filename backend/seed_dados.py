# Script OPCIONAL de apoio para o desenvolvimento do frontend.
#
# Ele só ADICIONA dados de exemplo (mesas e produtos do cardápio) que ainda
# não existirem — nunca apaga nada que já esteja no banco. É seguro rodar
# mais de uma vez.
#
# Como rodar (de dentro da pasta backend/, com o ambiente virtual ativo):
#   python seed_dados.py
#
# Mapeamento de categoria usado no frontend (ver constants.py):
#   tipo 0 (ENTRADA) -> aba "Entradas"      no cardápio/pedidos
#   tipo 1 (PRATO)      -> aba "Pratos Principais"
#   tipo 2 (BEBIDA)     -> aba "Bebidas"
#   tipo 3 (SOBREMESA)  -> aba "Sobremesas"

from sqlalchemy.orm import sessionmaker

from constants import ENTRADA, BEBIDA, PRATO, SOBREMESA
from models import Mesas, Produto, db

Session = sessionmaker(bind=db)
session = Session()

MESAS_EXEMPLO = [
    (1, 4), (2, 2), (3, 4), (4, 4), (5, 6), (6, 4), (7, 2),
    (8, 2), (9, 2), (10, 6), (11, 4), (12, 2), (13, 8),
]

def _img(foto_id):
    """Monta a URL do Unsplash no mesmo padrão já usado no frontend (api.js)."""
    return f"https://images.unsplash.com/{foto_id}?auto=format&fit=crop&w=600&q=80"


PRODUTOS_EXEMPLO = [
    # --- Entradas (ENTRADA) ---
    ("Bruschetta Tradicional", "Pão italiano grelhado, tomates frescos, manjericão e azeite extravirgem.", 18.90, ENTRADA, _img("photo-1572695157366-5e585ab2b69f")),
    ("Caldo Verde Português", "Caldo com batatas, couve fininha e rodelas de chouriço defumado.", 16.90, ENTRADA, _img("photo-1547592180-85f173990554")),
    ("Batata Frita Rústica", "Corte artesanal rústico com ervas finas e maionese da casa.", 14.90, ENTRADA, _img("photo-1573080496219-bb080dd4f877")),
    ("Bolinha de Bacalhau", "Porção com 6 unidades recheadas com bacalhau temperado.", 19.90, ENTRADA, _img("photo-1601050690597-df0568f70950")),
    ("Dadinhos de Tapioca", "Porção com 8 dadinhos de tapioca, queijo coalho e geleia de pimenta.", 21.50, ENTRADA, _img("photo-1541833602-72220e29d7d1")),
    # --- Pratos Principais (PRATO) ---
    ("Spaghetti Carbonara", "Massa fresca artesanal, guanciale crocante, ovos e queijo pecorino.", 46.90, PRATO, _img("photo-1612874742237-6526221588e3")),
    ("Risoto de Cogumelos", "Arroz arbóreo cremoso com mix de cogumelos frescos e parmesão.", 52.90, PRATO, _img("photo-1476124369491-e7addf5db371")),
    ("Filé Mignon ao Poivre", "Medalhão grelhado ao ponto com molho de pimentas e purê de batatas.", 68.00, PRATO, _img("photo-1544025162-d76694265947")),
    ("Salmão Grelhado", "Posta fresca com crosta de ervas finas e legumes salteados.", 62.50, PRATO, _img("photo-1519708227418-c8fd9a32b7a2")),
    ("Picanha Grelhada Premium", "Corte nobre servido com farofa crocante, vinagrete e arroz biro-biro.", 74.90, PRATO, _img("photo-1432139555190-58524dae6a55")),
    # --- Bebidas (BEBIDA) ---
    ("Coca-Cola Lata", "Lata 350ml servida gelada.", 7.00, BEBIDA, _img("photo-1554866585-cd94860890b7")),
    ("Suco de Laranja", "Copo 400ml de suco 100% natural espremido na hora.", 9.50, BEBIDA, _img("photo-1613478223719-2ab802602423")),
    ("Limonada Suíça", "Copo 400ml de limonada batida com leite condensado.", 8.50, BEBIDA, _img("photo-1621263764928-df1444c5e859")),
    ("Chá Gelado de Limão", "Chá preto artesanal batido com suco fresco de limão.", 8.00, BEBIDA, _img("photo-1499638673689-79a0b5115d87")),
    ("Chopp Artesanal 500ml", "Chopp pilsen gelado com colarinho cremoso.", 14.00, BEBIDA, _img("photo-1608270586620-248524c67de9")),
    # --- Sobremesas (SOBREMESA) ---
    ("Petit Gâteau", "Bolo quente de chocolate belga com sorvete de baunilha.", 22.00, SOBREMESA, _img("photo-1624353365286-3f8d62daad51")),
    ("Macarons Franceses", "Torre de biscoitos franceses recheados em sabores sortidos.", 14.00, SOBREMESA, _img("photo-1569864358642-9d1684040f43")),
    ("Tiramisù Tradicional", "Biscoito champanhe, café e creme de mascarpone.", 24.50, SOBREMESA, _img("photo-1571877227200-a0d98ea607e9")),
    ("Cheesecake de Frutas Vermelhas", "Base de biscoito, creme de queijo e calda caseira.", 21.00, SOBREMESA, _img("photo-1533134242443-d4fd215305ad")),
    ("Brownie com Gelato", "Brownie denso de chocolate 70% com nozes e gelato de creme.", 23.90, SOBREMESA, _img("photo-1606313564200-e75d5e30476c")),
]


def seed():
    criadas_mesas = 0
    for numero, capacidade in MESAS_EXEMPLO:
        existe = session.query(Mesas).filter(Mesas.numero == numero).first()
        if not existe:
            session.add(Mesas(numero=numero, capacidade=capacidade))
            criadas_mesas += 1

    criados_produtos = 0
    atualizados_produtos = 0
    for nome, descricao, preco, tipo, imagem_url in PRODUTOS_EXEMPLO:
        existe = session.query(Produto).filter(Produto.nome == nome).first()
        if not existe:
            session.add(Produto(
                nome=nome, preco=preco, tipo=tipo, descricao=descricao,
                disponivel=True, imagem_url=imagem_url,
            ))
            criados_produtos += 1
        elif not existe.imagem_url:
            # Produto já existia (de uma execução anterior do seed, antes de
            # existir foto por produto) — só preenche a foto que está faltando.
            existe.imagem_url = imagem_url
            atualizados_produtos += 1

    session.commit()
    print(f"{criadas_mesas} mesa(s) nova(s) criada(s).")
    print(f"{criados_produtos} produto(s) novo(s) criado(s).")
    print(f"{atualizados_produtos} produto(s) existente(s) com foto preenchida.")


if __name__ == "__main__":
    seed()
    session.close()

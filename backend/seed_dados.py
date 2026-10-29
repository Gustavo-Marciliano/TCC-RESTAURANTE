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
#   tipo 3 (ENTRADA)   -> aba "Entradas"      no cardápio/pedidos
#   tipo 0 (PRATO)     -> aba "Pratos Principais"
#   tipo 1 (BEBIDA)    -> aba "Bebidas"
#   tipo 2 (SOBREMESA) -> aba "Sobremesas"

from constants import BEBIDA, ENTRADA, PRATO, SOBREMESA
from database import SessionLocal
from models import Mesas, Produto

MESAS_EXEMPLO = [
    (1, 4), (2, 2), (3, 4), (4, 4), (5, 6), (6, 4), (7, 2),
    (8, 2), (9, 2), (10, 6), (11, 4), (12, 2), (13, 8),
]

def _img(foto):
    """URL completa fica como está; um id do Unsplash (photo-...) vira a URL no padrão do frontend."""
    if foto.startswith("http"):
        return foto
    return f"https://images.unsplash.com/{foto}?auto=format&fit=crop&w=600&q=80"


PRODUTOS_EXEMPLO = [
    # --- Entradas (ENTRADA) ---
    ("Bruschetta Tradicional", "Pão italiano grelhado, tomates frescos, manjericão e azeite extravirgem.", 18.90, ENTRADA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRHvd9wYRCqh3Tnl5qkW2tVYX3qI2f4M9MkcyVE9T8ifw&s=10")),
    ("Caldo Verde Português", "Caldo com batatas, couve fininha e rodelas de chouriço defumado.", 16.90, ENTRADA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTRqJ6iP77jwXsQ73hw_k4-d9YuqfjdCUX5LvncHKt80w&s=10")),
    ("Batata Frita Rústica", "Corte artesanal rústico com ervas finas e maionese da casa.", 14.90, ENTRADA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTrx1BKELio2P9NtyNo9jHcO1r5vEjVqSW6941Un18_tg&s=10")),
    ("Bolinha de Bacalhau", "Porção com 6 unidades recheadas com bacalhau temperado.", 19.90, ENTRADA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRaXigZhD9yKbn1bzRj70ber1yQpZlD0Ed9Wbj-od9qnw&s=10")),
    ("Dadinhos de Tapioca", "Porção com 8 dadinhos de tapioca, queijo coalho e geleia de pimenta.", 21.50, ENTRADA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQtDqBZnFtcR_xJc9pSB9zgCv_WcBWCLTphIK-v-JWuOg&s=10")),
    # --- Pratos Principais (PRATO) ---
    ("Spaghetti Carbonara", "Massa fresca artesanal, guanciale crocante, ovos e queijo pecorino.", 46.90, PRATO, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcTJS_TaqlRm3CrLh6CsKMyxD2jd6Rf4pPk9rblhEc8cyA&s=10")),
    ("Risoto de Cogumelos", "Arroz arbóreo cremoso com mix de cogumelos frescos e parmesão.", 52.90, PRATO, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRneTkgtspyPigdJ0ObjixUFXsctoW8UsSL10ekAJa4VA&s=10")),
    ("Filé Mignon ao Poivre", "Medalhão grelhado ao ponto com molho de pimentas e purê de batatas.", 68.00, PRATO, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSyIUshha8oexpWXDeWqx1dpiFteAPxdOm6P3K1-zwWIw&s=10")),
    ("Salmão Grelhado", "Posta fresca com crosta de ervas finas e legumes salteados.", 62.50, PRATO, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRnwrLHJ7-kJbJJnr9hj11-L6DfpTElYO7KVozSSwsRng&s=10")),
    ("Picanha Grelhada Premium", "Corte nobre servido com farofa crocante, vinagrete e arroz biro-biro.", 74.90, PRATO, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSl77_OzVle84at6jpDYrKtuQ--Qgo0CnpK2_qCrbNWoA&s=10")),
    # --- Bebidas (BEBIDA) ---
    ("Coca-Cola Lata", "Lata 350ml servida gelada.", 7.00, BEBIDA, _img("photo-1554866585-cd94860890b7")),
    ("Suco de Laranja", "Copo 400ml de suco 100% natural espremido na hora.", 9.50, BEBIDA, _img("photo-1613478223719-2ab802602423")),
    ("Limonada Suíça", "Copo 400ml de limonada batida com leite condensado.", 8.50, BEBIDA, _img("photo-1621263764928-df1444c5e859")),
    ("Chá Gelado de Limão", "Chá preto artesanal batido com suco fresco de limão.", 8.00, BEBIDA, _img("photo-1499638673689-79a0b5115d87")),
    ("Chopp Artesanal 500ml", "Chopp pilsen gelado com colarinho cremoso.", 14.00, BEBIDA, _img("photo-1608270586620-248524c67de9")),
    # --- Sobremesas (SOBREMESA) ---
    ("Petit Gâteau", "Bolo quente de chocolate belga com sorvete de baunilha.", 22.00, SOBREMESA, _img("photo-1624353365286-3f8d62daad51")),
    ("Macarons Franceses", "Torre de biscoitos franceses recheados em sabores sortidos.", 14.00, SOBREMESA, _img("photo-1569864358642-9d1684040f43")),
    ("Tiramisù Tradicional", "Biscoito champanhe, café e creme de mascarpone.", 24.50, SOBREMESA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSP9-mZgmVKSZf7g8PIbxe2RmC8Wc5JuzLycHSSC-uw-g&s=10")),
    ("Cheesecake de Frutas Vermelhas", "Base de biscoito, creme de queijo e calda caseira.", 21.00, SOBREMESA, _img("https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSXqN-vHEbnDukP0EL8nXkWCZZvb-_aT1BuJjp4Nto3Eg&s=10")),
    ("Brownie com Gelato", "Brownie denso de chocolate 70% com nozes e gelato de creme.", 23.90, SOBREMESA, _img("photo-1606313564200-e75d5e30476c")),
]


def seed():
    with SessionLocal() as session:
        mesas_novas = produtos_novos = fotos_preenchidas = 0

        for numero, capacidade in MESAS_EXEMPLO:
            if not session.query(Mesas).filter(Mesas.numero == numero).first():
                session.add(Mesas(numero=numero, capacidade=capacidade))
                mesas_novas += 1

        for nome, descricao, preco, tipo, imagem_url in PRODUTOS_EXEMPLO:
            existente = session.query(Produto).filter(Produto.nome == nome).first()
            if not existente:
                session.add(Produto(nome=nome, preco=preco, tipo=tipo, descricao=descricao, imagem_url=imagem_url))
                produtos_novos += 1
            elif not existente.imagem_url:
                existente.imagem_url = imagem_url  # só completa a foto que faltava
                fotos_preenchidas += 1

        session.commit()

    print(f"{mesas_novas} mesa(s) nova(s) criada(s).")
    print(f"{produtos_novos} produto(s) novo(s) criado(s).")
    print(f"{fotos_preenchidas} produto(s) existente(s) com foto preenchida.")


if __name__ == "__main__":
    seed()

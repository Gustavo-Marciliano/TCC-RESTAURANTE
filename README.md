# Restaurante — Frontend + Backend

Projeto completo: o frontend estático (`frontend/`) conectado de verdade à
API FastAPI (`backend/`). Este README explica como colocar os dois pra
rodar juntos. Documentação específica de cada regra de negócio da API
continua em `backend/README.md`.

## Atualização — correções de bugs reportados

Duas coisas foram corrigidas depois do primeiro teste:

1. **Token expirando forçava login de novo.** O token de acesso dura só 30
   minutos (config do backend) e o app não estava renovando ele sozinho.
   Agora `api.js` detecta quando uma chamada falha por token vencido e
   renova automaticamente em segundo plano usando o `refresh_token`
   (válido por 7 dias) — sem interromper o que você está fazendo.
2. **"Minha Conta" caía de novo no login, e usar a conta admin/funcionário
   nas telas de Pedidos/Reservas mostrava um erro pedindo `id_cliente`.**
   Criei uma página real `conta.html` (mostra nome, e-mail, tipo de conta).
   E como essas telas são feitas pra **clientes** — a API pede `id_cliente`
   quando quem está logado é funcionário/admin, porque nesse caso ele abriria
   a comanda em nome de outra pessoa — agora o site detecta isso e mostra um
   aviso claro em vez do erro cru, orientando a usar `/docs` ou trocar de
   conta.

## Como rodar

### 1. Backend (API)

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload
```

A API sobe em `http://127.0.0.1:8000` (documentação interativa em
`http://127.0.0.1:8000/docs`). Deixe esse terminal aberto.

> Se aparecer o aviso `(trapped) error reading bcrypt version` no console,
> pode ignorar — é só um conflito de versão entre `passlib` e `bcrypt` na
> hora de detectar a versão instalada, não afeta login nem senha.

O banco (`banco.db`) já vem com uma conta admin, 13 mesas e 20 produtos de
exemplo (veja "Dados de exemplo" abaixo) — não precisa rodar mais nada pra
testar.

### 2. Frontend

Não precisa de segundo terminal: o próprio backend entrega o site. Com o
`uvicorn` rodando, abra **http://127.0.0.1:8000** (clientes) ou
**http://127.0.0.1:8000/painel** (equipe: administrador e funcionário).

(Se preferir editar o front com o "Live Server" do VS Code ou
`python3 -m http.server 5500` dentro de `frontend/`, também funciona: nesse
caso a API continua sendo o backend local em `127.0.0.1:8000`.)

### Publicar no Render

Veja o passo a passo em [`DEPLOY.md`](DEPLOY.md): um único serviço no Render
entrega API e site.

### 3. Testando

1. Crie uma conta em **Cadastro**.
2. Faça **Login**.
3. Veja o **Cardápio** (dados reais vindos da API).
4. Faça uma **Reserva** — na primeira vez o sistema pede um telefone de
   contato (é assim que você "vira cliente formal" no backend, ver
   `backend/README.md`).
5. Depois de reservar, vá em **Pedidos**, monte um carrinho e finalize —
   isso abre uma comanda automaticamente e envia o pedido pra cozinha.

Se preferir testar como administrador, use a conta padrão:
```
email: admin@restaurante.com
senha: admin123
```
(o login do site é o mesmo para todos: clientes caem no site e a equipe cai
no **Painel da equipe**, em `/painel`. A documentação da API continua em
`/docs`, mas não é mais necessária para o dia a dia.)

## O que precisou ser mudado para conectar os dois

Você pediu pra eu não trocar o *tipo* de nenhum elemento (ex.: o botão que
seleciona mesa continua sendo o mesmo card clicável de sempre) — todas as
mudanças abaixo são só de dados/lógica, a interface continua a mesma:

- **Backend:** adicionado CORS em `main.py` (`CORSMiddleware`) — sem isso o
  navegador bloqueia toda chamada do frontend pra API. Nenhuma regra de
  negócio foi alterada.
- **Backend:** criado `seed_dados.py` (opcional, só *adiciona* dados, nunca
  apaga nada) pra popular mesas e produtos de exemplo, já que o banco só
  tinha 1 produto de teste e 2 mesas.
- **Frontend:** criado `api.js`, compartilhado por todas as páginas, com a
  lógica de login/token (guardado no `localStorage` do navegador) e o
  helper de chamadas à API.
- **Frontend:** `login.html`, `cadastro.html`, `cardapio.html`,
  `pedidos.html` e `reservas.html` passaram a usar dados reais da API em
  vez dos dados fixos que existiam antes.
- **Cardápio:** o backend só tem 4 tipos de produto (`PRATO`, `BEBIDA`,
  `SOBREMESA`, `ENTRADA`), então mapeei 1 tipo pra cada uma das 4 abas
  que já existiam: `ENTRADA → Entradas`, `PRATO → Pratos Principais`,
  `BEBIDA → Bebidas`, `SOBREMESA → Sobremesas`. A aba **"Destaques &
  Ofertas" foi removida**, porque o backend não tem conceito de
  desconto/promoção (não existe campo de preço antigo nem de "produto em
  destaque") — não fazia sentido inventar esse dado.
- **Fotos do cardápio:** o backend não guarda foto por produto (só nome,
  descrição, preço, tipo e disponibilidade), então uso uma imagem genérica
  por categoria em vez de uma foto por prato. Se um dia vocês adicionarem
  um campo `imagem_url` no `Produto`, é rápido trocar isso por fotos reais.
- **Mapa de mesas:** o layout original tinha duas mesas "redondas" e
  espaços em branco só de enfeite — como o backend não guarda formato de
  mesa, o mapa agora é gerado dinamicamente a partir das mesas reais
  cadastradas (todas exibidas como o mesmo card, só variando número e
  capacidade).
- **Disponibilidade por data:** o backend controla a mesa como
  disponível/reservada de forma **global** (não por data/horário
  específico). Ou seja: a data e o horário que você escolhe no calendário
  são gravados na reserva (pra referência), mas uma mesa reservada fica
  bloqueada pra qualquer data até alguém cancelar — não existe agenda por
  horário. Isso é uma limitação da modelagem atual do backend, não do
  frontend; se quiser reservas por horário de verdade, dá pra evoluir o
  modelo de `Mesas`/`Reserva` pra isso.
- Corrigi também um pequeno bug que já existia no `script.js` do carrossel
  da home (ele quebrava no console porque procurava um `.next`/`.prev`
  que não existe no layout atual) — só adicionei checagens de segurança,
  não mudei nada visual.

## Dados de exemplo já no banco

- **1 admin:** `admin@restaurante.com` / `admin123`
- **13 mesas** (capacidades variadas, de 2 a 8 lugares)
- **20 produtos** (5 em cada categoria)
- **20 comandas** livres (criadas automaticamente pelo backend)

Quer resetar tudo e começar do zero? Apague `backend/banco.db` e suba a
API de novo — ela recria o admin e as comandas sozinha. Se quiser os dados
de exemplo (mesas/produtos) de volta, rode `python seed_dados.py` depois.

## Estrutura

```
restaurante-full/
├── backend/     API FastAPI (ver backend/README.md para as regras de negócio)
└── frontend/    Site estático (HTML/CSS/JS puro, sem build)
```

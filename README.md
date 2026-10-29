# Restaurante — Frontend + Backend

Site estático (`frontend/`, HTML/CSS/JS puro) servido pela API FastAPI (`backend/`).
Um único serviço entrega as duas coisas.

## Como rodar

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env        # edite o SECRET_KEY (instruções dentro do arquivo)
uvicorn main:app --reload
```

- Site dos clientes: http://127.0.0.1:8000
- Painel da equipe: http://127.0.0.1:8000/painel
- Documentação da API: http://127.0.0.1:8000/docs (use "Authorize" com e-mail e senha)

No primeiro start o backend cria sozinho as tabelas, as 20 comandas e uma conta
admin (`admin@restaurante.com` / `admin123`, ou o que estiver em `ADMIN_EMAIL`/`ADMIN_SENHA`).
**Troque essa senha:** crie seu próprio admin em *Usuários* e exclua o padrão.

Mesas e cardápio de exemplo: `python seed_dados.py` (só adiciona, nunca apaga; pode rodar várias vezes).
Para começar do zero localmente, apague `backend/banco.db` e suba a API de novo.

## Testes

```bash
cd backend
python teste_fluxo.py
```

Roda o fluxo completo (cadastro, reserva, comanda, pedido, permissões e login por
cookie) em um banco temporário — não toca no seu `banco.db`.

## Estrutura do backend

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Monta o app: CORS, rotas e entrega do site |
| `settings.py` | Todas as variáveis de ambiente (único lugar com `os.getenv`) |
| `database.py` | Conexão, sessão por requisição e `Base` |
| `models.py` | Tabelas |
| `schemas.py` | Entrada/saída da API (com validações) |
| `security.py` | Senhas (bcrypt), tokens JWT e cookies |
| `dependencies.py` | Quem está logado, permissões e buscas reutilizadas pelas rotas |
| `constants.py` | Tipos e status (os números são os gravados no banco) |
| `bootstrap.py` | Admin e comandas criados no primeiro start |
| `*_routes.py` | Endpoints de `auth`, `mesas`, `reservas`, `produtos`, `comandas`, `pedidos` |
| `email_service.py` | Envio do código de recuperação de senha (Brevo) |

## Login por cookie

- `POST /auth/login` grava dois cookies **HttpOnly** (o JavaScript da página não consegue lê-los):
  `access_token` (1 h, vai para toda a API) e `refresh_token` (7 dias, só vai para `/auth/*`).
- O `api.js` envia os cookies sozinho e renova a sessão quando o acesso vence (`POST /auth/refresh`).
  `POST /auth/logout` apaga os cookies.
- **CSRF:** pedidos que alteram dados e usam cookie precisam do cabeçalho
  `X-Requested-With: fetch` (o `api.js` já envia). Quem usa `Authorization: Bearer` (o `/docs`, testes) não precisa.
- **Aviso de cookies (LGPD):** `frontend/cookies.js` mostra o banner com *Aceitar* / *Recusar* em todas as páginas.
  *Recusar* mantém só os cookies essenciais (o de login, que não depende de consentimento): o site e o login
  funcionam igual. A escolha fica no `localStorage`, vale 12 meses e serve de gatilho para futuros cookies opcionais
  (`consentimentoCookies.permiteOpcionais()`). O link "gerenciar preferências" está na Política de Privacidade.
- No navegador fica só um "recibo" sem segredo (`nome` e `tipo_usuario`) no `localStorage`, para escolher o menu.
- Variáveis: `COOKIE_SECURE` (`true` em produção/HTTPS, `false` em http local) e
  `COOKIE_SAMESITE` (`lax` quando site e API estão no mesmo endereço — o caso padrão).
  Se hospedar o site em **outro domínio**, use `COOKIE_SAMESITE=none` e liste o site em
  `CORS_ORIGINS`; alguns navegadores bloqueiam cookies de terceiros, então o recomendado é manter tudo no mesmo endereço.

## Regras de negócio (resumo)

- Cadastro público cria sempre um **cliente** (tipo 0). Só o admin cria funcionário/admin.
- O usuário só vira "cliente formal" na **primeira reserva** (informa o telefone). Só então pode abrir comanda e pedir.
- Disponibilidade de mesa é calculada por horário: duas reservas da mesma mesa conflitam se
  estiverem a menos de 2 h uma da outra (`RESERVA_DURACAO_HORAS`).
- A comanda aberta é sempre a de menor número livre. Só fecha sem pedidos pendentes/em preparo.
- Pedido: `pendente → em preparo → concluído`; pode ser cancelado enquanto pendente ou em preparo.
  Itens só mudam com o pedido pendente. Pedidos cancelados não entram no total da comanda.
- Excluir (usuário, pedido, reserva, mesa, produto) é sempre exclusivo do admin.

## Publicar no Render (API + site em um único serviço)

O backend agora entrega também a pasta `frontend/`. Resultado: **um endereço só**
(ex.: `https://tcc-restaurante-8ecn.onrender.com`) com:

| Endereço   | O que abre                                  |
|------------|---------------------------------------------|
| `/`        | site dos clientes                           |
| `/painel`  | Painel da equipe (admin e funcionário)      |
| `/docs`    | documentação da API (não precisa mais dela) |
| `/saude`   | teste rápido: responde se a API está no ar  |

### Opção A — atualizar o serviço que você já tem

1. Substitua o conteúdo do repositório por esta versão e faça `git push`.
   Confirme que **`backend/.env` não foi enviado** (o `.gitignore` já bloqueia).
2. No Render, abra o serviço > **Settings** e ajuste:
   - **Root Directory:** deixe vazio
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/saude`
3. Em **Environment**, mantenha o que já existe: `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`,
   `DATABASE_URL`, `BREVO_API_KEY`, `EMAIL_FROM`, `EMAIL_FROM_NOME`, e **adicione
   `COOKIE_SECURE=true`** (o login agora usa cookies, que só devem trafegar por HTTPS).
   `ALGORITHM` e `SMTP_*` não são mais necessárias; pode apagar.
   Opcional: `ADMIN_EMAIL` e `ADMIN_SENHA` definem a conta admin criada num banco vazio.
4. **Manual Deploy > Clear build cache & deploy.**

Se o seu front estava publicado em outro lugar (Static Site, Netlify, GitHub
Pages), desative-o: o endereço do Render passa a servir tudo. Com login por
cookie, o recomendado é site e API no **mesmo endereço**. Manter o front em
outro domínio exige `COOKIE_SAMESITE=none` e `CORS_ORIGINS=https://seu-front`, e
navegadores que bloqueiam cookies de terceiros (Safari, por ex.) vão derrubar o
login. Se o endereço do serviço no Render mudar, troque `URL_BACKEND_PRODUCAO` no `frontend/api.js`.

### Opção B — serviço novo pelo `render.yaml`

Render > **New > Blueprint** > escolha o repositório. Ele pede `DATABASE_URL`,
`BREVO_API_KEY` e `EMAIL_FROM`. Atenção: o `SECRET_KEY` é gerado novo, então
quem estava logado precisa entrar de novo.

### Depois do deploy, teste nesta ordem

1. `…/saude` mostra `{"mensagem": "API do restaurante funcionando"}`.
2. `…/` abre o site e o cardápio carrega.
3. `…/painel` > entre com `admin@restaurante.com` / `admin123`.
4. Em **Usuários**, crie seu administrador com e-mail real, entre com ele e
   exclua o administrador padrão (a senha padrão não pode ser trocada pela API).

### Se o login mostrar erro

Abra o navegador em F12 > **Network**, tente entrar e clique na chamada `login`:
a coluna *Request URL* mostra para onde o site está enviando o login. Ela deve
começar com o endereço do seu serviço no Render (ou `127.0.0.1:8000` local).

### Pontos de atenção

- **Chaves expostas:** o `.env` que veio no zip tem a chave do Brevo e a senha
  SMTP. Se ele já foi para o GitHub ou circulou por chat/e-mail, gere chaves novas
  (apagar o arquivo não limpa o histórico do Git).
- **Banco:** em produção use o PostgreSQL (`DATABASE_URL`). O disco do Render
  gratuito é apagado a cada deploy, então SQLite não serve lá.
- **Banco novo/vazio:** a conta admin e as 20 comandas são criadas sozinhas.
  Mesas e cardápio você cadastra pelo painel, ou roda `python seed_dados.py` na
  sua máquina com a `DATABASE_URL` de produção no `backend/.env`.
- **Plano gratuito dorme** após ~15 min sem acesso: a primeira visita pode levar
  cerca de 1 minuto (o painel mostra um aviso enquanto espera).
- **Alterações em tabelas** (alembic) não rodam sozinhas no deploy.
- **CORS:** não é necessário em produção (mesma origem). O padrão só libera o
  Live Server local; para outro site, defina `CORS_ORIGINS=https://seu-site` (sem `*`).
- **Sessões antigas:** quem estava logado antes desta versão precisa entrar de novo (o formato do token mudou).

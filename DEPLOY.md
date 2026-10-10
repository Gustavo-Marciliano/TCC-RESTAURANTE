# Publicar no Render (API + site em um único serviço)

O backend agora entrega também a pasta `frontend/`. Resultado: **um endereço só**
(ex.: `https://tcc-restaurante-8ecn.onrender.com`) com:

| Endereço   | O que abre                                  |
|------------|---------------------------------------------|
| `/`        | site dos clientes                           |
| `/painel`  | Painel da equipe (admin e funcionário)      |
| `/docs`    | documentação da API (não precisa mais dela) |
| `/saude`   | teste rápido: responde se a API está no ar  |

## Estrutura do repositório (raiz do GitHub)

```
backend/
frontend/
render.yaml
.python-version
DEPLOY.md
```

## Opção A — atualizar o serviço que você já tem

1. Substitua o conteúdo do repositório por esta versão e faça `git push`.
   Confirme que **`backend/.env` não foi enviado** (o `.gitignore` já bloqueia).
2. No Render, abra o serviço > **Settings** e ajuste:
   - **Root Directory:** deixe vazio
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/saude`
3. Em **Environment**, mantenha o que já existe: `SECRET_KEY`, `ALGORITHM`,
   `ACCESS_TOKEN_EXPIRE_MINUTES`, `DATABASE_URL`, `BREVO_API_KEY`, `EMAIL_FROM`,
   `EMAIL_FROM_NOME`. (`SMTP_*` não são mais usadas pelo código; pode apagar.)
4. **Manual Deploy > Clear build cache & deploy.**

Se o seu front estava publicado em outro lugar (Static Site, Netlify, GitHub
Pages), ele pode ser desativado: o endereço do Render passa a servir tudo. Se
preferir mantê-lo lá, funciona também: o `frontend/api.js` aponta para
`URL_BACKEND_PRODUCAO` sempre que a página não for servida pelo backend. Se o
endereço do seu serviço no Render for outro, troque só essa constante.

## Opção B — serviço novo pelo `render.yaml`

Render > **New > Blueprint** > escolha o repositório. Ele pede `DATABASE_URL`,
`BREVO_API_KEY` e `EMAIL_FROM`. Atenção: o `SECRET_KEY` é gerado novo, então
quem estava logado precisa entrar de novo.

## Depois do deploy, teste nesta ordem

1. `…/saude` mostra `{"mensagem": "API do restaurante funcionando"}`.
2. `…/` abre o site e o cardápio carrega.
3. `…/painel` > entre com `admin@restaurante.com` / `admin123`.
4. Em **Usuários**, crie seu administrador com e-mail real, entre com ele e
   exclua o administrador padrão (a senha padrão não pode ser trocada pela API).

## Se o login mostrar erro

Abra o navegador em F12 > **Network**, tente entrar e clique na chamada `login`:
a coluna *Request URL* mostra para onde o site está enviando o login. Ela deve
começar com o endereço do seu serviço no Render (ou `127.0.0.1:8000` local).

## Pontos de atenção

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
- **CORS:** não é mais necessário em produção. Se quiser fechar, defina
  `CORS_ORIGINS=https://seu-endereco.onrender.com` no Environment.

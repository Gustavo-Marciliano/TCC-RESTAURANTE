# Restaurante — Frontend + Backend

Sistema de gerenciamento de restaurante desenvolvido com **Python, FastAPI, SQLAlchemy e HTML, CSS e JavaScript**.

O projeto conta com uma interface para clientes e um painel administrativo para a equipe do restaurante. O backend disponibiliza uma API REST responsável pelo gerenciamento de usuários, mesas, reservas, produtos, comandas e pedidos.

## Tecnologias utilizadas

- Python
- FastAPI
- SQLAlchemy
- SQLite
- Alembic
- Pydantic
- JWT
- HTML5
- CSS3
- JavaScript

## Como executar localmente

### Pré-requisitos

- Python 3.12 ou superior.

### 1. Clonar o repositório

```bash
git clone https://github.com/SEU-USUARIO/SEU-REPOSITORIO.git
cd TCC-RESTAURANTE
```

### 2. Criar o ambiente virtual

```bash
cd backend
python -m venv .venv
```

Ativar o ambiente virtual:

**Windows:**
```bash
.venv\Scripts\activate
```

**Linux / macOS:**
```bash
source .venv/bin/activate
```

### 3. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar as variáveis de ambiente

Crie o arquivo `.env` utilizando o `.env.example` como referência.

**Windows:**
```bash
copy .env.example .env
```

Configure principalmente a variável `SECRET_KEY`, utilizando uma chave aleatória e segura.

### 5. Iniciar a aplicação

```bash
uvicorn main:app --reload
```

Na primeira inicialização, o backend cria automaticamente as tabelas do banco SQLite, as 20 comandas e uma conta administrativa.

**Acesso administrativo padrão:**

- E-mail: `admin@restaurante.com`
- Senha: `admin123`

As credenciais podem ser personalizadas pelas variáveis `ADMIN_EMAIL` e `ADMIN_SENHA`.

Recomenda-se substituir as credenciais padrão após o primeiro acesso.

### 6. Dados de demonstração

Para adicionar mesas e produtos de exemplo ao cardápio, execute em outro terminal, dentro da pasta `backend`:

```bash
python seed_dados.py
```

O script adiciona os registros de demonstração sem excluir os dados existentes e pode ser executado mais de uma vez.

## Acessos locais

| Endereço | Descrição |
|---|---|
| http://127.0.0.1:8000 | Site dos clientes |
| http://127.0.0.1:8000/painel | Painel da equipe |
| http://127.0.0.1:8000/docs | Documentação interativa da API |
| http://127.0.0.1:8000/saude | Verificação de funcionamento da API |

## Banco de dados

O projeto utiliza **SQLite como banco de dados local**, integrado ao SQLAlchemy.

Não é necessário contratar ou configurar um serviço externo de banco de dados para executar o projeto localmente.

O comportamento da configuração é o seguinte:

- Quando `DATABASE_URL` não está definida, o sistema utiliza SQLite (`banco.db`).
- Quando `DATABASE_URL` está definida, o sistema utiliza o banco de dados indicado pela variável.

O arquivo `banco.db` é criado localmente durante a inicialização da aplicação.

Para começar com um banco vazio, encerre a aplicação e exclua o arquivo `backend/banco.db`. Na próxima inicialização, as tabelas e os registros iniciais serão criados novamente.

**Importante:** o banco local não é compartilhado automaticamente com a versão publicada no Render.

## Testes

Para executar os testes do fluxo completo da aplicação:

```bash
python teste_fluxo.py
```

O script utiliza um banco temporário, sem modificar o banco `banco.db` utilizado pela aplicação.

São verificados:

- Cadastro e autenticação.
- Reservas.
- Comandas.
- Pedidos.
- Permissões de usuários.
- Login por cookie.
- Controle de acesso.

## Estrutura do backend

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Inicialização da aplicação, rotas e entrega do frontend |
| `settings.py` | Configurações e variáveis de ambiente |
| `database.py` | Conexão com o banco, sessões e Base |
| `models.py` | Modelos e estrutura das tabelas |
| `schemas.py` | Validação dos dados de entrada e saída |
| `security.py` | Senhas, JWT e cookies |
| `dependencies.py` | Usuário autenticado, permissões e dependências |
| `constants.py` | Tipos de usuários e status |
| `bootstrap.py` | Criação inicial do administrador e das comandas |
| `*_routes.py` | Endpoints de autenticação, mesas, reservas, produtos, comandas e pedidos |
| `email_service.py` | Envio de códigos de recuperação de senha |

## Login e autenticação por cookies

O sistema utiliza autenticação JWT com cookies HttpOnly.

- `access_token`: duração de 1 hora.
- `refresh_token`: duração de 7 dias.
- Renovação automática da sessão quando o token de acesso expira.
- Logout com remoção dos cookies.

O JavaScript do frontend não consegue acessar diretamente os tokens.

### Proteção CSRF

As requisições que modificam dados e utilizam cookies precisam enviar o cabeçalho `X-Requested-With: fetch`, implementado no `api.js`.

Requisições utilizando `Authorization: Bearer`, como as realizadas pela documentação `/docs`, não precisam desse cabeçalho.

### Aviso de cookies e LGPD

O arquivo `frontend/cookies.js` apresenta o aviso de cookies com as opções de aceitar ou recusar.

A escolha do usuário é armazenada no `localStorage`, enquanto os cookies essenciais de autenticação continuam funcionando.

## Regras de negócio

- O cadastro público cria sempre um usuário do tipo cliente.
- Somente o administrador pode criar funcionários e outros administradores.
- O usuário passa a ser considerado cliente formal na primeira reserva, quando informa o telefone.
- A disponibilidade das mesas é calculada considerando o intervalo de duração das reservas.
- A comanda aberta é sempre a de menor número disponível.
- Uma comanda só pode ser fechada quando não existem pedidos pendentes ou em preparo.
- Os pedidos seguem o fluxo: `pendente → em preparo → concluído`.
- Pedidos podem ser cancelados enquanto estiverem pendentes ou em preparo.
- Os itens só podem ser alterados enquanto o pedido estiver pendente.
- Pedidos cancelados não entram no total da comanda.
- A exclusão de usuários, pedidos, reservas, mesas e produtos é exclusiva do administrador.

## Demonstração online

O projeto possui uma versão publicada no Render, disponibilizando o frontend e o backend em um único endereço.

**A versão online está atualmente sem conexão com um banco de dados de produção.**

Por esse motivo, funcionalidades que dependem de dados persistidos, como login, carregamento do cardápio, reservas, comandas e pedidos, não estão disponíveis na demonstração online.

Para testar o sistema completo, incluindo cadastro, autenticação e gerenciamento de pedidos, recomenda-se executar o projeto localmente seguindo as instruções deste README.

### Endpoints da versão online

| Endereço | Descrição |
|---|---|
| `/` | Interface dos clientes |
| `/painel` | Painel administrativo |
| `/docs` | Documentação da API |
| `/saude` | Verificação de funcionamento da API |

## Segurança e configurações

- Nunca envie arquivos `.env` para o GitHub.
- Utilize chaves secretas próprias.
- Não compartilhe credenciais administrativas.
- O arquivo `banco.db` é destinado ao uso local e não deve ser versionado.
- Para utilizar a aplicação em produção com persistência, é necessário configurar um banco de dados hospedado ou armazenamento persistente adequado.

---

**Projeto desenvolvido como Trabalho de Conclusão de Curso (TCC) — Desenvolvimento de Sistemas.**

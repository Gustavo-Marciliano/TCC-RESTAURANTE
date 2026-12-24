# Restaurante — Frontend + Backend

Sistema de gerenciamento de restaurante desenvolvido com **Python, FastAPI, SQLAlchemy e HTML, CSS e JavaScript**.

O projeto possui uma interface para clientes e um painel administrativo para a equipe do restaurante. O backend disponibiliza uma API REST responsável pelo gerenciamento de usuários, mesas, reservas, produtos, comandas e pedidos.

Atualmente, o projeto utiliza **SQLite como banco de dados local**, sem depender de um serviço externo de banco de dados.

## Tecnologias utilizadas

- **Python** — linguagem principal do backend.
- **FastAPI** — construção da API REST.
- **SQLAlchemy** — ORM e gerenciamento do banco de dados.
- **SQLite** — armazenamento local dos dados.
- **Alembic** — gerenciamento de migrações.
- **Pydantic** — validação de dados.
- **JWT** — autenticação e gerenciamento de sessões.
- **HTML, CSS e JavaScript** — desenvolvimento do frontend.

## Funcionalidades

### Área do cliente
- Cadastro e autenticação de usuários.
- Visualização do cardápio.
- Consulta de disponibilidade de mesas.
- Realização e gerenciamento de reservas.
- Abertura de comandas.
- Realização e acompanhamento de pedidos.
- Consulta de informações da conta.
- Recuperação de senha por e-mail.

### Painel administrativo
- Gerenciamento de usuários e permissões.
- Cadastro e gerenciamento de mesas.
- Gerenciamento de produtos e cardápio.
- Controle de reservas.
- Gerenciamento de comandas.
- Acompanhamento e atualização de pedidos.
- Controle de acesso por tipo de usuário.

## Como executar o projeto

### 1. Pré-requisitos

- Python 3.12 ou superior.
- Git (opcional, para clonar o repositório).

### 2. Clonar o repositório

```bash
git clone https://github.com/SEU-USUARIO/SEU-REPOSITORIO.git
cd TCC-RESTAURANTE
```

### 3. Criar ambiente virtual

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

### 4. Instalar dependências

```bash
pip install -r requirements.txt
```

### 5. Configurar variáveis de ambiente

Crie seu arquivo `.env` utilizando o `.env.example` como referência.

```bash
copy .env.example .env
```

Configure principalmente a variável `SECRET_KEY`, utilizando uma chave aleatória e segura.

Para gerar uma chave:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

O banco SQLite será criado automaticamente como `banco.db` quando a aplicação for iniciada, caso não exista uma configuração de banco externo.

### 6. Iniciar a aplicação

Ainda dentro da pasta `backend`:

```bash
uvicorn main:app --reload
```

A aplicação estará disponível em:

| Endereço | Descrição |
|---|---|
| http://127.0.0.1:8000 | Site dos clientes |
| http://127.0.0.1:8000/painel | Painel da equipe |
| http://127.0.0.1:8000/docs | Documentação interativa da API |
| http://127.0.0.1:8000/saude | Verificação de funcionamento da API |

## Banco de dados

O projeto utiliza SQLite localmente, dispensando a instalação ou contratação de um serviço externo de banco de dados.

Na primeira inicialização, o sistema:

- Cria automaticamente as tabelas necessárias.
- Cria uma conta administrativa, caso ainda não exista.
- Cria 20 comandas, caso não existam comandas cadastradas.

**Acesso administrativo padrão:**

| Campo | Valor |
|---|---|
| E-mail | admin@restaurante.com |
| Senha | admin123 |

Recomenda-se alterar as credenciais padrão e configurar `ADMIN_EMAIL` e `ADMIN_SENHA` no `.env`.

### Dados de demonstração

Para adicionar mesas e produtos de exemplo ao cardápio:

```bash
python seed_dados.py
```

O script adiciona somente os registros que ainda não existem, sem excluir os dados cadastrados.

**Observação:** o arquivo `banco.db` é criado localmente e não deve ser enviado ao GitHub.

## Testes

O projeto possui um script para testar o fluxo completo da aplicação.

Dentro da pasta `backend`, execute:

```bash
python teste_fluxo.py
```

O teste utiliza um banco SQLite temporário, sem modificar o banco de dados utilizado pela aplicação.

São verificados:

- Cadastro e autenticação.
- Permissões de usuários.
- Reservas.
- Comandas.
- Pedidos e atualização de status.
- Cancelamento de pedidos.
- Recuperação de senha.
- Autenticação por cookies.
- Controle de acesso e proteção CSRF.

## Autenticação e segurança

O sistema utiliza autenticação baseada em JWT e cookies HttpOnly.

- `access_token`: duração de 1 hora.
- `refresh_token`: duração de 7 dias.
- Renovação automática da sessão quando o token de acesso expira.
- Logout com invalidação dos cookies.
- Proteção CSRF para operações que modificam dados.
- Senhas armazenadas utilizando hash.
- Controle de permissões conforme o tipo de usuário.

O frontend não possui acesso direto aos tokens, que são armazenados em cookies protegidos.

## Estrutura do projeto

```text
TCC-RESTAURANTE/
│
├── backend/
│   ├── alembic/
│   │   └── versions/
│   │
│   ├── main.py
│   ├── settings.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── security.py
│   ├── dependencies.py
│   ├── constants.py
│   ├── bootstrap.py
│   │
│   ├── auth_routes.py
│   ├── mesas_routes.py
│   ├── reservas_routes.py
│   ├── produtos_routes.py
│   ├── comandas_routes.py
│   ├── order_routes.py
│   │
│   ├── email_service.py
│   ├── seed_dados.py
│   ├── teste_fluxo.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── index.html
│   ├── cardapio.html
│   ├── login.html
│   ├── cadastro.html
│   ├── painel.html
│   ├── pedidos.html
│   ├── reservas.html
│   ├── conta.html
│   ├── api.js
│   ├── painel.js
│   └── [arquivos CSS, JS e imagens]
│
├── render.yaml
├── .gitignore
└── README.md
```

## Hospedagem

O projeto possui configuração para publicação no Render por meio do arquivo `render.yaml`.

O backend também disponibiliza os arquivos do frontend, permitindo que a API e o site sejam servidos pelo mesmo endereço.

**Importante sobre o banco de dados:** a configuração atual utiliza SQLite local quando não existe uma `DATABASE_URL`. Entretanto, o armazenamento padrão de instâncias gratuitas do Render não garante persistência dos arquivos. Isso significa que os dados cadastrados podem ser perdidos após reinicializações ou novos deploys.

Para manter os dados permanentemente em produção, é necessário configurar um armazenamento persistente ou utilizar um serviço de banco de dados com persistência.

## Observações

- Nunca envie arquivos `.env` para o GitHub.
- Não compartilhe chaves secretas ou credenciais de serviços externos.
- O arquivo `banco.db` é destinado ao uso local.
- Alterações na estrutura das tabelas devem ser gerenciadas pelas migrações do Alembic.
- A documentação `/docs` permite testar os endpoints diretamente pelo navegador.

---

**Projeto desenvolvido como Trabalho de Conclusão de Curso (TCC) — Desenvolvimento de Sistemas.**

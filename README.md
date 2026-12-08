# Episteme — Serviço de Identidade

Microsserviço responsável pelo cadastro e gestão de usuários, validação de credenciais, foto de perfil e emissão de tokens JWT consumidos por todo o ecossistema **Episteme**. É o único serviço que armazena senhas.

## Stack

- **Python** `>= 3.12`
- **FastAPI** + **Pydantic / pydantic-settings**
- **SQLAlchemy** + **Alembic**
- **PostgreSQL** (`psycopg[binary]`) — compatível com SQLite em testes
- **PyJWT** + **pwdlib (Argon2)**
- **Poetry** (gerenciamento de dependências e ambiente virtual)
- **Pytest**, **Ruff** e **Typos** (testes e qualidade)

## Relações com outros serviços

- **Episteme-Turma** (`:9001`), **Episteme-Academico** (`:9002`) e **Episteme-Comunicacao** (`:9003`) validam os tokens JWT emitidos por este serviço usando a mesma `SECRET_KEY` e o mesmo `ALGORITHM`.
- Os tokens carregam `sub` (e-mail), `id` (UUID do usuário) e `e_admin`, usados para autorização nos demais serviços.
- As rotas `/internos/*` atendem comunicação serviço-a-serviço autenticada por token de serviço (ex.: resolução de usuário por ID ou matrícula pelo `Episteme-Turma`).

## Pré-requisitos e instalação

- Python `>= 3.12`
- Poetry instalado
- Banco PostgreSQL acessível (ou SQLite para desenvolvimento rápido)

```bash
poetry install
```

## Variáveis de ambiente

Crie um arquivo `.env` na raiz do repositório (não versionado; já consta no `.gitignore`) com base nas configurações de `identidade/settings.py`:

| Variável | Obrigatória | Descrição |
|---|---|---|
| `DATABASE_URL` | Sim | String de conexão SQLAlchemy (ex.: `postgresql+psycopg://usuario:senha@localhost:5432/episteme`). |
| `DATABASE_SCHEMA` | Não | Schema opcional no PostgreSQL (padrão vazio). |
| `SECRET_KEY` | Sim | Chave secreta para assinatura de JWT. Deve ser idêntica em todos os serviços Episteme. |
| `ALGORITHM` | Sim | Algoritmo JWT (ex.: `HS256`). |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Sim | Tempo de expiração do token de acesso, em minutos. |
| `CORS_ORIGINS` | Não | Origens permitidas separadas por vírgula (padrão: `http://localhost:5173`). |

## Migrações e carga inicial

As migrações Alembic ficam em `migrations/versions`.

```bash
# Aplicar migrações pendentes
poetry run alembic upgrade head

# Gerar nova migração após alterar modelos
poetry run alembic revision --autogenerate -m "descrição da mudança"

# Popular dados iniciais de desenvolvimento (opcional)
poetry run python -m identidade.seed
```

## Execução local

Porta padrão do serviço no ecossistema Episteme: **`9000`**.

```bash
poetry run fastapi dev identidade/app.py --port 9000
```

- Health check: `GET http://127.0.0.1:9000/`
- Documentação interativa (Swagger / OpenAPI): `http://127.0.0.1:9000/docs`

## Regras de cadastro e segurança

- Senha com mínimo de 8 caracteres, armazenada como hash Argon2 (`pwdlib`).
- CPF validado pelos dígitos verificadores e persistido no formato `xxx.xxx.xxx-xx`.
- Telefone normalizado para `+55DDNNNNNNNNN` (aceita máscara e DDI).
- E-mail único e normalizado.
- O cadastro público (`POST /usuarios/`) cria sempre um usuário comum (`e_admin=false`).
- Upload de foto aceita `image/jpeg`, `image/png` e `image/webp` com até 2 MB e validação de assinatura binária.

## Rotas principais

Regras de acesso: **Público** (sem token), **Autenticado** (JWT válido), **Dono ou Admin** (próprio usuário ou `e_admin=true`), **Admin** (`e_admin=true`) e **Serviço** (JWT interno de serviço).

| Método | Rota | Acesso | Descrição |
|---|---|---|---|
| `GET` | `/` | Público | Verificação de disponibilidade (`{"mensagem": "OK"}`). |
| `POST` | `/auth/token` | Público | Autentica por e-mail/matrícula e senha e retorna token JWT. |
| `POST` | `/usuarios/` | Público | Cadastra novo usuário comum. |
| `GET` | `/usuarios/{usuario_id}` | Dono ou Admin | Consulta dados públicos do usuário. |
| `PUT` | `/usuarios/{usuario_id}` | Dono ou Admin | Atualiza dados do usuário (apenas admin altera `e_admin` e `matricula`). |
| `DELETE` | `/usuarios/{usuario_id}` | Admin | Remove usuário. |
| `PUT` | `/usuarios/{usuario_id}/foto` | Dono ou Admin | Envia ou substitui foto de perfil (até 2 MB). |
| `GET` | `/usuarios/{usuario_id}/foto` | Autenticado | Retorna a foto de perfil do usuário. |
| `DELETE` | `/usuarios/{usuario_id}/foto` | Dono ou Admin | Remove a foto de perfil. |
| `GET` | `/internos/usuarios/{usuario_id}` | Serviço | Consulta interna de usuário por UUID. |
| `GET` | `/internos/usuarios/por-matricula/{matricula}` | Serviço | Consulta interna de usuário por matrícula. |
| `PUT` | `/internos/usuarios/{usuario_id}/matricula` | Serviço (`turma`) | Define a matrícula de um usuário. |

## Testes e qualidade

```bash
poetry run pytest
poetry run ruff check
```

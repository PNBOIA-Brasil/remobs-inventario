# REMOBS Inventário Backend

API FastAPI do sistema REMOBS Inventário.

## Execução local

```bash
uvicorn app.main:app --reload --app-dir backend
```

## Container

Build local a partir da raiz do repositório:

```bash
docker build -t remobs-inventario-backend:local -f backend/Dockerfile backend
docker run --rm -p 8000:8000 --env-file backend/.env remobs-inventario-backend:local
```

## Variáveis principais

- `REMOBS_DATABASE_URL`
- `REMOBS_DATABASE_SSL`
- `REMOBS_JWT_SECRET` (obrigatória fora de `dev`/`test`; nesses ambientes, sem ela, é gerada aleatória a cada início)
- `REMOBS_JWT_ISSUER`
- `REMOBS_JWT_AUDIENCE`
- `REMOBS_CORS_ORIGINS`
- `REMOBS_PNBOIA_TOKEN` e `REMOBS_PNBOIA_BASE_URL` (sem valor padrão; sem elas a prévia de plataformas responde 503 `pnboia_not_configured`)

Em produção, `REMOBS_DATABASE_URL` deve apontar para o banco PostgreSQL dedicado do inventário no RDS existente. Use `REMOBS_DATABASE_SSL=require` quando o RDS exigir conexão criptografada. Não defina `REMOBS_DATABASE_SCHEMA` em produção.

Em `dev`/`test`, sem `REMOBS_JWT_SECRET`, a chave é aleatória a cada partida e por isso nenhum token emitido pelo serviço de usuários é aceito (defina a variável para testar com login real).

## Registrar nova revisão da definição de tarefa

`scripts/register_inventory_task_definition.py --profile PERFIL --image REPO:ETIQUETA` copia a revisão de origem e troca só a imagem (etiqueta fixa ou `@sha256:`; `latest` é recusada). Sem `--task-role-arn`, o papel da origem é mantido. Opções repetíveis:

- `--set NOME=VALOR` acrescenta ou altera uma variável de ambiente; nomes sensíveis (segredo, token, senha, chave, credencial, URL de banco, DSN) são recusados.
- `--secret-from NOME=REFERENCIA` põe `NOME` em `secrets` (ARN `arn:aws:secretsmanager:`/`arn:aws:ssm:` ou caminho `/...`) e o tira de `environment`.

```bash
python scripts/register_inventory_task_definition.py --profile PERFIL --image REPO:ETIQUETA \
  --set REMOBS_PNBOIA_BASE_URL=https://exemplo.invalid \
  --secret-from REMOBS_PNBOIA_TOKEN=/exemplo/parametro
```

Migrações no RDS devem ser executadas somente após confirmação explícita.

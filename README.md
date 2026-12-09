# Triagem do Síndico

Ferramenta para síndicos profissionais com muitos condomínios. Cada ocorrência que chega é classificada com prioridade, categoria, responsável sugerido e motivo. O síndico confirma só o que é urgente, aprova o resto em lote e toda decisão fica registrada.

Projeto da Squad 03 no bootcamp.

## Stack

| Camada | Tecnologia |
|---|---|
| Front | React + TypeScript (TanStack Start e Vite), interfaces criadas com o Lovable |
| Back | Python (FastAPI) |
| Banco | PostgreSQL. Neon em staging e produção, Postgres local com Docker no desenvolvimento |
| Hospedagem | A definir |

## Estrutura do repositório

| Pasta ou arquivo | O que é |
|---|---|
| `frontend/condo-incident-compass/` | Front oficial |
| `prototype/prototipo v.1/` | Protótipo navegável, só de referência |
| `backend/lib/` | Funções do servidor. Por enquanto são versões de teste |
| `CONTRATOS.md` | Contrato de cada função: entrada, saída e erros |
| `docker-compose.yml` e `database/` | Postgres local com Docker e migrations (Alembic) |
| `docs/guia-desenvolvimento.md` | Passo a passo para configurar o ambiente local e integrar as partes |
| `docs/banco-de-dados/` | Documentação técnica, modelagem e guia do banco |
| `scripts/` | Automação de seeds e testes do banco |
| `tests/` | Testes automatizados de migration, seed e persistência |
| `pyproject.toml` | Comandos de desenvolvimento com Taskipy |


## Como começar

```bash
git clone git@github.com:afreis-dev/triagem-condominial.git
cd triagem-condominial
git checkout develop
```

### Front

Precisa de Node.js 20 ou mais novo.

```bash
cd frontend/condo-incident-compass
npm install
npm run dev
```

O front abre em `http://localhost:8080`. As rotas são `/c/aurora` (formulário do condomínio), `/fila` e `/ocorrencia/1`.

Outros comandos: `npm run test` roda os testes, `npm run lint` confere o código e `npm run build` gera a versão de produção. Quem usa Bun pode trocar `npm install` por `bun install` e `npm run` por `bun run`.

### Back

Precisa de Python 3.12 ou mais novo. As funções de `backend/lib/` rodam sem banco. Para testar uma delas:

```bash
cd backend
python -c "from lib.classificar import classificar; print(classificar('cheiro de gás no bloco B'))"
```

Para subir o banco local com Docker, o servidor FastAPI e as migrations, siga o `docs/guia-desenvolvimento.md`.

As configurações de ambiente ficam no `.env` da raiz do projeto.

A variável `APP_ENV` define o ambiente utilizado:
- `development`: utiliza `DATABASE_URL_DEV` (PostgreSQL local).
- `production`: utiliza `DATABASE_URL_PROD` (PostgreSQL remoto).

O backend e o Alembic compartilham essa configuração. O `.env` nunca deve ser enviado ao repositório.

## Como trabalhamos

- `main`: só versões aprovadas.
- `develop`: branch de integração, onde o time trabalha.
- Ninguém envia alteração direto para a `main` nem para a `develop`. Tudo entra por pull request.
- Commits no formato `tipo: o que mudou (SQU-00)`, com `feat`, `fix`, `docs` ou `chore`.

### Banco de dados

O PostgreSQL é executado localmente via Docker Compose, com migrations gerenciadas pelo Alembic.

Após configurar o `.env`, ativar o ambiente virtual e instalar as dependências de desenvolvimento:

```bash
python -m pip install -r backend/requirements-dev.txt
task db-up
```

Aguarde o PostgreSQL ficar saudável e execute:

```bash
task db-migrate
task db-seed
```

Para executar os testes automatizados:

```bash
task db-test
```

Esse comando cria, migra, testa e remove um banco temporário; não altera `triagem_db_dev`. Para os testes de `backend/lib`, configure `TEST_DATABASE_URL` no `.env` apontando para `triagem_db_test`. Eles criam e removem um schema isolado nesse banco para cada caso, e as conexões abertas pelo código testado também usam esse banco.

Consulte o [Guia do banco de dados](./docs/banco-de-dados/README.md) para obter as instruções completas, a lista de comandos e a documentação da modelagem.

### Aviso automático ao responsável (H23)

Com a Evolution conectada e as migrations aplicadas, deixe rodando em outro terminal, na raiz do projeto:

```bash
python backend/enviar_notificacoes.py
```

O processo usa as mesmas variáveis `EVOLUTION_*` do envio e manda pelo WhatsApp os avisos das ocorrências que o síndico delegou ou aprovou em lote. Sem ele rodando, os avisos ficam pendentes e nada sai. Antes de ligar, confira os celulares da tabela `responsaveis`: os números dos dados de exemplo podem ser de pessoas reais.

O mesmo processo envia os alertas de ocorrências classificadas como urgentes ao celular do síndico. Em desenvolvimento, `APP_URL=http://localhost:8080` permite copiar o endereço da mensagem e abrir a ocorrência no navegador do mesmo computador; o WhatsApp pode não torná-lo clicável. Na hospedagem, configure `APP_URL` com o endereço público HTTPS do frontend para que o link seja clicável e acessível. Sem `APP_URL`, o alerta é registrado como falha.

### Evolution API local (H20)

No `.env` da raiz, defina `EVOLUTION_DB_PASSWORD` (alfanumérica) e `EVOLUTION_API_KEY` com valores próprios. O arquivo `.env` é ignorado pelo Git. A porta padrão da Evolution é `8081` para não conflitar com o frontend em `8080`.

```bash
docker compose -f docker-compose.yml -f docker-compose.evolution.yml up -d evolution-api
docker compose -f docker-compose.yml -f docker-compose.evolution.yml ps
docker compose -f docker-compose.yml -f docker-compose.evolution.yml logs -f evolution-api
```

Acesse `http://localhost:8081/manager`, informe a chave de API e crie uma instância usando **um número exclusivo do projeto**. Conecte o WhatsApp desse número pelo QR Code exibido no gerenciador. Após reiniciar o Docker ou o computador, use novamente o comando `up -d evolution-api` e confira a conexão no gerenciador; se a sessão tiver sido desconectada, gere outro QR Code. Os dados da Evolution ficam em volumes próprios e sobrevivem a `docker compose down` sem `-v`.

Para a integração com o FastAPI rodando no computador, a Evolution pode alcançá-lo em `http://host.docker.internal:8000` (inicie o Uvicorn com `--host 0.0.0.0`). O Redis e o PostgreSQL da Evolution não publicam portas no host. Para parar somente os serviços novos, execute `docker compose -f docker-compose.yml -f docker-compose.evolution.yml stop evolution-api evolution-redis evolution-postgres`.

O webhook da SQU-118 exige `WHATSAPP_WEBHOOK_SECRET` no `.env`. Na configuração do webhook **da instância** na Evolution, use a URL `http://host.docker.internal:8000/integracoes/whatsapp/webhook`, ative apenas `MESSAGES_UPSERT` e envie o mesmo segredo no cabeçalho `X-Webhook-Secret`. Webhooks sem esse cabeçalho são rejeitados. Após aplicar a migration da SQU-119, mensagens válidas são gravadas como pendentes; reentregas da mesma mensagem não criam outro registro.

Para o envio pelo backend, configure também `EVOLUTION_API_URL` (ex.: `http://localhost:8081`), `EVOLUTION_INSTANCE` (nome exato criado no manager) e `EVOLUTION_TIMEOUT` (segundos) no `.env` da raiz. A chave é a mesma `EVOLUTION_API_KEY` usada no Docker. Os valores fictícios do `.env.example` devem ser substituídos no `.env` local.

#### Validar o fluxo real (H20)

Execute os comandos abaixo em PowerShell, na raiz do projeto. Use apenas o número de WhatsApp do projeto e outro número de teste autorizado.

1. Inicie os serviços com o comando `docker compose -f docker-compose.yml -f docker-compose.evolution.yml up -d evolution-api` e aplique as migrations com `.\.venv\Scripts\python.exe -m alembic upgrade head`. Em outro terminal, inicie o FastAPI com `.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 0.0.0.0 --port 8000`. Confirme no manager que a instância está conectada e que o webhook usa a URL, o evento e o cabeçalho descritos acima.
2. Envie uma mensagem de texto **do número de teste para o número do projeto**. O terminal do FastAPI deve registrar `POST /integracoes/whatsapp/webhook` com HTTP 200. Consulte as últimas mensagens com o comando abaixo; a nova linha deve ter status `pendente`.

   ```powershell
   .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'backend'); from lib.conexao import conectar; c=conectar(); q=c.cursor(); q.execute('SELECT instancia,mensagem_id,whatsapp_id,texto,status FROM mensagens_whatsapp ORDER BY id DESC LIMIT 5'); print(q.fetchall()); c.close()"
   ```

3. Reenvie o mesmo evento ao webhook. Use `instancia`, `mensagem_id`, `whatsapp_id` e `texto` da linha consultada acima para substituir `INSTANCIA`, `ID_DA_MENSAGEM`, `NUMERO` e `TEXTO_ORIGINAL`. Carregue o segredo do `.env` na variável `$segredo`, sem digitá-lo no histórico do terminal:

   ```powershell
   $segredo = .\.venv\Scripts\python.exe -c "from dotenv import dotenv_values; print(dotenv_values('.env')['WHATSAPP_WEBHOOK_SECRET'])"
   $evento = @{event='messages.upsert'; instance='INSTANCIA'; data=@{key=@{id='ID_DA_MENSAGEM'; remoteJid='NUMERO@s.whatsapp.net'; fromMe=$false}; message=@{conversation='TEXTO_ORIGINAL'}}} | ConvertTo-Json -Depth 5 -Compress; Invoke-RestMethod -Uri 'http://127.0.0.1:8000/integracoes/whatsapp/webhook' -Method Post -ContentType 'application/json' -Headers @{'X-Webhook-Secret'=$segredo} -Body $evento
   ```

   A resposta deve conter `ok: true` e `nova: false`. Confirme que continua existindo uma única linha para essa combinação:

   ```powershell
   .\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'backend'); from lib.conexao import conectar; c=conectar(); q=c.cursor(); q.execute('SELECT count(*) FROM mensagens_whatsapp WHERE instancia=%s AND mensagem_id=%s',('INSTANCIA','ID_DA_MENSAGEM')); print(q.fetchone()[0]); c.close()"
   ```
4. Para solicitar uma resposta **pelo código do backend**, substitua `NUMERO_DE_TESTE` pelo número completo com DDI e DDD, apenas dígitos, e execute:

   ```powershell
   .\.venv\Scripts\python.exe -c "import sys; from dotenv import load_dotenv; load_dotenv('.env'); sys.path.insert(0,'backend'); from lib.whatsapp import enviar_mensagem_whatsapp; print(enviar_mensagem_whatsapp({'destinatario':'NUMERO_DE_TESTE','texto':'Teste H20: resposta do backend'}))"
   ```

   `status: aceita_pelo_provedor` com `mensagemId` confirma somente que a Evolution aceitou o envio. Confirme no aparelho destinatário que a mensagem chegou; o retorno da função não comprova entrega ou leitura.
5. Para diagnosticar falhas, confira o terminal do FastAPI e execute `docker compose -f docker-compose.yml -f docker-compose.evolution.yml logs --tail 50 evolution-api`. Uma falha de comunicação ou erro HTTP no envio retorna `ok: false` sem expor a chave; confirme o estado da instância no manager antes de repetir. O formulário web do condomínio deve continuar funcionando; ele não depende do WhatsApp para criar ocorrências.

Ao registrar evidências no Linear ou no PR, oculte números de telefone, IDs de mensagem e segredos.

## Da tarefa ao pull request

1. Atribua a tarefa a você no Linear e mova para "In Progress".
2. Crie uma branch a partir da `develop`, com nome como `feature/formulario` ou `docs/readme`: `git checkout develop`, `git pull` e `git checkout -b feature/minha-tarefa`.
3. Desenvolva e suba a branch no GitHub: `git push -u origin feature/minha-tarefa`.
4. Abra o pull request para a `develop`: `gh pr create --base develop`, ou pelo botão do GitHub. Escreva o que mudou e coloque o código da issue do Linear.
5. Mova a tarefa para "In Review" no Linear.

## Revisão e merge

A revisão dos pull requests e o merge na `develop` ficam só com os mentores do bootcamp. Quem abre o pull request não dá merge. Depois que um mentor mergear, atualize sua branch com `git pull origin develop`.

## Contratos

As funções do servidor seguem o `CONTRATOS.md`. Se o contrato mudar, o arquivo muda no mesmo pull request.

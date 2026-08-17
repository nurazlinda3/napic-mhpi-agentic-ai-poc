# Local environment (M1)

This PoC runs entirely locally: Ollama (native), n8n and Dify (Docker), no live NAPIC connection,
no cloud services. See `../CLAUDE.md` and `../Project_Context.md` for why.

## 1. Ollama (native Windows install, not containerized)

Dify's Docker containers need to reach Ollama on the host, which is simplest when Ollama runs
natively rather than in its own container.

```
ollama pull llama3.2:3b
ollama run llama3.2:3b "reply with just: ok"
```

From inside a Docker container, the host is reachable at `host.docker.internal:11434`
(Ollama's default port).

## 2. n8n (Docker, this repo's compose file)

```
docker compose -f infra/docker-compose.yml up -d
```

n8n UI: http://localhost:5678. The repo's `data/` folder is mounted read-only into the container
at `/data`, so n8n's "Read/Write Files from Disk" node can read files like
`/data/raw/2026_Jadual-IHRM-Q1-2026P.xlsx` directly.

## 3. Dify (Docker, official compose — not hand-rolled here)

Dify's self-hosted stack (API, worker, web, Postgres, Redis, vector store, nginx, sandbox) is
non-trivial and actively maintained upstream, so use their official compose rather than a
hand-written one that will drift out of date. Cloned outside this repo (and outside OneDrive
sync, to avoid it trying to sync Docker volumes / a large git checkout):

```
git clone --branch 1.16.1 --depth 1 https://github.com/langgenius/dify.git C:/dev/dify
cd /c/dev/dify/docker
cp .env.example .env
docker compose up -d
```

`1.16.1` was the latest stable (non-beta/non-rc) tag as of 2026-08-16 — check
https://github.com/langgenius/dify/releases before re-cloning if this setup is redone later, and
update this note if a newer stable version is used. Dify UI: http://localhost/ (nginx's default
port per this compose file).

Once the Dify UI is up:
1. Create a workflow app named e.g. `IHRM Report Narrative Generator`.
2. Add a **Model Provider** for Ollama, pointing at `http://host.docker.internal:11434`, model
   `llama3.2:3b`.
3. Build the workflow per `../workflows/dify/README.md` (M4).
4. Copy the app's API key into a local `.env` (gitignored) — never commit it into this repo. A
   previous demo's key was accidentally left in plaintext in a project docx outside this repo;
   treat that key as burned and do not reuse it.

## Verification checklist for M1

- [ ] `ollama run llama3.2:3b "..."` returns a response
- [ ] `docker compose -f infra/docker-compose.yml ps` shows `napic-n8n` running, UI loads at
      `localhost:5678`
- [ ] Dify UI loads and a blank workflow app can be created
- [ ] From the Dify UI, the Ollama model provider test-connects successfully

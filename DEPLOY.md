# Deploying Disha (Render)

Disha ships as a **single container**: FastAPI serves both the API (`/api/*`)
and the built React SPA (`/`, `/rep`). One public URL, no CORS or proxy setup.
All data artifacts (raw CSVs, processed parquets, 33 cached weather JSONs) are
committed, so the image runs **fully offline** — no build-time pipeline, no
outbound calls.

Files that make this work:
- `Dockerfile.deploy` — stage 1 builds the frontend (`npm run build`), stage 2
  runs `uvicorn disha.api.server:root` serving everything.
- `disha/api/server.py` — mounts the existing API under `/api` and serves the
  SPA with index.html fallback.
- `render.yaml` — Render Blueprint (runtime=docker, health check `/api/health`).

---

## Option A — Render Blueprint (recommended, ~5 min)

1. Push this repo to GitHub (see "Pre-deploy" below).
2. Go to <https://dashboard.render.com> → **New +** → **Blueprint**.
3. Connect the repo. Render auto-detects `render.yaml` and proposes a `disha`
   web service (Docker, free plan).
4. Click **Apply**. First build takes ~5–8 min (installs econml/ortools/etc.).
5. When live, open the service URL:
   - `https://<your-app>.onrender.com/` — manager dashboard
   - `https://<your-app>.onrender.com/rep` — rep mobile app
   - `https://<your-app>.onrender.com/api/docs` — FastAPI auto-docs
   - `https://<your-app>.onrender.com/api/health` — health check

> **Free-tier note:** the service sleeps after ~15 min idle and cold-starts in
> ~30–60 s on the next hit. Fine for a demo; for a live judging session, open
> the URL a minute before you present so it's warm. Upgrade to a paid instance
> to keep it always-on.

## Option B — Render dashboard, no Blueprint

**New +** → **Web Service** → connect repo → set:
- Runtime: **Docker**
- Dockerfile path: `./Dockerfile.deploy`
- Health check path: `/api/health`
- Plan: Free

Render injects `$PORT`; the container already binds to it.

---

## Pre-deploy checklist

```bash
# 1. Tests green from a clean state
make test                      # or: python -m pytest -q

# 2. Build the image locally and smoke-test it (optional but recommended)
docker build -f Dockerfile.deploy -t disha .
docker run -p 8000:8000 disha
#   → open http://localhost:8000/         (dashboard renders)
#   → open http://localhost:8000/rep      (rep app renders)
#   → curl http://localhost:8000/api/health   →  {"status":"ok",...}

# 3. Commit + push (artifacts in data/ are tracked and ship with the image)
git add -A && git commit -m "Production deploy config (Render single-container)"
git push origin main
```

---

## How the routing works (for reviewers)

| Request | Served by |
|---|---|
| `/api/health`, `/api/qini`, `/api/plan/{id}`, … | the existing `disha.api.main` app, mounted at `/api` (the mount strips the prefix, so these hit the unchanged `/health`, `/qini`, … routes) |
| `/assets/*` | hashed JS/CSS from the Vite build |
| `/`, `/rep`, `/rep/REP_0100`, any other path | `index.html` (SPA client-side routing) |

The frontend's API client already uses `BASE="/api"`, so the same code path
works in local dev (Vite proxy strips `/api`) and in production (the mount
strips `/api`) — no frontend changes needed for deployment.

---

## Other platforms

`Dockerfile.deploy` is platform-neutral. The same image runs on:
- **Fly.io** — `fly launch` (detects the Dockerfile), then `fly deploy`.
- **Railway** — New Project → Deploy from repo → it builds the Dockerfile.
- **Hugging Face Spaces** — Docker Space; change `EXPOSE`/`$PORT` to `7860`.

Only Render is wired with a one-click Blueprint (`render.yaml`).

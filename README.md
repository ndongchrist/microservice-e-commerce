# E-Commerce Microservices (Django REST Framework)

A teaching-focused MVP of an e-commerce backend built as independent
microservices. A user can register → browse a catalog → fill a cart → place an
order → "pay" → and receive confirmation, with the work split across services
that talk over REST (synchronous) and RabbitMQ (asynchronous events).

> **Status:** MVP complete. Register → browse → cart → checkout → paid →
> (async) confirmed works end-to-end through the gateway, with an intentional
> payment-decline path. See the [build roadmap](#build-roadmap).

## Stack

Python 3.12 · Django 5 · Django REST Framework · PostgreSQL (one per service) ·
Redis · RabbitMQ · Celery · SimpleJWT · drf-spectacular · gunicorn · Docker
Compose · pytest · ruff.

## Architecture at a glance

Database-per-service: each service owns its data and exposes a REST API; **no
service touches another's database**. The **gateway** is the only service with a
published port — everything else is reachable only on the internal Docker
network. Full diagram and service table: [`docs/architecture.md`](docs/architecture.md).

### Trust boundary (read this)

The gateway validates each request's JWT and forwards the verified user identity
to downstream services via an internal `X-User-Id` header. Downstream services
**trust that header** because they are not publicly reachable — only the gateway
is. This is the simplest *correct* approach for an MVP. In production you would
additionally secure service-to-service traffic (mTLS or signed internal tokens)
so a foothold inside the network can't spoof identity. See
[production hardening](#what-wed-do-differently-in-production).

## Gateway variants

Two interchangeable gateways front the same services, so the tutorial can
contrast **building it to understand it** vs. **using the production tool**:

- **Django/DRF gateway** (`gateway/`) — hand-written proxy + JWT + header
  forwarding + throttling. The default; runs on **:8000**.
- **Kong** (`kong/`, `docker-compose.kong.yml`) — the same behaviour as
  declarative config + plugins. `make kong-up` runs it alongside Django on
  **:8080**. See [`kong/README.md`](kong/README.md).

## Quick start

Requires Docker + Docker Compose v2/v5.

```bash
make init     # create .env files from the committed .env.example templates
make up       # build + start the whole stack (detached)
make ps       # watch containers become "healthy"
make health   # curl the gateway: http://localhost:8000/health/
```

The gateway is the only thing published to your host, on **http://localhost:8000**.
RabbitMQ's management UI is at **http://localhost:15672** (guest/guest) for the demo.

**API docs (Swagger UI).** In dev, each service publishes its own port so you can
open its fully-styled, self-hosted Swagger UI (`/api/docs/`) directly — no CDN,
works offline:

| Service | Swagger UI |
|---|---|
| auth    | http://localhost:8001/api/docs/ |
| catalog | http://localhost:8002/api/docs/ |
| cart    | http://localhost:8003/api/docs/ |
| order   | http://localhost:8004/api/docs/ |
| payment | http://localhost:8005/api/docs/ |

These extra ports come from `docker-compose.override.yml` (dev only) — in prod
just the gateway is public. The browsable DRF API and Swagger assets are served
by WhiteNoise + the drf-spectacular *sidecar*, so they render styled even under
gunicorn with no internet access.

```bash
make logs S=auth   # tail one service's logs
make test          # run every service's test suite
make lint          # ruff
make down          # stop (keeps data)   |   make clean  # stop + wipe volumes
```

### Run the full demo

Once `make ps` shows everything healthy:

```bash
make seed     # load demo catalog data (idempotent)
make demo     # walks register -> browse -> cart -> checkout -> paid -> confirmed,
              # then the payment-decline path
make test     # run every service's test suite
```

### Public API (through the gateway, `:8000`)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | public | create account |
| POST | `/api/auth/login/` | public | get JWT pair |
| POST | `/api/auth/refresh/` | public | rotate tokens |
| GET  | `/api/auth/me/` | JWT | profile |
| GET/PATCH | `/api/auth/profile/` | JWT | view/update profile |
| GET | `/api/catalog/products/` | public | browse (filter/search/paginate) |
| GET | `/api/catalog/categories/` | public | categories |
| CRUD | `/api/catalog/admin/products/` | staff | manage products |
| GET | `/api/cart/` | JWT | my cart |
| POST | `/api/cart/items/` | JWT | add item (stock-checked) |
| PATCH/DELETE | `/api/cart/items/{product_id}/` | JWT | update/remove |
| POST | `/api/cart/clear/` | JWT | empty cart |
| POST | `/api/orders/checkout/` | JWT | checkout (idempotent) |
| GET | `/api/orders/` · `/api/orders/{id}/` | JWT | order history |

`/internal/*` endpoints (stock check/decrement, cart read/clear, payment
intent/confirm) are **service-to-service only** — the gateway refuses to proxy
them, and they require the shared `X-Internal-Key`.

## Repository layout

```
.
├── docker-compose.yml            # production-shaped base topology
├── docker-compose.override.yml   # dev conveniences (mounts, --reload, host uid)
├── Makefile                      # task shortcuts (make help)
├── .env.example                  # root knobs (UID/GID)
├── gateway/                      # public entry point (stateless)
├── services/
│   ├── auth/  catalog/  cart/  order/  payment/   # each: own Django project + DB
├── shared/                       # tiny cross-cutting utils (kept minimal)
├── scripts/                      # helper scripts (env setup, demo)
└── docs/architecture.md          # diagram, event catalog, checkout sequence
```

Each service follows the same shape: `config/` (project + split settings
`base`/`dev`/`prod`), a `health/` app, `Dockerfile`, `entrypoint.sh`,
`requirements.txt`, and `.env.example`.

## Configuration (12-factor)

All config comes from the environment. Each service has its own committed
`.env.example`; copy them to `.env` (done by `make init`) and never commit the
real `.env`. Secrets are dev-only placeholders here — replace them for any real
deployment.

## Build roadmap

Built in reviewable phases; each phase leaves the stack runnable.

1. **Scaffolding** ✅ — repo layout, compose (Postgres/Redis/RabbitMQ), health-
   checked services, env templates, this README.
2. **auth-service** ✅ — custom user, JWT, profiles, tests, Swagger.
3. **catalog-service** ✅ — products/categories, Redis caching, internal stock API.
4. **gateway** ✅ — routing, JWT validation, header forwarding, rate limiting.
5. **cart-service** ✅ — cart with stock validation against catalog.
6. **order + payment** ✅ — checkout orchestration, idempotency, events.
7. **Async layer** ✅ — Celery worker, event publish/consume, stock decrement.
8. **Polish** ✅ — architecture doc, seed data, `make demo` happy path, hardening notes.

## What we'd do differently in production

Deliberate MVP simplifications, called out so they're not mistaken for
production guidance:

- **Service-to-service auth:** downstream services trust the gateway's
  `X-User-Id` header. Production: mTLS or signed internal tokens.
- **One `requirements.txt` per service** bundles test tooling into the runtime
  image so `pytest` just works. Production: split runtime vs. dev images.
- **Dev secrets in `.env.example`.** Production: a real secret manager; nothing
  committed.
- **`DEBUG`, permissive `ALLOWED_HOSTS`/CORS in dev.** `prod.py` already locks
  these down + adds security headers; wire it up behind TLS.
- **Single-node Docker Compose.** No orchestrator, autoscaling, or service mesh —
  intentionally out of scope for the MVP.
- **One shared `INTERNAL_API_KEY`** secures all service-to-service endpoints.
  Production: per-service signed tokens / mTLS, rotated.
- **Synchronous proxy** in the gateway (a gunicorn worker is held per in-flight
  request). Production: an async gateway or a purpose-built proxy.
- **Async stock decrement** happens just after payment, so there's a small
  window between the checkout stock re-check and the decrement where concurrent
  orders could oversell. Production: a reservation/saga pattern (reserve stock at
  checkout, confirm/release on payment outcome).
- **Per-service duplicated `core/`** (auth, error handler) instead of a shared
  package — favours independence over DRY for the MVP; revisit if it drifts.
- **`order.confirmed` / `payment.failed` have no consumers yet** — emitted and
  catalogued, ready for notification/ledger consumers later.

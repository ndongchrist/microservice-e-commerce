# Architecture

> Living document. Phase 1 establishes the skeleton; the event catalog and the
> checkout sequence diagram are filled in as those phases land.

## Pattern: database-per-service

Each service is an independent Django + DRF project that owns its own database.
**No service ever reads another service's database directly** — the only way to
get another service's data is through its REST API. This keeps services
decoupled and independently deployable.

```
                        ┌─────────────────────┐
   client ── :8000 ───▶ │      gateway        │   (only public port)
                        │  JWT verify + route  │
                        │  + rate limit        │
                        └──────────┬──────────┘
                                   │  internal Docker network only
      ┌──────────────┬─────────────┼──────────────┬──────────────┐
      ▼              ▼             ▼              ▼              ▼
  ┌────────┐    ┌─────────┐   ┌────────┐    ┌────────┐    ┌─────────┐
  │  auth  │    │ catalog │   │  cart  │    │ order  │    │ payment │
  └───┬────┘    └────┬────┘   └───┬────┘    └───┬────┘    └────┬────┘
      ▼              ▼            ▼             ▼              ▼
  auth-db        catalog-db    cart-db       order-db      payment-db
   (PG)            (PG)          (PG)          (PG)           (PG)

  shared infra:   redis (cache)      rabbitmq (event bus / Celery broker)
```

## Services

| Service   | Responsibility                                   | Owns        |
|-----------|--------------------------------------------------|-------------|
| `gateway` | Single entry point, routing, rate limit, auth    | nothing     |
| `auth`    | Registration, login, JWT issuance, profiles      | users DB    |
| `catalog` | Products, categories, stock levels               | catalog DB  |
| `cart`    | Per-user shopping cart                            | cart DB     |
| `order`   | Order creation/history, checkout orchestration   | orders DB   |
| `payment` | Mock payment processing (Stripe-shaped)          | payments DB |

## Communication

- **Synchronous (REST):** gateway → services; `order` → `catalog` (stock check)
  and `order` → `payment` (charge) during checkout.
- **Asynchronous (events via RabbitMQ + Celery):** `order.created`,
  `payment.succeeded`, `payment.failed`, `order.confirmed` — used for work that
  must not block the request (stock decrement, notifications).

## Auth & trust boundary

- `auth` issues JWT access + refresh tokens (`djangorestframework-simplejwt`).
- The **gateway** validates the JWT signature on every incoming request and
  forwards the verified identity to downstream services via a trusted internal
  header (`X-User-Id`).
- Downstream services are **not exposed publicly** — they listen only on the
  Docker network. They trust the gateway's header because nothing else can reach
  them. This is the simplest correct MVP approach. In production you'd harden
  service-to-service auth (mTLS or signed internal tokens) — see the README's
  "production hardening" section.

## Event catalog

Asynchronous events flow over **RabbitMQ via Celery**. Each event maps to a
Celery task the owning worker consumes; producers publish with
`app.send_task(<task>, kwargs=<payload>)`. The canonical contract lives in
[`shared/events.py`](../shared/events.py).

| Event               | Publisher | Consumer (task)                       | Payload |
|---------------------|-----------|---------------------------------------|---------|
| `order.created`     | order     | `orders.tasks.process_order_created`  | `{order_id, user_id, items[], total}` |
| `order.confirmed`   | order     | _(none yet — emitted for the catalog)_| `{order_id, user_id}` |
| `payment.succeeded` | payment   | `orders.tasks.on_payment_succeeded`   | `{order_id, payment_id, amount}` |
| `payment.failed`    | payment   | _(none yet — emitted for the catalog)_| `{order_id, payment_id, reason}` |

`items` is a list of `{product_id, quantity}`. The single Celery worker
(`order-worker`) consumes the order-service tasks; the payment-service only
publishes.

**What the async layer does:** after checkout marks an order `paid` it emits
`order.created`. The worker then (1) calls catalog's atomic stock-decrement,
(2) flips the order to `confirmed`, (3) emits `order.confirmed`, and
(4) enqueues a stub notification — none of which block the checkout response.

## Checkout sequence

Synchronous calls are solid arrows; the dashed tail is the async event path.

```
Client        Gateway        order-svc        cart-svc   catalog-svc   payment-svc   order-worker
  │  POST /api/orders/checkout/ (Bearer JWT)
  │──────────▶│  validate JWT, forward X-User-Id
  │           │──────────────▶│ checkout(user, idempotency_key)
  │           │               │  (idempotent: return existing order if key seen)
  │           │               │── GET /internal/cart/{user} ─────▶│
  │           │               │◀── cart items + snapshot prices ──│
  │           │               │── POST /internal/stock/check ─────────────────▶│
  │           │               │◀── ok / per-item availability ─────────────────│
  │           │               │  create Order(pending) + items, compute total
  │           │               │── POST /internal/payments/intents ───────────────────────────▶│
  │           │               │◀── intent (requires_confirmation) ────────────────────────────│
  │           │               │── POST …/intents/{ref}/confirm ───────────────────────────────▶│
  │           │               │◀── {status: succeeded|failed} ────────────────────────────────│
  │           │               │  success → Order=paid; clear cart; emit order.created ╌╌╌╌╌╌╌╌╌╌╌╌▶│
  │◀──────────│◀── 201 {order: paid} ─┤                                                          │ decrement stock (catalog)
  │           │               │                                                                  │ Order=confirmed; emit order.confirmed
  │  GET /api/orders/{id}/  → status transitions paid → confirmed once the worker finishes       │ enqueue notification
```

On decline the order is saved as `payment_failed` and checkout returns **402**
(no event, no cart clear). On an empty cart it returns **400**; if a downstream
service is unreachable, **503**.

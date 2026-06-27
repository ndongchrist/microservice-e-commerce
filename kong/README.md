# Kong gateway variant

The same gateway responsibilities as our hand-written Django gateway
(`gateway/`), but expressed as **declarative configuration** for [Kong](https://konghq.com/)
instead of code. Useful for the tutorial's "build it yourself to understand it"
vs. "reach for the production tool" contrast.

## Run it

```bash
make kong-up      # docker compose -f docker-compose.yml -f docker-compose.kong.yml up -d
```

This runs Kong **alongside** the Django gateway, so you can hit the same flows
both ways:

- Django gateway → http://localhost:8000
- Kong gateway → **http://localhost:8080**
- Kong admin API → http://localhost:8181 (e.g. `curl localhost:8181/routes`)

```bash
# same demo, through Kong:
BASE=http://localhost:8080 bash scripts/demo.sh
make kong-down
```

## What `kong.yml` configures

| Concern | Django gateway (`gateway/proxy/`) | Kong (`kong.yml`) |
|---|---|---|
| Routing | ordered `ROUTES` table in code | `services` + `routes` (path prefixes) |
| JWT validation | `AccessToken(...)` in `authentication.py` | `jwt` plugin (keyed off the token `iss`) |
| Forward identity | sets `X-User-*` in `views.py` | `post-function` (small Lua) sets `X-User-*` |
| Anti-spoofing | strips client `X-User-*` in code | global `request-transformer` removes them |
| Rate limiting | DRF throttles | `rate-limiting` plugin (global + login) |
| Staff-only admin | `STAFF` route level | Lua `is_staff` check in the admin route |

## Honest tradeoffs

- **Mostly config, no app code** — routing/rate-limiting/JWT are battle-tested
  plugins, and Kong proxies asynchronously (no per-request worker like our
  synchronous Django proxy).
- **But** forwarding *JWT claims as headers* isn't built into OSS Kong's `jwt`
  plugin, so it still needs a small `post-function` (Lua) — or the enterprise
  OpenID Connect plugin. That Lua decodes the already-verified token payload; it
  never re-verifies the signature (the `jwt` plugin already did).
- The shared secret in `kong.yml` (`jwt_secrets[].secret`) must match auth's
  `JWT_SIGNING_KEY`, and the credential `key` must match auth's `JWT_ISSUER`.
  In production you'd template these in from a secret store, and prefer RS256
  (asymmetric) so the gateway only needs the public key.

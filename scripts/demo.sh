#!/usr/bin/env bash
#
# End-to-end demo of the full e-commerce flow, driven entirely through the
# public gateway (http://localhost:8000). Walks the happy path
# (register -> browse -> cart -> checkout -> paid -> confirmed) and then the
# intentional failure path (payment decline). Safe to run repeatedly.
#
# Usage:  bash scripts/demo.sh        (stack must be up: `make up`)
set -euo pipefail

BASE="${BASE:-http://localhost:8000}"
EMAIL="${EMAIL:-demo-shopper@shop.test}"
PASSWORD="Demo-Pass!2026"

say()  { printf "\n\033[1;36m== %s\033[0m\n" "$*"; }
ok()   { printf "  \033[32m✓\033[0m %s\n" "$*"; }
json() { python3 -c "import sys,json; d=json.load(sys.stdin); print($1)"; }

say "0. Seed the catalog (idempotent)"
docker compose exec -T catalog python manage.py seed_catalog >/dev/null
ok "catalog seeded"

say "1. Register $EMAIL (ignore if already exists)"
curl -s -X POST "$BASE/api/auth/register/" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\",\"full_name\":\"Demo Shopper\"}" >/dev/null || true
ok "registered (or already existed)"

say "2. Log in -> JWT access token"
ACCESS=$(curl -s -X POST "$BASE/api/auth/login/" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" | json "d['access']")
AUTH=(-H "Authorization: Bearer $ACCESS")
ok "got token: ${ACCESS:0:20}..."

say "3. Browse the catalog (public) — find an in-stock keyboard"
PROD=$(curl -s "$BASE/api/catalog/products/?search=keyboard")
PID=$(echo "$PROD"          | json "d['results'][0]['id']")
NAME=$(echo "$PROD"         | json "d['results'][0]['name']")
START_STOCK=$(echo "$PROD"  | json "d['results'][0]['stock_quantity']")
ok "product #$PID '$NAME' — stock=$START_STOCK"

say "4. Add 2 to cart (cart validates stock against catalog)"
curl -s -X POST "$BASE/api/cart/clear/" "${AUTH[@]}" >/dev/null  # start clean for repeatable runs
curl -s -X POST "$BASE/api/cart/items/" "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d "{\"product_id\":$PID,\"quantity\":2}" | json "'cart total: '+d['total']" | sed 's/^/  /'
ok "added to cart"

say "5. Checkout (happy path, tok_visa) — idempotency key set"
IDEM="demo-$(date +%s 2>/dev/null || echo run)"
CHECKOUT=$(curl -s -X POST "$BASE/api/orders/checkout/" "${AUTH[@]}" \
  -H 'Content-Type: application/json' -H "Idempotency-Key: $IDEM" \
  -d '{"payment_method":"tok_visa"}')
ORDER_ID=$(echo "$CHECKOUT" | json "d['id']")
STATUS=$(echo "$CHECKOUT" | json "d['status']")
TOTAL=$(echo "$CHECKOUT" | json "d['total']")
ok "order #$ORDER_ID created — status=$STATUS total=$TOTAL"

say "6. Wait for async confirmation (order-worker: decrement stock -> confirmed)"
for i in $(seq 1 15); do
  ST=$(curl -s "$BASE/api/orders/$ORDER_ID/" "${AUTH[@]}" | json "d['status']")
  [ "$ST" = "confirmed" ] && { ok "order #$ORDER_ID is now '$ST'"; break; }
  sleep 1
done
END_STOCK=$(curl -s "$BASE/api/catalog/products/?search=keyboard" | json "d['results'][0]['stock_quantity']")
ok "stock decremented asynchronously: $START_STOCK -> $END_STOCK"

say "7. Failure path — checkout with tok_decline"
curl -s -X POST "$BASE/api/cart/items/" "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d "{\"product_id\":$PID,\"quantity\":1}" >/dev/null
FAIL=$(curl -s -o /tmp/demo_fail.json -w "%{http_code}" -X POST "$BASE/api/orders/checkout/" "${AUTH[@]}" \
  -H 'Content-Type: application/json' -H "Idempotency-Key: demo-fail-$IDEM" \
  -d '{"payment_method":"tok_decline"}')
FSTATUS=$(json "d['status']" < /tmp/demo_fail.json)
ok "declined checkout -> HTTP $FAIL, order status='$FSTATUS' (recorded, not paid)"

say "Demo complete 🎉  happy path + failure path both exercised."

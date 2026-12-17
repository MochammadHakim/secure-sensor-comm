#!/usr/bin/env bash
# End-to-end smoke test against a running stack (docker compose up -d --build).
set -euo pipefail
cd "$(dirname "$0")/.."

BASE="${M03_BASE:-http://127.0.0.1:5000}"
fail() { echo "FAIL: $*" >&2; exit 1; }
json_field() { python3 -c "import json,sys; print(json.load(sys.stdin)['$1'])"; }

echo "1) M03 receives encrypted readings from M01 and M02 ..."
status=""
for _ in $(seq 1 30); do
  status=$(curl -fsS "$BASE/api/v1/status" 2>/dev/null | json_field status || true)
  if [ "$status" = "OK" ] || [ "$status" = "ERROR" ]; then break; fi
  sleep 1
done
[ "$status" = "OK" ] || [ "$status" = "ERROR" ] || fail "M03 never saw both sensors (status='$status')"
curl -fsS "$BASE/api/v1/status"; echo
echo "   ok (status=$status; ERROR just means |Td| >= 5 for the current random readings)"

echo "2) M01 -> M02 command over MQTT, M02 acknowledges ..."
out=$(docker compose run --rm --no-deps -T m01 python -m m01.main --send INC01 DEC01)
echo "$out"
[ "$(echo "$out" | grep -c 'applied')" -eq 2 ] || fail "expected two applied acks"
out=$(docker compose run --rm --no-deps -T m01 python -m m01.main --send HELLO)
echo "$out" | grep -q REJECTED || fail "unknown command should be REJECTED"

echo "3) M03 refuses plaintext and forged messages ..."
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' \
  -d '{"s":"M01","n":1,"t":40}' "$BASE/api/v1/sensor")
[ "$code" = "400" ] || fail "plaintext body got HTTP $code, expected 400"
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' \
  -d '{"msg":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"}' "$BASE/api/v1/sensor")
[ "$code" = "400" ] || fail "forged message got HTTP $code, expected 400"
echo "   ok"

echo "4) Web page ..."
curl -fsS "$BASE/" | grep -q "Final temperature" || fail "page missing"
echo "   ok"

echo "PASS"

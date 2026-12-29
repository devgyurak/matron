#!/bin/sh
# Smoke-test the example app over HTTP: login, create, edit, conflict, delete and logout.
set -eu

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
ADMIN_USER="${ADMIN_USER:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-smoke-test-pass}"
TMP="$(mktemp -d)"
JAR="$TMP/cookies"
trap 'rm -rf "$TMP"' EXIT

fail() {
  echo "smoke: $1" >&2
  exit 1
}

csrf() {
  sed -n 's/.*name="csrf_token" value="\([^"]*\)".*/\1/p' "$1" | head -n 1
}

version() {
  sed -n 's/.*name="version" value="\([^"]*\)".*/\1/p' "$1" | head -n 1
}

code="$(curl -sS -c "$JAR" -o "$TMP/login.html" -w '%{http_code}' "$BASE_URL/~matron/login")"
[ "$code" = "200" ] || fail "login page returned $code"
token="$(csrf "$TMP/login.html")"
[ -n "$token" ] || fail "login page has no CSRF token"

code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "username=$ADMIN_USER" \
  --data-urlencode "password=$ADMIN_PASSWORD" \
  "$BASE_URL/~matron/login")"
[ "$code" = "303" ] || fail "login returned $code"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/list.html" -w '%{http_code}' "$BASE_URL/products")"
[ "$code" = "200" ] || fail "list returned $code"
grep -q 'Green Teapot' "$TMP/list.html" || fail "list is missing the seeded product"
grep -q 'Sign out' "$TMP/list.html" || fail "list has no sign-out form"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/search.html" -w '%{http_code}' "$BASE_URL/products?q=Tea&page=1")"
[ "$code" = "200" ] || fail "search returned $code"
grep -q 'Tea Infuser' "$TMP/search.html" || fail "search did not find Tea Infuser"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/page2.html" -w '%{http_code}' "$BASE_URL/products?page=2")"
[ "$code" = "200" ] || fail "second page returned $code"
grep -q 'Desk Lamp' "$TMP/page2.html" || fail "second page did not show Desk Lamp"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/new.html" -w '%{http_code}' "$BASE_URL/~matron/products/new")"
[ "$code" = "200" ] || fail "new form returned $code"
token="$(csrf "$TMP/new.html")"
result="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code} %{redirect_url}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "id=6" \
  --data-urlencode "name=Smoke Widget" \
  --data-urlencode "category=Kitchen" \
  --data-urlencode "price=9.5" \
  --data-urlencode "note=Created by smoke" \
  "$BASE_URL/~matron/products/new")"
[ "$result" = "303 $BASE_URL/products/6" ] || fail "create returned $result"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/detail.html" -w '%{http_code}' "$BASE_URL/products/6")"
[ "$code" = "200" ] || fail "new detail returned $code"
grep -q 'Smoke Widget' "$TMP/detail.html" || fail "new row is missing"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/edit.html" -w '%{http_code}' "$BASE_URL/~matron/products/edit?id=6")"
[ "$code" = "200" ] || fail "edit form returned $code"
token="$(csrf "$TMP/edit.html")"
ver="$(version "$TMP/edit.html")"
[ -n "$ver" ] || fail "edit form has no version"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "version=$ver" \
  --data-urlencode "name=Updated Widget" \
  --data-urlencode "category=Office" \
  --data-urlencode "price=10.5" \
  --data-urlencode "note=" \
  "$BASE_URL/~matron/products/edit?id=6")"
[ "$code" = "303" ] || fail "edit returned $code"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/conflict.html" -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "version=$ver" \
  --data-urlencode "name=Stale Widget" \
  --data-urlencode "category=Office" \
  --data-urlencode "price=10.5" \
  --data-urlencode "note=" \
  "$BASE_URL/~matron/products/edit?id=6")"
[ "$code" = "409" ] || fail "stale edit returned $code"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/order_new.html" -w '%{http_code}' "$BASE_URL/~matron/orders/new")"
[ "$code" = "200" ] || fail "order form returned $code"
grep -q 'Updated Widget' "$TMP/order_new.html" || fail "order form did not show the direct product choice"
grep -q 'name="warehouse_id__matron_q"' "$TMP/order_new.html" || fail "order form has no foreign-key search"
grep -q 'name="status"' "$TMP/order_new.html" || fail "order form has no enum select"
token="$(csrf "$TMP/order_new.html")"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/order_search.html" -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "id=2" \
  --data-urlencode "product_id=6" \
  --data-urlencode "warehouse_id=" \
  --data-urlencode "status=active" \
  --data-urlencode "note=Keep Me" \
  --data-urlencode "warehouse_id__matron_q=Warehouse 42" \
  --data-urlencode "warehouse_id__matron_search=1" \
  "$BASE_URL/~matron/orders/new")"
[ "$code" = "200" ] || fail "foreign-key search returned $code"
grep -q 'Warehouse 42' "$TMP/order_search.html" || fail "foreign-key search did not find Warehouse 42"
grep -q 'Keep Me' "$TMP/order_search.html" || fail "foreign-key search lost other entered values"
token="$(csrf "$TMP/order_search.html")"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "id=2" \
  --data-urlencode "product_id=6" \
  --data-urlencode "warehouse_id=42" \
  --data-urlencode "status=bogus" \
  --data-urlencode "note=Smoke order" \
  "$BASE_URL/~matron/orders/new")"
[ "$code" = "400" ] || fail "invalid enum value returned $code"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "id=2" \
  --data-urlencode "product_id=6" \
  --data-urlencode "warehouse_id=42" \
  --data-urlencode "status=active" \
  --data-urlencode "note=Smoke order" \
  "$BASE_URL/~matron/orders/new")"
[ "$code" = "303" ] || fail "order create returned $code"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/alert_new.html" -w '%{http_code}' "$BASE_URL/~matron/stock_alerts/new")"
[ "$code" = "200" ] || fail "stock alert form returned $code"
token="$(csrf "$TMP/alert_new.html")"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "id=2" \
  --data-urlencode "product_id=6" \
  --data-urlencode "message=Smoke alert" \
  "$BASE_URL/~matron/stock_alerts/new")"
[ "$code" = "303" ] || fail "stock alert create returned $code"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/delete.html" -w '%{http_code}' "$BASE_URL/~matron/products/delete?id=6")"
[ "$code" = "200" ] || fail "delete confirmation returned $code"
grep -q 'Rows that will be deleted' "$TMP/delete.html" || fail "preview has no deleted group"
grep -q 'Rows whose values will change' "$TMP/delete.html" || fail "preview has no update group"
grep -q 'orders' "$TMP/delete.html" || fail "preview does not show the cascaded order"
grep -q 'stock_alerts' "$TMP/delete.html" || fail "preview does not show the updated alert"
grep -q 'type="submit">Delete</button>' "$TMP/delete.html" || fail "allowed delete has no button"
token="$(csrf "$TMP/delete.html")"
delver="$(version "$TMP/delete.html")"
[ -n "$delver" ] || fail "delete confirmation has no version"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "version=$delver" \
  "$BASE_URL/~matron/products/delete?id=6")"
[ "$code" = "303" ] || fail "delete returned $code"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' "$BASE_URL/products/6")"
[ "$code" = "404" ] || fail "deleted row returned $code"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' "$BASE_URL/orders/2")"
[ "$code" = "404" ] || fail "cascaded order returned $code"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/alert_detail.html" -w '%{http_code}' "$BASE_URL/stock_alerts/2")"
[ "$code" = "200" ] || fail "updated stock alert returned $code"
grep -q 'Smoke alert' "$TMP/alert_detail.html" || fail "stock alert was deleted instead of updated"
grep -q 'NULL' "$TMP/alert_detail.html" || fail "stock alert product was not cleared"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/blocked.html" -w '%{http_code}' "$BASE_URL/~matron/products/delete?id=1")"
[ "$code" = "200" ] || fail "blocked preview returned $code"
grep -q 'product_reviews' "$TMP/blocked.html" || fail "blocked preview does not show the blocking table"
if grep -q 'type="submit">Delete</button>' "$TMP/blocked.html"; then fail "blocked preview has a delete button"; fi

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/home.html" -w '%{http_code}' "$BASE_URL/products")"
[ "$code" = "200" ] || fail "list before logout returned $code"
token="$(csrf "$TMP/home.html")"
code="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  "$BASE_URL/~matron/logout")"
[ "$code" = "303" ] || fail "logout returned $code"
code="$(curl -sS -b "$JAR" -o /dev/null -w '%{http_code}' "$BASE_URL/products")"
[ "$code" = "302" ] || fail "list after logout returned $code"

echo "smoke: ok"

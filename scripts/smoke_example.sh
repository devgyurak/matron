#!/bin/sh
# Smoke-test the example app over HTTP: login, create, edit, conflict, delete and logout.
set -eu

BASE_URL="${BASE_URL:-http://127.0.0.1:8080}"
ADMIN_USER="${ADMIN_USER:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-smoke-test-pass}"
CLERK_USER="${CLERK_USER:-eastclerk}"
CLERK_PASSWORD="${CLERK_PASSWORD:-clerk-test-pass}"
TMP="$(mktemp -d)"
JAR="$TMP/cookies"
CJAR="$TMP/clerk-cookies"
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

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/orders.html" -w '%{http_code}' "$BASE_URL/orders")"
[ "$code" = "200" ] || fail "orders list returned $code"
grep -q '<a href="/products/1">Green Teapot</a>' "$TMP/orders.html" || fail "orders list is missing the product label link"
grep -q '<a href="/warehouses/1">Warehouse 01</a>' "$TMP/orders.html" || fail "orders list is missing the warehouse label link"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/order.html" -w '%{http_code}' "$BASE_URL/orders/1")"
[ "$code" = "200" ] || fail "order detail returned $code"
grep -q '<a href="/products/1">Green Teapot</a>' "$TMP/order.html" || fail "order detail is missing the product label link"
grep -q '<a href="/warehouses/1">Warehouse 01</a>' "$TMP/order.html" || fail "order detail is missing the warehouse label link"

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

# Phase 4: role-scoped rows, custom action and custom page for the admin account.
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/tickets.html" -w '%{http_code}' "$BASE_URL/tickets")"
[ "$code" = "200" ] || fail "tickets list returned $code"
grep -q 'East Open' "$TMP/tickets.html" || fail "admin tickets list is missing East Open"
grep -q 'East Archived' "$TMP/tickets.html" || fail "admin tickets list is missing East Archived"
grep -q 'West Delivery' "$TMP/tickets.html" || fail "admin tickets list is missing West Delivery"
grep -q 'href="/~matron/tickets/new">New' "$TMP/tickets.html" || fail "admin tickets list has no New button"
grep -q 'href="/~matron/page/branch-summary/show"' "$TMP/tickets.html" || fail "admin menu has no Branch summary link"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/branch_summary.html" -w '%{http_code}' "$BASE_URL/~matron/page/branch-summary/show")"
[ "$code" = "200" ] || fail "branch summary page returned $code"
grep -q 'Total tickets: 3' "$TMP/branch_summary.html" || fail "branch summary did not count all tickets"
grep -q 'Archived tickets: 1' "$TMP/branch_summary.html" || fail "branch summary did not count archived tickets"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/ticket1.html" -w '%{http_code}' "$BASE_URL/tickets/1")"
[ "$code" = "200" ] || fail "ticket detail returned $code"
grep -q 'href="/~matron/action/tickets/escalate?id=1"' "$TMP/ticket1.html" || fail "admin ticket detail has no Escalate action"
before_priority="$(sed -n 's/.*<dt>Priority<\/dt><dd>\([0-9][0-9]*\)<\/dd>.*/\1/p' "$TMP/ticket1.html" | head -n 1)"
[ -n "$before_priority" ] || fail "ticket detail has no priority value"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/escalate.html" -w '%{http_code}' "$BASE_URL/~matron/action/tickets/escalate?id=1")"
[ "$code" = "200" ] || fail "action confirmation returned $code"
token="$(csrf "$TMP/escalate.html")"
ver="$(version "$TMP/escalate.html")"
[ -n "$token" ] || fail "action confirmation has no CSRF token"
[ -n "$ver" ] || fail "action confirmation has no version"
result="$(curl -sS -b "$JAR" -c "$JAR" -o /dev/null -w '%{http_code} %{redirect_url}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "version=$ver" \
  "$BASE_URL/~matron/action/tickets/escalate?id=1")"
[ "$result" = "303 $BASE_URL/tickets/1" ] || fail "action post returned $result"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/ticket1_after.html" -w '%{http_code}' "$BASE_URL/tickets/1")"
[ "$code" = "200" ] || fail "ticket detail after action returned $code"
after_priority="$(sed -n 's/.*<dt>Priority<\/dt><dd>\([0-9][0-9]*\)<\/dd>.*/\1/p' "$TMP/ticket1_after.html" | head -n 1)"
[ -n "$after_priority" ] || fail "ticket detail after action has no priority value"
[ "$after_priority" = "$((before_priority + 1))" ] || fail "action did not increment priority ($before_priority -> $after_priority)"

# Phase 4: the clerk role sees only its branch's non-archived row, with no custom action,
# no page menu link and no create/delete buttons.
code="$(curl -sS -c "$CJAR" -o "$TMP/clerk_login.html" -w '%{http_code}' "$BASE_URL/~matron/login")"
[ "$code" = "200" ] || fail "clerk login page returned $code"
token="$(csrf "$TMP/clerk_login.html")"
[ -n "$token" ] || fail "clerk login page has no CSRF token"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' \
  --data-urlencode "csrf_token=$token" \
  --data-urlencode "username=$CLERK_USER" \
  --data-urlencode "password=$CLERK_PASSWORD" \
  "$BASE_URL/~matron/login")"
[ "$code" = "303" ] || fail "clerk login returned $code"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o "$TMP/clerk_tickets.html" -w '%{http_code}' "$BASE_URL/tickets")"
[ "$code" = "200" ] || fail "clerk tickets list returned $code"
grep -q 'East Open' "$TMP/clerk_tickets.html" || fail "clerk cannot see East Open"
if grep -q 'East Archived' "$TMP/clerk_tickets.html"; then fail "clerk sees the archived ticket hidden by the policy wrapper"; fi
if grep -q 'West Delivery' "$TMP/clerk_tickets.html"; then fail "clerk sees the other branch ticket"; fi
if grep -q 'href="/~matron/tickets/new">New' "$TMP/clerk_tickets.html"; then fail "clerk has a New button"; fi
if grep -q 'href="/~matron/page/branch-summary/show"' "$TMP/clerk_tickets.html"; then fail "clerk menu exposes the admin page"; fi
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o "$TMP/clerk_ticket1.html" -w '%{http_code}' "$BASE_URL/tickets/1")"
[ "$code" = "200" ] || fail "clerk ticket detail returned $code"
grep -q 'href="/~matron/tickets/edit?id=1"' "$TMP/clerk_ticket1.html" || fail "clerk has no edit link on its row"
if grep -q 'href="/~matron/action/tickets/escalate?id=1"' "$TMP/clerk_ticket1.html"; then fail "clerk detail exposes the admin action"; fi
if grep -q 'href="/~matron/tickets/delete?id=1"' "$TMP/clerk_ticket1.html"; then fail "clerk detail exposes delete"; fi
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/tickets/2")"
[ "$code" = "404" ] || fail "clerk archived row returned $code"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/tickets/3")"
[ "$code" = "404" ] || fail "clerk other-branch row returned $code"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/products")"
[ "$code" = "403" ] || fail "clerk products route returned $code"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/~matron/page/branch-summary/show")"
[ "$code" = "403" ] || fail "clerk direct page request returned $code"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/~matron/action/tickets/escalate?id=1")"
[ "$code" = "403" ] || fail "clerk direct action request returned $code"

code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/log.html" -w '%{http_code}' "$BASE_URL/~matron/log")"
[ "$code" = "200" ] || fail "change log returned $code"
grep -q 'Change log' "$TMP/log.html" || fail "change log screen has no title"
grep -q 'action:escalate' "$TMP/log.html" || fail "change log does not show the escalate action"
code="$(curl -sS -b "$JAR" -c "$JAR" -o "$TMP/history.html" -w '%{http_code}' "$BASE_URL/~matron/tickets/history?id=1")"
[ "$code" = "200" ] || fail "admin ticket history returned $code"
grep -q 'action:escalate' "$TMP/history.html" || fail "ticket history does not show the escalate action"
grep -q 'href="/~matron/tickets/history?id=1"' "$TMP/ticket1.html" || fail "admin ticket detail has no History link"
grep -q 'href="/~matron/log"' "$TMP/tickets.html" || fail "admin menu has no Change log link"
if grep -q 'href="/~matron/log"' "$TMP/clerk_tickets.html"; then fail "clerk menu exposes the change log"; fi
if grep -q 'href="/~matron/tickets/history?id=1"' "$TMP/clerk_ticket1.html"; then fail "clerk detail exposes History"; fi
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/~matron/log")"
[ "$code" = "403" ] || fail "clerk change log returned $code"
code="$(curl -sS -b "$CJAR" -c "$CJAR" -o /dev/null -w '%{http_code}' "$BASE_URL/~matron/tickets/history?id=1")"
[ "$code" = "403" ] || fail "clerk history returned $code"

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

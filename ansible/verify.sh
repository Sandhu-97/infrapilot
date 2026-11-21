#!/bin/sh
set -eu

ROOT=$(cd "$(dirname "$0")" && pwd)
failures=0

fail() {
  echo "FAIL: $1"
  failures=$((failures + 1))
}

echo "== syntax check =="
if ansible-playbook --syntax-check -i localhost, "$ROOT/site.yml"; then
  echo "ok: playbook parses"
else
  fail "syntax check"
fi

echo "== lint =="
if command -v ansible-lint >/dev/null 2>&1; then
  if ansible-lint "$ROOT/site.yml"; then
    echo "ok: lint"
  else
    fail "ansible-lint"
  fi
else
  echo "skip: ansible-lint is not installed"
fi

echo "== converge nginx in this container =="
printf 'localhost ansible_connection=local ansible_become=false ansible_python_interpreter=/usr/bin/python3\n' > /tmp/inventory
if ansible-playbook -i /tmp/inventory "$ROOT/site.yml" \
  -e ansible_become=false \
  -e '{"profiles":{"nginx":{"listen_port":8081,"server_name":"infrapilot.test"}}}'; then
  echo "ok: converge"
else
  fail "converge"
fi

if grep -q 'listen 8081;' /etc/nginx/conf.d/infrapilot.conf 2>/dev/null; then
  echo "ok: listen port rendered"
else
  fail "nginx config does not listen on 8081"
fi

if grep -q 'server_name infrapilot.test;' /etc/nginx/conf.d/infrapilot.conf 2>/dev/null; then
  echo "ok: server name rendered"
else
  fail "nginx config does not carry the server name"
fi

echo "== summary =="
if [ "$failures" -ne 0 ]; then
  echo "$failures check(s) failed"
  exit 1
fi
echo "ansible checks passed"

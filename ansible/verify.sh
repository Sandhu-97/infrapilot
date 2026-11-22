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
  -e '{"profiles":{"nginx":{}}}'; then
  echo "ok: converge"
else
  fail "converge"
fi

if python3 -c 'from urllib.request import urlopen; assert b"Welcome to nginx!" in urlopen("http://127.0.0.1").read()'; then
  echo "ok: nginx default page is served on port 80"
else
  fail "nginx default page is not served on port 80"
fi

echo "== summary =="
if [ "$failures" -ne 0 ]; then
  echo "$failures check(s) failed"
  exit 1
fi
echo "ansible checks passed"

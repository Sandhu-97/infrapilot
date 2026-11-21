#!/bin/sh
set -u

ROOT=$(cd "$(dirname "$0")" && pwd)
failures=0

fail() {
  echo "FAIL: $1"
  failures=$((failures + 1))
}

ok() {
  echo "ok: $1"
}

tf_files=$(find "$ROOT" -name '*.tf' -type f | grep -v '/\.terraform/' || true)
if [ -z "$tf_files" ]; then
  echo "FAIL: no .tf files found under $ROOT"
  exit 1
fi

echo "== no resources beyond EC2, EBS and the security group =="
for forbidden in aws_nat_gateway aws_eip aws_iam_role aws_iam_policy aws_lb aws_alb aws_route53_zone; do
  hit=""
  for file in $tf_files; do
    if grep -q "resource \"${forbidden}\"" "$file"; then
      hit="$file"
      break
    fi
  done
  if [ -n "$hit" ]; then
    fail "found forbidden resource ${forbidden} in ${hit}"
  else
    ok "no ${forbidden}"
  fi
done

echo "== backend is local and unpinned =="
backend=$(sed -n '/backend "local"/,/^[[:space:]]*}/p' "$ROOT/root/backend.tf" 2>/dev/null || true)
if [ -z "$backend" ]; then
  fail "no backend \"local\" block found"
elif echo "$backend" | grep -q "path"; then
  fail "the backend block must not pin a path; pass it with -backend-config"
else
  ok "backend block is local and partial"
fi

echo "== summary =="
if [ "$failures" -ne 0 ]; then
  echo "$failures static check(s) failed"
  exit 1
fi
echo "static checks passed"

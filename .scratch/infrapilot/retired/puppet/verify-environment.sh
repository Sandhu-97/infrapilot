#!/bin/sh
set -eu

MODULEPATH=/workspace/puppet/environment/modules
MANIFEST=/workspace/puppet/environment/manifests/site.pp
FACTS_DIR=/etc/puppetlabs/facter/facts.d
AUTOSIGN=/workspace/puppet/autosign.conf.example

failures=0

fail() {
  echo "FAIL: $1"
  failures=$((failures + 1))
}

check_contains() {
  needle=$1
  haystack=$2
  case "$haystack" in
    *"$needle"*) return 0 ;;
    *) return 1 ;;
  esac
}

apply_with_fact() {
  fact=$1
  mkdir -p "$FACTS_DIR"
  printf '%s' "$fact" > "$FACTS_DIR/infrapilot.json"
  apply_environment
}

apply_environment() {
  puppet apply --noop --modulepath "$MODULEPATH" --manifest "$MANIFEST" 2>&1
}

echo "== parser validate =="
for manifest in "$MANIFEST" "$MODULEPATH"/profile/manifests/*.pp; do
  if puppet parser validate "$manifest"; then
    echo "ok: $manifest"
  else
    fail "parser validate $manifest"
  fi
done

echo "== empty profiles fact =="
if output=$(apply_with_fact '{"infrapilot":{"profiles":{}}}'); then
  if check_contains "Profile::" "$output"; then
    echo "$output"
    fail "empty fact should not declare any profile class"
  else
    echo "ok: empty fact applies nothing"
  fi
else
  echo "$output"
  fail "empty fact should compile"
fi

echo "== missing profiles fact =="
rm -f "$FACTS_DIR/infrapilot.json"
if output=$(apply_environment); then
  if check_contains "Profile::" "$output"; then
    echo "$output"
    fail "missing fact should not declare any profile class"
  else
    echo "ok: missing fact applies nothing"
  fi
else
  echo "$output"
  fail "missing fact should compile"
fi

echo "== all four profiles =="
FACT='{"infrapilot":{"profiles":{"nginx":{"listen_port":8081,"server_name":"node.infrapilot.local"},"python":{"version":"3.12","pip_packages":["requests"]},"java":{"version":"21"},"docker":{"channel":"stable","default_user":"ubuntu"}}}}'
if output=$(apply_with_fact "$FACT"); then
  for class in Nginx Python Java Docker; do
    if check_contains "Profile::$class" "$output"; then
      echo "ok: $class applied"
    else
      echo "$output"
      fail "expected Profile::$class in the catalog"
    fi
  done
else
  echo "$output"
  fail "all four profiles should compile"
fi

echo "== autosign pattern =="
if [ "$(tr -d ' \r\n' < "$AUTOSIGN" 2>/dev/null)" = "*.infrapilot.local" ]; then
  echo "ok: autosign contains only the certname pattern"
else
  fail "autosign.conf.example must contain only *.infrapilot.local"
fi

rm -f "$FACTS_DIR/infrapilot.json"

echo "== summary =="
if [ "$failures" -ne 0 ]; then
  echo "$failures environment check(s) failed"
  exit 1
fi
echo "environment checks passed"

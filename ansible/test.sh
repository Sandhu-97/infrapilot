#!/bin/sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)

docker run --rm -v "$ROOT/ansible:/work" -w /work python:3.12-slim sh -c '
  set -eu
  apt-get update -qq
  apt-get install -y -qq python3-apt >/dev/null
  pip install --quiet ansible-core ansible-lint
  sh /work/verify.sh
'

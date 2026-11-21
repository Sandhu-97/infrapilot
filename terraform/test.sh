#!/bin/sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
TF_IMAGE=${TF_IMAGE:-hashicorp/terraform:1.10.5}

docker run --rm -v "$ROOT/terraform:/tf" -w /tf/root "$TF_IMAGE" init -backend=false -no-color
docker run --rm -v "$ROOT/terraform:/tf" -w /tf/root "$TF_IMAGE" validate -no-color
docker run --rm -v "$ROOT/terraform:/tf" -w /tf/root "$TF_IMAGE" test -no-color
docker run --rm -v "$ROOT/terraform:/tf" -w /tf alpine sh /tf/verify.sh

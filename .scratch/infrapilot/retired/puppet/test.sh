#!/bin/sh
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)

docker run --rm -v "$ROOT:/workspace" infrapilot-puppet-spec \
  sh -c 'cd /workspace/puppet/environment/modules/profile && rspec && sh /workspace/puppet/verify-environment.sh'

#!/bin/sh
set -e

if [ -n "${SSH_PRIVATE_KEY:-}" ] && [ -f "$SSH_PRIVATE_KEY" ] && [ "$SSH_PRIVATE_KEY" != "/tmp/infrapilot-key" ]; then
  cp "$SSH_PRIVATE_KEY" /tmp/infrapilot-key
  chmod 600 /tmp/infrapilot-key
  SSH_PRIVATE_KEY=/tmp/infrapilot-key
  export SSH_PRIVATE_KEY
fi

exec "$@"

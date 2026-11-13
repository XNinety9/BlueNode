#!/bin/sh
# Start BlueNode on the project mounted at /data.
# With BLUENODE_EXAMPLE=1, an empty /data is first seeded with the example project.
set -e

PROJECT="${BLUENODE_PROJECT:-/data}"

if [ "${BLUENODE_EXAMPLE:-0}" = "1" ] && [ ! -f "$PROJECT/bluenode.yaml" ]; then
    echo "BlueNode: seeding $PROJECT with the example project"
    cp -r /app/examples/home/. "$PROJECT/"
fi

exec bluenode run "$PROJECT" --host 0.0.0.0 --port "${BLUENODE_PORT:-1890}" "$@"

#!/bin/bash

set -eu

omero=/opt/omero/server/venv3/bin/omero
cd /opt/omero/server

# Seconds the node waits before it enables and starts a failed server again
# (IceGrid.Node.DisableOnFailure). Must be a positive integer.
RESTART_DELAY=${OMERO_WORKER_RESTART_DELAY_SECONDS:-10}
if ! [[ "$RESTART_DELAY" =~ ^[1-9][0-9]*$ ]]; then
    echo "OMERO_WORKER_RESTART_DELAY_SECONDS must be a positive integer (seconds), got: '$RESTART_DELAY'" >&2
    exit 1
fi
echo "Restart delay for failed servers: $RESTART_DELAY s"

# Get IPs https://unix.stackexchange.com/a/20793
MASTER_ADDR=$(getent hosts $CONFIG_omero_master_host | cut -d\  -f1)
WORKER_ADDR=$(getent hosts $OMERO_WORKER_NAME | cut -d\  -f1)

echo "Master addr: $MASTER_ADDR Worker addr: $WORKER_ADDR"
sed \
    -e "s/@omero.worker.host@/$WORKER_ADDR/" \
    -e "s/@worker.name@/$OMERO_WORKER_NAME/" \
    -e "s/@worker.restart.delay@/$RESTART_DELAY/" \
    OMERO.server/etc/templates/worker.cfg > \
    OMERO.server/etc/$OMERO_WORKER_NAME.cfg
sed \
    -e "s/@omero.master.host@/$MASTER_ADDR/" \
    OMERO.server/etc/templates/ice.config > \
    OMERO.server/etc/ice.config

# Queued BIOMERO workflows are run by the supervisor thread inside the
# processor itself (see processor.py), so there is no separate daemon here.
echo "Starting node $OMERO_WORKER_NAME"
exec $omero node $OMERO_WORKER_NAME start --foreground

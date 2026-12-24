#!/bin/bash
# Restore OMERO settings from a configuration snapshot, once, when asked.
#
# Runs after the image's 50-config.py, which drops the configuration and
# rebuilds it from the image, mounted *.omero files and CONFIG_* variables.
# Only when the restore runbook created the marker RESTORE_CONFIG next to the
# snapshot does this hook load the snapshot lines whose key nothing has set, so
# the deployment's own configuration always wins. It then removes the marker.
# Without the marker a start is unchanged. Logs key names, never values.

set -eu

omero=/opt/omero/server/venv3/bin/omero
# Override CONFIG_BACKUP_PATH to change the snapshot location.
config_backup="${CONFIG_BACKUP_PATH:-/OMERO/backup/omero.config}"
marker="$(dirname "$config_backup")/RESTORE_CONFIG"

if [ ! -f "$config_backup" ]; then
    echo "No configuration snapshot at $config_backup"
    exit 0
fi
if [ ! -f "$marker" ]; then
    echo "Configuration snapshot present at $config_backup, not applied: no $marker"
    exit 0
fi

# The snapshot holds passwords: keep the filtered copy in a private directory.
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT

# Two steps, so a failing `omero config get` stops the hook instead of
# yielding an empty key list (which would load the whole snapshot).
"$omero" config get > "$scratch/current"
cut -d= -f1 "$scratch/current" > "$scratch/set-keys"
awk -F= 'NR == FNR { set[$1]; next }
         /^[[:space:]]*(#|$)/ { next }
         !($1 in set)' "$scratch/set-keys" "$config_backup" > "$scratch/missing"

if [ -s "$scratch/missing" ]; then
    "$omero" config load "$scratch/missing"
    echo "Restored from $config_backup: $(cut -d= -f1 "$scratch/missing" | tr '\n' ' ')"
else
    echo "Nothing to restore: every setting in $config_backup is already set"
fi

if rm -f "$marker"; then
    echo "Removed $marker: the snapshot is not applied at the next start"
else
    echo "WARNING: could not remove $marker; the snapshot stays eligible at every start" >&2
fi

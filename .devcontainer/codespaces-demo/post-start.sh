#!/usr/bin/env bash
# EXPERIMENTAL (NL-BIOMERO#155). Starts Slurm and NL-BIOMERO, imports the example data, checks Slurm.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
HERE=.devcontainer/codespaces-demo

SLURM_DIR="${SLURM_DIR:-$HOME/NL-BIOMERO-Local-Slurm}"
DEMO_DIR="web/L-Drive/codespaces-demo"
N_IMAGES=6
OMERO=/opt/omero/server/venv3/bin/omero
COMPOSE=(docker compose --env-file .env --env-file "$HERE/demo.env"
  -f deployment_scenarios/docker-compose-from-dockerhub.yml
  -f "$HERE/docker-compose.codespaces.yml")

die() { echo "ERROR: $*" >&2; exit 1; }

# retry <tries> <sleep seconds> <description> <command...>: bounded wait. On timeout it prints the
# failing command's last stderr and the logs chosen by LOGS_CMD (a command string, default: the
# NL-BIOMERO compose logs; set LOGS_CMD="docker logs --tail 20 slurmctld" for Slurm waits), then exits non-zero.
retry() {
  local tries=$1 pause=$2 what=$3; shift 3
  local i err
  for ((i = 1; i <= tries; i++)); do
    if err=$("$@" 2>&1 >/dev/null); then return 0; fi
    sleep "$pause"
  done
  echo "Last error: $(printf '%s' "$err" | tail -n 3)" >&2
  echo "--- logs ---" >&2
  if [ -n "${LOGS_CMD:-}" ]; then bash -c "$LOGS_CMD" >&2 || true; else "${COMPOSE[@]}" logs --tail 20 >&2 || true; fi
  die "timed out after $((tries * pause))s waiting for: $what"
}

(cd "$SLURM_DIR" && docker compose -f docker-compose-from-dockerhub.yml up -d)
LOGS_CMD="docker logs --tail 20 slurmctld" retry 30 4 "slurmctld authorized_keys" docker exec slurmctld test -f /home/slurm/.ssh/authorized_keys
docker exec slurmctld bash -c \
  "chown -R slurm:slurm /home/slurm/.ssh && chmod 700 /home/slurm/.ssh && chmod 600 /home/slurm/.ssh/authorized_keys"

"${COMPOSE[@]}" up -d database database-biomero omeroserver omeroworker-1 biomeroworker omeroweb

omero_exec() { "${COMPOSE[@]}" exec -T omeroserver "$OMERO" "$@"; }
if ! retry 60 10 "OMERO login (first start initialises the database)" \
     omero_exec login -s localhost -u root -w omero; then
  exit 1
fi

# Example data: BBBC039 (CC0). The first N image files of the zip listing, sorted by name:
# a mixed set of wells, not the fields of one well.
mkdir -p "$DEMO_DIR"
if ! ls "$DEMO_DIR"/.imported-* >/dev/null 2>&1 || [ "$(ls "$DEMO_DIR"/.imported-* | wc -l)" -lt "$N_IMAGES" ]; then
  curl -fsSL -o /tmp/bbbc039.zip https://data.broadinstitute.org/bbbc/BBBC039/images.zip
  mapfile -t FILES < <(unzip -Z1 /tmp/bbbc039.zip | grep -E '^images/.+\.tif$' | sort | sed -n "1,${N_IMAGES}p")
  [ "${#FILES[@]}" -gt 0 ] || die "no .tif files found in the BBBC039 images.zip listing"
  unzip -j -o -q /tmp/bbbc039.zip "${FILES[@]}" -d "$DEMO_DIR"
  rm -f /tmp/bbbc039.zip
  for entry in "${FILES[@]}"; do
    name=$(basename "$entry")
    # Marker per file: a re-run after a partial failure does not import duplicates.
    [ -f "$DEMO_DIR/.imported-$name" ] && continue
    omero_exec import -s localhost -u root -w omero \
      -T "Dataset:name:BBBC039 nuclei" "/data/codespaces-demo/$name"
    touch "$DEMO_DIR/.imported-$name"
  done
fi

# Final checks: OMERO.web answers and the worker reaches Slurm over SSH.
retry 30 10 "OMERO.web on port 4080" curl -fsS -o /dev/null http://localhost:4080/webclient/login/
# The worker has no container_name: address it as a compose service.
LOGS_CMD="docker logs --tail 20 slurmctld" retry 12 10 "SSH from biomeroworker to localslurm and sinfo" \
  "${COMPOSE[@]}" exec -T biomeroworker ssh -o BatchMode=yes localslurm /usr/bin/sinfo
echo "Slurm nodes:"
"${COMPOSE[@]}" exec -T biomeroworker ssh -o BatchMode=yes localslurm /usr/bin/sinfo

if [ -n "${CODESPACE_NAME:-}" ]; then
  URL="https://${CODESPACE_NAME}-4080.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
else
  URL="http://localhost:4080"
fi
echo "OMERO.web is ready: $URL (login root / omero)"

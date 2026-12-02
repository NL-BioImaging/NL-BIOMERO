#!/usr/bin/env bash
# EXPERIMENTAL (NL-BIOMERO#155). Starts Slurm and NL-BIOMERO, imports the example data once.
set -euo pipefail

SLURM_DIR="${SLURM_DIR:-$HOME/NL-BIOMERO-Local-Slurm}"
DEMO_DIR="web/L-Drive/codespaces-demo"
COMPOSE=(docker compose --env-file .env --env-file .devcontainer/demo.env
  -f deployment_scenarios/docker-compose-from-dockerhub.yml
  -f .devcontainer/docker-compose.codespaces.yml)

(cd "$SLURM_DIR" && docker compose -f docker-compose-from-dockerhub.yml up -d)
docker exec slurmctld bash -c \
  "chown -R slurm:slurm /home/slurm/.ssh && chmod 700 /home/slurm/.ssh && chmod 600 /home/slurm/.ssh/authorized_keys" || true

"${COMPOSE[@]}" up -d database database-biomero omeroserver omeroworker-1 biomeroworker omeroweb

# Example data: BBBC039 (CC0), well A02 fields 1-6 of the 200 Hoechst nuclei images, ~0.7 MB each.
if [ ! -f "$DEMO_DIR/.imported" ]; then
  mkdir -p "$DEMO_DIR"
  curl -fsSL -o /tmp/bbbc039.zip https://data.broadinstitute.org/bbbc/BBBC039/images.zip
  unzip -j -o -q /tmp/bbbc039.zip 'images/IXMtest_A02_s[1-6]_*.tif' -d "$DEMO_DIR"
  rm -f /tmp/bbbc039.zip
  # Wait for OMERO to accept logins (first start initialises the database).
  until "${COMPOSE[@]}" exec -T omeroserver /opt/omero/server/venv3/bin/omero login \
        -s localhost -u root -w omero >/dev/null 2>&1; do sleep 10; done
  for f in "$DEMO_DIR"/*.tif; do
    "${COMPOSE[@]}" exec -T omeroserver /opt/omero/server/venv3/bin/omero import \
      -s localhost -u root -w omero -T "Dataset:name:BBBC039 nuclei" "/data/codespaces-demo/$(basename "$f")"
  done
  touch "$DEMO_DIR/.imported"
fi
echo "OMERO.web: open the forwarded port 4080, login root / omero."

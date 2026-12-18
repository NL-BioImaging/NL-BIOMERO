#!/usr/bin/env bash
# EXPERIMENTAL (NL-BIOMERO#155). Prepares keys and the Local-Slurm checkout, then pulls images.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
HERE=.devcontainer/codespaces-demo

SLURM_DIR="${SLURM_DIR:-$HOME/NL-BIOMERO-Local-Slurm}"
# Default branch until NL-BioImaging/NL-BIOMERO-Local-Slurm#3 releases a tag to pin;
# its compose file also uses :latest images (last pushed June 2025).
SLURM_REF="${SLURM_REF:-master}"

# Throwaway SSH key for worker -> Slurm. Never committed; lives in this Codespace only.
mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
[ -f "$HOME/.ssh/id_rsa" ] || ssh-keygen -q -t rsa -b 3072 -N "" -f "$HOME/.ssh/id_rsa"
# Append the alias instead of overwriting an existing config.
if ! grep -q '^Host localslurm' "$HOME/.ssh/config" 2>/dev/null; then
  { echo; cat ssh.config.example; } >> "$HOME/.ssh/config"
fi
chmod 600 "$HOME/.ssh/config"

if [ ! -d "$SLURM_DIR" ]; then
  git clone --depth 1 -b "$SLURM_REF" \
    https://github.com/Cellular-Imaging-Amsterdam-UMC/NL-BIOMERO-Local-Slurm "$SLURM_DIR"
fi
cp "$HOME/.ssh/id_rsa.pub" "$SLURM_DIR/id_rsa.pub"

# Pull now so the first start does not wait on the registry (about 10 GB compressed, upper bound).
(cd "$SLURM_DIR" && docker compose -f docker-compose-from-dockerhub.yml pull)
docker compose --env-file .env --env-file "$HERE/demo.env" \
  -f deployment_scenarios/docker-compose-from-dockerhub.yml \
  -f "$HERE/docker-compose.codespaces.yml" pull \
  database database-biomero omeroserver omeroworker-1 biomeroworker omeroweb

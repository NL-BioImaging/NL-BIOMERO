#!/usr/bin/env bash
# EXPERIMENTAL (NL-BIOMERO#155). Prepares keys and the Local-Slurm checkout, then pulls images.
set -euo pipefail

SLURM_DIR="${SLURM_DIR:-$HOME/NL-BIOMERO-Local-Slurm}"
SLURM_REF="${SLURM_REF:-master}"   # pin to a tag once the Local-Slurm repo has one

# Throwaway SSH key for worker -> Slurm. Never committed; lives in this Codespace only.
mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh"
[ -f "$HOME/.ssh/id_rsa" ] || ssh-keygen -q -t rsa -b 3072 -N "" -f "$HOME/.ssh/id_rsa"
cp "$(dirname "$0")/../ssh.config.example" "$HOME/.ssh/config"

if [ ! -d "$SLURM_DIR" ]; then
  git clone --depth 1 -b "$SLURM_REF" \
    https://github.com/Cellular-Imaging-Amsterdam-UMC/NL-BIOMERO-Local-Slurm "$SLURM_DIR"
fi
cp "$HOME/.ssh/id_rsa.pub" "$SLURM_DIR/id_rsa.pub"

# Pull everything now so the first start does not wait on the registry (~14 GB compressed).
(cd "$SLURM_DIR" && docker compose -f docker-compose-from-dockerhub.yml pull)
docker compose --env-file .env --env-file .devcontainer/demo.env \
  -f deployment_scenarios/docker-compose-from-dockerhub.yml \
  -f .devcontainer/docker-compose.codespaces.yml pull \
  database database-biomero omeroserver omeroworker-1 biomeroworker omeroweb

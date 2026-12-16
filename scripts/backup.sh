#!/usr/bin/env bash
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
#
# Backup of an NL-BIOMERO deployment: online dumps of its PostgreSQL databases,
# the OMERO repository without caches and an allowlist of recovery material,
# written as one checksummed set. Everything site-specific is in the config
# file; see docs/sysadmin/backup-restore.rst and scripts/backup.conf.example.
#
# Usage:
#   backup.sh run     --config FILE            write one backup set
#   backup.sh verify  --config FILE [--set DIR] check a set (default: the newest)
#   backup.sh install --config FILE [--user] [--remove]
#                                              install or remove the nightly timer
set -Eeuo pipefail

readonly CONFIG_KEYS=(CONTAINER_ENGINE COMPOSE_DIR BACKUP_DIR DATABASES OMERO_DATA OMERO_EXCLUDES
  METABASE_H2_DIR METABASE_CONTAINER OMERO_SERVER RECOVERY_FILES MAX_AGE_HOURS ON_CALENDAR)
readonly DEFAULT_CONTAINER_ENGINE=docker
readonly DEFAULT_OMERO_EXCLUDES="BioFormatsCache FullText"
readonly DEFAULT_METABASE_CONTAINER=metabase
readonly DEFAULT_MAX_AGE_HOURS=26
readonly DEFAULT_ON_CALENDAR="*-*-* 02:30:00"
# Container, database, user and label names. They reach command lines, so
# nothing outside this pattern is accepted.
readonly NAME_PATTERN='^[A-Za-z_][A-Za-z0-9_.-]*$'
# Paths are written into systemd units and space-separated lists, so no
# whitespace, quotes or "%" (a systemd specifier).
readonly PATH_PATTERN='^[A-Za-z0-9_.@/+-]+$'
readonly CALENDAR_PATTERN='^[A-Za-z0-9*:,./ ~-]+$'
readonly SET_NAME_PATTERN='^[0-9]{8}T[0-9]{6}Z$'
readonly TAR_ATTEMPTS=3
readonly TAR_CHANGED_MESSAGE='^tar: .+: file changed as we read it$'
readonly UNIT_NAME=nl-biomero-backup
readonly SYSTEM_UNIT_DIR=/etc/systemd/system
readonly OMERO_ARCHIVE=omero-files.tar.gz
readonly METABASE_ARCHIVE=metabase-h2.tar.gz
readonly RECOVERY_ARCHIVE=recovery-material.tar.gz
# OMERO's own configuration (passwords included) travels only inside the
# recovery archive, under this name; the omero CLI path is the one of the
# openmicroscopy/omero-server image.
readonly OMERO_CONFIG_MEMBER=omero.config
readonly OMERO_CLI=/opt/omero/server/venv3/bin/omero
readonly MANIFEST=manifest.txt
readonly CHECKSUMS=SHA256SUMS
readonly COMPLETE_MARKER=COMPLETE
readonly FAILED_MARKER=FAILED

declare -A CONFIG=()
CONFIG_DIR=""
SET_DIR=""
CURRENT_STEP="start"
MANIFEST_LINES=()

log() {
  local level="$1"
  shift
  printf '%s %-5s %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${level}" "$*" >&2
}

die() {
  log ERROR "$*"
  exit 1
}

usage() {
  sed -n '/^# Usage:/,/^set /p' "$0" | sed '$d; s/^# \{0,1\}//' >&2
  exit 2
}

file_bytes() {
  stat -c %s "$1"
}

# --- configuration --------------------------------------------------------

is_known_key() {
  local key="$1" known
  for known in "${CONFIG_KEYS[@]}"; do
    [[ "${key}" == "${known}" ]] && return 0
  done
  return 1
}

strip_quotes() {
  local value="$1"
  if [[ "${value}" =~ ^\"(.*)\"$ || "${value}" =~ ^\'(.*)\'$ ]]; then
    value="${BASH_REMATCH[1]}"
  fi
  printf '%s' "${value}"
}

# The file is parsed, never sourced: only KEY=value lines with known keys.
parse_config() {
  local config_file="$1" line line_number=0 key value
  [[ -f "${config_file}" ]] || die "config file not found: ${config_file}"
  CONFIG_DIR="$(cd "$(dirname "${config_file}")" && pwd)"
  while IFS= read -r line || [[ -n "${line}" ]]; do
    line_number=$((line_number + 1))
    line="${line%$'\r'}"
    [[ "${line}" =~ ^[[:space:]]*(#|$) ]] && continue
    [[ "${line}" =~ ^([A-Z][A-Z0-9_]*)=(.*)$ ]] || die "config line ${line_number} is not KEY=value"
    key="${BASH_REMATCH[1]}"
    value="$(strip_quotes "$(printf '%s' "${BASH_REMATCH[2]}" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')")"
    is_known_key "${key}" || die "config line ${line_number}: unknown key ${key}"
    [[ -z "${CONFIG[${key}]+set}" ]] || die "config line ${line_number}: ${key} is set twice"
    CONFIG["${key}"]="${value}"
  done <"${config_file}"
  apply_defaults
  validate_config
  log DEBUG "config ${config_file}: ${#CONFIG[@]} keys read"
}

apply_defaults() {
  : "${CONFIG[CONTAINER_ENGINE]:=${DEFAULT_CONTAINER_ENGINE}}"
  : "${CONFIG[OMERO_EXCLUDES]:=${DEFAULT_OMERO_EXCLUDES}}"
  : "${CONFIG[METABASE_CONTAINER]:=${DEFAULT_METABASE_CONTAINER}}"
  : "${CONFIG[MAX_AGE_HOURS]:=${DEFAULT_MAX_AGE_HOURS}}"
  : "${CONFIG[ON_CALENDAR]:=${DEFAULT_ON_CALENDAR}}"
  local key
  for key in COMPOSE_DIR BACKUP_DIR DATABASES OMERO_DATA METABASE_H2_DIR OMERO_SERVER RECOVERY_FILES; do
    : "${CONFIG[${key}]:=}"
  done
}

require_name() {
  local what="$1" name="$2"
  [[ "${name}" =~ ${NAME_PATTERN} ]] || die "invalid ${what} '${name}': use letters, digits, _ . -"
}

# Relative paths are resolved against the directory of the config file.
resolve_path() {
  local key="$1" path="$2"
  [[ "${path}" == /* ]] || path="${CONFIG_DIR}/${path}"
  require_safe_path "${key}" "${path}"
  printf '%s' "${path}"
}

require_safe_path() {
  local what="$1" path="$2"
  [[ "${path}" =~ ${PATH_PATTERN} ]] || die "invalid path in ${what} '${path}': use letters, digits, _ . @ / + -"
}

validate_config() {
  local engine="${CONFIG[CONTAINER_ENGINE]}" entry label container user dbname extra item resolved=()
  [[ "${engine}" == docker || "${engine}" == podman ]] || die "CONTAINER_ENGINE must be docker or podman"
  [[ -n "${CONFIG[BACKUP_DIR]}" ]] || die "BACKUP_DIR is required"
  CONFIG[BACKUP_DIR]="$(resolve_path BACKUP_DIR "${CONFIG[BACKUP_DIR]}")"
  if [[ -n "${CONFIG[COMPOSE_DIR]}" ]]; then
    CONFIG[COMPOSE_DIR]="$(resolve_path COMPOSE_DIR "${CONFIG[COMPOSE_DIR]}")"
  fi
  [[ -n "${CONFIG[DATABASES]}" ]] || die "DATABASES is required (label:container:user:dbname ...)"
  local -A seen_labels=()
  for entry in ${CONFIG[DATABASES]}; do
    IFS=: read -r label container user dbname extra <<<"${entry}"
    [[ -n "${dbname}" && -z "${extra}" ]] || die "DATABASES entry '${entry}' is not label:container:user:dbname"
    require_name "database label" "${label}"
    require_name "container" "${container}"
    require_name "database user" "${user}"
    require_name "database name" "${dbname}"
    [[ -z "${seen_labels[${label}]+set}" ]] || die "DATABASES label '${label}' is used twice"
    seen_labels["${label}"]=1
  done
  if [[ "${CONFIG[OMERO_DATA]}" == */* ]]; then
    CONFIG[OMERO_DATA]="$(resolve_path OMERO_DATA "${CONFIG[OMERO_DATA]}")"
  elif [[ -n "${CONFIG[OMERO_DATA]}" ]]; then
    require_name "volume" "${CONFIG[OMERO_DATA]}"
  fi
  for item in ${CONFIG[OMERO_EXCLUDES]}; do require_name "OMERO_EXCLUDES entry" "${item}"; done
  if [[ -n "${CONFIG[METABASE_H2_DIR]}" ]]; then
    CONFIG[METABASE_H2_DIR]="$(resolve_path METABASE_H2_DIR "${CONFIG[METABASE_H2_DIR]}")"
  fi
  require_name "container" "${CONFIG[METABASE_CONTAINER]}"
  [[ -z "${CONFIG[OMERO_SERVER]}" ]] || require_name "container" "${CONFIG[OMERO_SERVER]}"
  for item in ${CONFIG[RECOVERY_FILES]}; do resolved+=("$(resolve_path RECOVERY_FILES "${item}")"); done
  CONFIG[RECOVERY_FILES]="${resolved[*]}"
  [[ "${CONFIG[MAX_AGE_HOURS]}" =~ ^[1-9][0-9]*$ ]] || die "MAX_AGE_HOURS must be a positive whole number"
  [[ "${CONFIG[ON_CALENDAR]}" =~ ${CALENDAR_PATTERN} ]] || die "ON_CALENDAR '${CONFIG[ON_CALENDAR]}' is not a calendar expression"
}

# --- containers -----------------------------------------------------------

engine() {
  "${CONFIG[CONTAINER_ENGINE]}" "$@"
}

# With COMPOSE_DIR the configured names are Compose services; without it they
# are container names.
container_id() {
  local name="$1" id
  if [[ -z "${CONFIG[COMPOSE_DIR]}" ]]; then
    printf '%s' "${name}"
    return
  fi
  id="$(engine compose --project-directory "${CONFIG[COMPOSE_DIR]}" ps -a -q "${name}" 2>/dev/null | head -n 1)" || true
  printf '%s' "${id}"
}

# Prints true or false, or nothing when the container cannot be found or
# inspected, so callers can refuse what they cannot confirm.
container_running_state() {
  local id
  id="$(container_id "$1")"
  [[ -n "${id}" ]] || return 0
  engine inspect --format '{{.State.Running}}' "${id}" 2>/dev/null || true
}

exec_in() {
  local name="$1" id
  shift
  id="$(container_id "${name}")"
  [[ -n "${id}" ]] || die "no container for ${name}"
  engine exec -i "${id}" "$@"
}

dump_is_readable() {
  local container="$1" dump="$2"
  exec_in "${container}" pg_restore --list <"${dump}" >/dev/null
}

# --- run ------------------------------------------------------------------

record_component() {
  MANIFEST_LINES+=("component: $*")
}

# Runs on every exit of `run`: a set without COMPLETE gets FAILED, naming the
# step, so verify and later tools never take it for a usable set.
mark_failed_on_exit() {
  local status=$?
  # The configuration snapshot holds passwords; it never stays outside the archive.
  [[ -z "${SET_DIR}" ]] || rm -f "${SET_DIR}/${OMERO_CONFIG_MEMBER}"
  if [[ -n "${SET_DIR}" && ! -e "${SET_DIR}/${COMPLETE_MARKER}" ]]; then
    printf 'step: %s\nexit_status: %s\n' "${CURRENT_STEP}" "${status}" >"${SET_DIR}/${FAILED_MARKER}"
    log ERROR "backup failed in step '${CURRENT_STEP}'; incomplete set kept for inspection: ${SET_DIR}"
  fi
}

create_set_dir() {
  CURRENT_STEP="create set"
  local backup_dir="${CONFIG[BACKUP_DIR]}"
  if [[ ! -d "${backup_dir}" ]]; then
    log INFO "creating backup directory ${backup_dir}"
    mkdir -p "${backup_dir}"
    chmod 700 "${backup_dir}"
  fi
  local set_dir
  set_dir="${backup_dir}/$(date -u +%Y%m%dT%H%M%SZ)"
  # mkdir fails when another run already started this second; SET_DIR is set
  # only afterwards, so that run's set is never marked FAILED by this one.
  mkdir -m 700 "${set_dir}" || die "cannot create set ${set_dir} (another run in the same second?)"
  SET_DIR="${set_dir}"
  log INFO "writing backup set ${SET_DIR}"
}

dump_databases() {
  local entry label container user dbname dump pg_version
  for entry in ${CONFIG[DATABASES]}; do
    IFS=: read -r label container user dbname <<<"${entry}"
    CURRENT_STEP="dump ${label}"
    dump="${SET_DIR}/${label}.pg_dump"
    log INFO "dump ${label}: start (database ${dbname} in ${container})"
    exec_in "${container}" pg_dump -U "${user}" -Fc "${dbname}" >"${dump}"
    [[ -s "${dump}" ]] || die "dump ${label} is empty"
    dump_is_readable "${container}" "${dump}" || die "dump ${label} cannot be listed by pg_restore"
    pg_version="$(exec_in "${container}" pg_dump --version </dev/null)"
    log INFO "dump ${label}: done, $(file_bytes "${dump}") bytes"
    record_component "${label}.pg_dump included (${dbname}, ${pg_version})"
  done
}

omero_repository_dir() {
  local data="${CONFIG[OMERO_DATA]}"
  if [[ "${data}" == /* ]]; then
    printf '%s' "${data}"
  else
    log DEBUG "OMERO_DATA ${data} is a volume name; reading its mount point"
    engine volume inspect --format '{{.Mountpoint}}' "${data}"
  fi
}

# GNU tar exits 1 with "file changed as we read it" when OMERO writes during
# the archive. Only that case is retried; any other error stops the run.
tar_failed_only_on_changed_files() {
  local status="$1" diagnostics="$2"
  [[ "${status}" -eq 1 && -s "${diagnostics}" ]] || return 1
  ! grep -Evq "${TAR_CHANGED_MESSAGE}" "${diagnostics}"
}

archive_omero_repository() {
  CURRENT_STEP="archive OMERO repository"
  if [[ -z "${CONFIG[OMERO_DATA]}" ]]; then
    log DEBUG "OMERO_DATA not set: repository not archived"
    record_component "${OMERO_ARCHIVE} skipped (OMERO_DATA not set)"
    return
  fi
  local repository archive="${SET_DIR}/${OMERO_ARCHIVE}" excludes=() name attempt status diagnostics
  repository="$(omero_repository_dir)"
  [[ -d "${repository}" ]] || die "OMERO repository ${repository} is not a readable directory"
  for name in ${CONFIG[OMERO_EXCLUDES]}; do excludes+=("--exclude=./${name}"); done
  for ((attempt = 1; attempt <= TAR_ATTEMPTS; attempt++)); do
    diagnostics="${SET_DIR}/omero-files.attempt-${attempt}.stderr"
    log INFO "archive OMERO repository: start, attempt ${attempt}/${TAR_ATTEMPTS} (${repository}, excluding ${CONFIG[OMERO_EXCLUDES]})"
    status=0
    LC_ALL=C tar -C "${repository}" --anchored "${excludes[@]}" -czf "${archive}" . 2>"${diagnostics}" || status=$?
    if [[ "${status}" -eq 0 ]]; then
      [[ -s "${diagnostics}" ]] || rm -f "${diagnostics}"
      log INFO "archive OMERO repository: done, $(file_bytes "${archive}") bytes"
      record_component "${OMERO_ARCHIVE} included (live, without ${CONFIG[OMERO_EXCLUDES]})"
      return
    fi
    tar_failed_only_on_changed_files "${status}" "${diagnostics}" ||
      die "archive OMERO repository failed (tar exit ${status}); see ${diagnostics}"
    log WARN "OMERO repository changed during attempt ${attempt}/${TAR_ATTEMPTS}; retrying while attempts remain"
  done
  die "OMERO repository kept changing during ${TAR_ATTEMPTS} attempts"
}

# An H2 file copied while Metabase has it open can be corrupt, so a running
# Metabase is refused rather than archived.
archive_metabase_h2() {
  CURRENT_STEP="archive Metabase H2"
  local h2_dir="${CONFIG[METABASE_H2_DIR]}" container="${CONFIG[METABASE_CONTAINER]}"
  local archive="${SET_DIR}/${METABASE_ARCHIVE}"
  if [[ -z "${h2_dir}" ]]; then
    log DEBUG "METABASE_H2_DIR not set: Metabase H2 not archived"
    record_component "${METABASE_ARCHIVE} skipped (METABASE_H2_DIR not set)"
    return
  fi
  [[ -d "${h2_dir}" ]] || die "METABASE_H2_DIR ${h2_dir} is not a directory"
  # Fails closed: only a container confirmed stopped allows the copy.
  case "$(container_running_state "${container}")" in
    false) ;;
    true) die "Metabase (${container}) is running, so its H2 database cannot be copied safely. Stop ${container} for this run, or remove METABASE_H2_DIR from the config to leave Metabase out." ;;
    *) die "cannot confirm that Metabase (${container}) is stopped: no such container. Check METABASE_CONTAINER, and stop Metabase with 'stop', not 'down'." ;;
  esac
  log INFO "archive Metabase H2: start (${h2_dir}; ${container} is stopped)"
  tar -C "${h2_dir}" -czf "${archive}" .
  log INFO "archive Metabase H2: done, $(file_bytes "${archive}") bytes"
  record_component "${METABASE_ARCHIVE} included (${container} stopped)"
}

# Writes `omero config get --show-password` of OMERO_SERVER into the set
# directory (0600 under umask 077) for the recovery archive. The values are
# never logged; only the number of properties is.
capture_omero_config() {
  CURRENT_STEP="capture OMERO configuration"
  local snapshot="${SET_DIR}/${OMERO_CONFIG_MEMBER}" count
  log INFO "capture OMERO configuration: start (${CONFIG[OMERO_SERVER]})"
  exec_in "${CONFIG[OMERO_SERVER]}" "${OMERO_CLI}" config get --show-password </dev/null >"${snapshot}" ||
    die "omero config get failed in ${CONFIG[OMERO_SERVER]}"
  [[ -s "${snapshot}" ]] || die "omero config get in ${CONFIG[OMERO_SERVER]} returned no properties"
  count="$(wc -l <"${snapshot}")"
  log INFO "capture OMERO configuration: done, ${count} properties"
  record_component "${OMERO_CONFIG_MEMBER} included in ${RECOVERY_ARCHIVE} (from ${CONFIG[OMERO_SERVER]}, ${count} properties)"
}

archive_recovery_material() {
  CURRENT_STEP="archive recovery material"
  local archive="${SET_DIR}/${RECOVERY_ARCHIVE}" members=() item count
  if [[ -z "${CONFIG[RECOVERY_FILES]}" ]]; then
    log WARN "RECOVERY_FILES not set: no .env, SSH or BIOMERO config in this set"
  fi
  if [[ -z "${CONFIG[OMERO_SERVER]}" ]]; then
    log WARN "OMERO_SERVER not set: OMERO's own configuration is not in this set"
    record_component "${OMERO_CONFIG_MEMBER} skipped (OMERO_SERVER not set)"
  fi
  if [[ -z "${CONFIG[RECOVERY_FILES]}${CONFIG[OMERO_SERVER]}" ]]; then
    record_component "${RECOVERY_ARCHIVE} skipped (RECOVERY_FILES and OMERO_SERVER not set)"
    return
  fi
  # The allowlist states what a restore needs, so a missing entry fails the run.
  for item in ${CONFIG[RECOVERY_FILES]}; do
    [[ -e "${item}" ]] || die "RECOVERY_FILES entry ${item} does not exist"
    members+=(-C / "${item#/}")
  done
  if [[ -n "${CONFIG[OMERO_SERVER]}" ]]; then
    capture_omero_config
    CURRENT_STEP="archive recovery material"
    members+=(-C "${SET_DIR}" "${OMERO_CONFIG_MEMBER}")
  fi
  log INFO "archive recovery material: start (${CONFIG[RECOVERY_FILES]:-no files} ${CONFIG[OMERO_SERVER]:+and OMERO configuration})"
  tar -czf "${archive}" "${members[@]}"
  rm -f "${SET_DIR}/${OMERO_CONFIG_MEMBER}"
  chmod 600 "${archive}"
  count="$(tar -tzf "${archive}" | wc -l)"
  log INFO "archive recovery material: done, ${count} entries, $(file_bytes "${archive}") bytes"
  record_component "${RECOVERY_ARCHIVE} included (${CONFIG[RECOVERY_FILES]:-no files}${CONFIG[OMERO_SERVER]:+ and ${OMERO_CONFIG_MEMBER}})"
}

# Component versions come from the *_VERSION lines of allowlisted .env files;
# no other value is copied, so no secret reaches the manifest.
recovery_versions() {
  local item
  for item in ${CONFIG[RECOVERY_FILES]}; do
    [[ "$(basename "${item}")" == .env && -f "${item}" ]] || continue
    grep -hE '^[A-Z0-9_]+_VERSION=' "${item}" | sed 's/[[:space:]]*#.*$//; s/^/version: /' || true
  done
}

write_manifest() {
  CURRENT_STEP="write manifest"
  local manifest="${SET_DIR}/${MANIFEST}" script_sha256
  script_sha256="$(sha256sum "$0" | cut -d' ' -f1)"
  {
    printf 'created_utc: %s\n' "$(basename "${SET_DIR}")"
    printf 'script_sha256: %s\n' "${script_sha256}"
    printf 'consistency: online (each dump is consistent in itself; file archives are live copies)\n'
    printf '%s\n' "${MANIFEST_LINES[@]}"
    recovery_versions
  } >"${manifest}"
  log INFO "manifest: $(wc -l <"${manifest}") lines"
}

write_checksums() {
  CURRENT_STEP="write checksums"
  local files=() path
  for path in "${SET_DIR}"/*.pg_dump "${SET_DIR}"/*.tar.gz "${SET_DIR}/${MANIFEST}"; do
    [[ -e "${path}" ]] && files+=("$(basename "${path}")")
  done
  log INFO "checksums: start, ${#files[@]} files"
  (cd "${SET_DIR}" && sha256sum -- "${files[@]}" >"${CHECKSUMS}" && sha256sum --quiet -c "${CHECKSUMS}")
  log INFO "checksums: done, ${#files[@]} files verified"
}

set_lists_file() {
  local set_dir="$1" name="$2"
  # sha256sum marks files read in binary mode with "*" before the name.
  awk -v name="${name}" '{ sub(/^\*/, "", $2) } $2 == name { found = 1 } END { exit !found }' "${set_dir}/${CHECKSUMS}"
}

command_run() {
  umask 077
  trap mark_failed_on_exit EXIT
  trap 'exit 143' TERM INT
  log INFO "backup run: start (consistency online)"
  create_set_dir
  # Dumps first, then the repository: the order OMERO documents.
  dump_databases
  archive_omero_repository
  archive_metabase_h2
  archive_recovery_material
  write_manifest
  write_checksums
  touch "${SET_DIR}/${COMPLETE_MARKER}"
  log INFO "backup run: done, $(du -sb "${SET_DIR}" | cut -f1) bytes in ${SET_DIR}"
}

# --- verify ---------------------------------------------------------------

# Set names are UTC timestamps, so the last one in glob order is the newest.
newest_set() {
  local path newest=""
  for path in "${CONFIG[BACKUP_DIR]}"/*/; do
    path="${path%/}"
    [[ "$(basename "${path}")" =~ ${SET_NAME_PATTERN} ]] && newest="${path}"
  done
  printf '%s' "${newest}"
}

expected_files() {
  local entry
  for entry in ${CONFIG[DATABASES]}; do printf '%s.pg_dump\n' "${entry%%:*}"; done
  [[ -z "${CONFIG[OMERO_DATA]}" ]] || printf '%s\n' "${OMERO_ARCHIVE}"
  [[ -z "${CONFIG[METABASE_H2_DIR]}" ]] || printf '%s\n' "${METABASE_ARCHIVE}"
  [[ -z "${CONFIG[RECOVERY_FILES]}${CONFIG[OMERO_SERVER]}" ]] || printf '%s\n' "${RECOVERY_ARCHIVE}"
  printf '%s\n' "${MANIFEST}"
}

# Read-only: lists the dumps and archives without restoring or extracting.
command_verify() {
  local set_dir="$1" failures=0 name entry label container listing age_hours max_age_hours="${CONFIG[MAX_AGE_HOURS]}"
  [[ -n "${set_dir}" ]] || set_dir="$(newest_set)"
  [[ -n "${set_dir}" && -d "${set_dir}" ]] || die "FAIL: no backup set in ${CONFIG[BACKUP_DIR]}"
  log INFO "verify: start (${set_dir})"
  [[ ! -e "${set_dir}/${FAILED_MARKER}" ]] || die "FAIL: set is marked FAILED ($(tr '\n' ' ' <"${set_dir}/${FAILED_MARKER}"))"
  [[ -e "${set_dir}/${COMPLETE_MARKER}" ]] || die "FAIL: set has no COMPLETE marker (interrupted or still running)"
  (cd "${set_dir}" && sha256sum --quiet -c "${CHECKSUMS}") || die "FAIL: checksums do not match"
  log INFO "PASS: checksums match"
  while IFS= read -r name; do
    if set_lists_file "${set_dir}" "${name}"; then
      log INFO "PASS: ${name} present"
    else
      log ERROR "FAIL: ${name} missing from the set"
      failures=$((failures + 1))
    fi
  done < <(expected_files)
  for entry in ${CONFIG[DATABASES]}; do
    IFS=: read -r label container _ <<<"${entry}"
    [[ -f "${set_dir}/${label}.pg_dump" ]] || continue
    if dump_is_readable "${container}" "${set_dir}/${label}.pg_dump"; then
      log INFO "PASS: ${label}.pg_dump readable by pg_restore"
    else
      log ERROR "FAIL: ${label}.pg_dump cannot be listed by pg_restore"
      failures=$((failures + 1))
    fi
  done
  for name in "${set_dir}"/*.tar.gz; do
    [[ -e "${name}" ]] || continue
    if tar -tzf "${name}" >/dev/null; then
      log INFO "PASS: $(basename "${name}") readable"
    else
      log ERROR "FAIL: $(basename "${name}") is not a readable archive"
      failures=$((failures + 1))
    fi
  done
  if [[ -n "${CONFIG[OMERO_SERVER]}" && -f "${set_dir}/${RECOVERY_ARCHIVE}" ]]; then
    # The listing is read whole first: grep -q on a pipe can stop tar early,
    # which pipefail would report as a failure.
    listing="$(tar -tzf "${set_dir}/${RECOVERY_ARCHIVE}" 2>/dev/null)" || listing=""
    if grep -qx "${OMERO_CONFIG_MEMBER}" <<<"${listing}"; then
      log INFO "PASS: ${OMERO_CONFIG_MEMBER} in ${RECOVERY_ARCHIVE}"
    else
      log ERROR "FAIL: ${OMERO_CONFIG_MEMBER} missing from ${RECOVERY_ARCHIVE}"
      failures=$((failures + 1))
    fi
  fi
  age_hours=$((($(date +%s) - $(stat -c %Y "${set_dir}/${COMPLETE_MARKER}")) / 3600))
  if ((age_hours <= max_age_hours)); then
    log INFO "PASS: set is ${age_hours}h old (limit ${max_age_hours}h)"
  else
    log ERROR "FAIL: set is ${age_hours}h old, older than ${max_age_hours}h"
    failures=$((failures + 1))
  fi
  ((failures == 0)) || die "verify: ${failures} check(s) failed for ${set_dir}"
  log INFO "verify: done, set ${set_dir} is complete"
}

# --- install --------------------------------------------------------------

write_units() {
  local unit_dir="$1" user_mode="$2" script config_file="$3" mounts after=""
  script="$(readlink -f "$0")"
  require_safe_path "the script location" "${script}"
  mounts="${CONFIG[BACKUP_DIR]}"
  [[ "${CONFIG[OMERO_DATA]}" != /* ]] || mounts+=" ${CONFIG[OMERO_DATA]}"
  # A system unit waits for the engine's daemon, so a catch-up run after boot
  # does not start before the containers can run.
  [[ "${user_mode}" == true || "${CONFIG[CONTAINER_ENGINE]}" != docker ]] || after="After=docker.service"
  mkdir -p "${unit_dir}"
  cat >"${unit_dir}/${UNIT_NAME}.service" <<EOF
[Unit]
Description=NL-BIOMERO backup
RequiresMountsFor=${mounts}
${after}

[Service]
Type=oneshot
ExecStart=${script} run --config ${config_file}
EOF
  cat >"${unit_dir}/${UNIT_NAME}.timer" <<EOF
[Unit]
Description=NL-BIOMERO nightly backup

[Timer]
OnCalendar=${CONFIG[ON_CALENDAR]}
Persistent=true

[Install]
WantedBy=timers.target
EOF
  log INFO "wrote ${UNIT_NAME}.service and ${UNIT_NAME}.timer in ${unit_dir}"
}

command_install() {
  local config_file="$1" user_mode="$2" remove="$3" unit_dir="${SYSTEM_UNIT_DIR}" systemctl=(systemctl)
  if [[ "${user_mode}" == true ]]; then
    unit_dir="${XDG_CONFIG_HOME:-${HOME}/.config}/systemd/user"
    systemctl+=(--user)
  fi
  if [[ "${remove}" == true ]]; then
    log INFO "removing ${UNIT_NAME} units from ${unit_dir}"
    "${systemctl[@]}" disable --now "${UNIT_NAME}.timer" || log WARN "timer was not enabled"
    rm -f "${unit_dir}/${UNIT_NAME}.service" "${unit_dir}/${UNIT_NAME}.timer"
    "${systemctl[@]}" daemon-reload
    return
  fi
  require_safe_path "the config location" "${config_file}"
  write_units "${unit_dir}" "${user_mode}" "${config_file}"
  "${systemctl[@]}" daemon-reload
  "${systemctl[@]}" enable --now "${UNIT_NAME}.timer"
  log INFO "enabled ${UNIT_NAME}.timer (${CONFIG[ON_CALENDAR]}, catch-up after downtime)"
}

# --- main -----------------------------------------------------------------

main() {
  local command="${1:-}" config_file="" set_dir="" user_mode=false remove=false
  [[ -n "${command}" ]] || usage
  shift
  while (($#)); do
    case "$1" in
      --config) config_file="${2:-}"; shift 2 ;;
      --set) set_dir="${2:-}"; shift 2 ;;
      --user) user_mode=true; shift ;;
      --remove) remove=true; shift ;;
      *) log ERROR "unknown option $1"; usage ;;
    esac
  done
  [[ -n "${config_file}" ]] || usage
  parse_config "${config_file}"
  config_file="${CONFIG_DIR}/$(basename "${config_file}")"
  case "${command}" in
    run) command_run ;;
    verify) command_verify "${set_dir}" ;;
    install) command_install "${config_file}" "${user_mode}" "${remove}" ;;
    *) usage ;;
  esac
}

main "$@"

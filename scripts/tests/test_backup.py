# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Offline tests for scripts/backup.sh.

A fake container engine, systemctl and (where needed) tar on PATH stand in for
the real tools, so no container, database or systemd is used. The fake engine
answers pg_dump with a stream that starts with the custom-format magic
("PGDMP") and its pg_restore --list accepts only such a stream, as the real
tools do.
"""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "backup.sh"
RUN_TIMEOUT_SECONDS = 60

FAKE_ENGINE = r"""#!/usr/bin/env bash
# Fake docker/podman. State files in $FAKE_STATE: running-<id>, missing-<service>,
# fail-dump-<db>, empty-dump-<db>, bad-dump-<db>, fail-omero-config, empty-omero-config.
echo "$*" >>"$FAKE_STATE/engine-calls"
case "$1" in
  compose)
    service="${@: -1}"
    [[ -e "$FAKE_STATE/missing-$service" ]] || echo "id-$service"
    ;;
  inspect)
    id="${@: -1}"
    if [[ -e "$FAKE_STATE/running-$id" ]]; then echo true; else echo false; fi
    ;;
  volume)
    echo "$FAKE_VOLUMES/${@: -1}"
    ;;
  exec)
    shift 3  # exec -i <id>
    tool="$1"; shift
    if [[ "$tool" == pg_dump && "$1" == --version ]]; then
      echo "pg_dump (PostgreSQL) 16.4"
    elif [[ "$tool" == pg_dump ]]; then
      db="${@: -1}"
      [[ -e "$FAKE_STATE/fail-dump-$db" ]] && { echo "pg_dump: connection failed" >&2; exit 1; }
      [[ -e "$FAKE_STATE/empty-dump-$db" ]] && exit 0
      [[ -e "$FAKE_STATE/bad-dump-$db" ]] && { echo "not a dump"; exit 0; }
      printf 'PGDMP fake custom-format dump of %s\n' "$db"
    elif [[ "$tool" == /opt/omero/server/venv3/bin/omero && "$*" == "config get --show-password" ]]; then
      [[ -e "$FAKE_STATE/fail-omero-config" ]] && { echo "omero: cannot read config" >&2; exit 1; }
      [[ -e "$FAKE_STATE/empty-omero-config" ]] && exit 0
      printf 'omero.db.pass=db-s3cret\nomero.mail.password=mail-s3cret\nomero.web.public.enabled=true\n'
    elif [[ "$tool" == pg_restore ]]; then
      [[ "$(head -c 5)" == PGDMP ]] || { echo "pg_restore: input file does not appear to be a valid archive" >&2; exit 1; }
    else
      echo "unexpected exec $tool" >&2; exit 99
    fi
    ;;
  *) echo "unexpected engine call $*" >&2; exit 99 ;;
esac
"""

FAKE_SYSTEMCTL = """#!/usr/bin/env bash
echo "$*" >>"$FAKE_STATE/systemctl-calls"
"""

# Wraps the real tar. While $FAKE_STATE/tar-changed-left holds a count above
# zero, a create call archives normally and then reports what GNU tar reports
# when a file changes during reading (exit 1). With tar-fatal it fails at once.
FAKE_TAR = """#!/usr/bin/env bash
real_tar="$REAL_TAR"
if [[ " $* " == *" -czf "* && "$*" == *omero-files.tar.gz* ]]; then
  echo x >>"$FAKE_STATE/tar-create-calls"
  if [[ -e "$FAKE_STATE/tar-fatal" ]]; then
    echo "tar: ./Pixels: Cannot open: Permission denied" >&2; exit 2
  fi
  left=$(cat "$FAKE_STATE/tar-changed-left" 2>/dev/null || echo 0)
  if (( left > 0 )); then
    echo $((left - 1)) >"$FAKE_STATE/tar-changed-left"
    "$real_tar" "$@"
    echo "tar: ./Pixels/1: file changed as we read it" >&2
    exit 1
  fi
fi
exec "$real_tar" "$@"
"""


def write_executable(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class BackupScriptTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="backup-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        write_executable(self.bin / "docker", FAKE_ENGINE)
        write_executable(self.bin / "podman", FAKE_ENGINE)
        write_executable(self.bin / "systemctl", FAKE_SYSTEMCTL)
        self.site = self.tmp / "site"
        self.site.mkdir()
        (self.site / ".env").write_text(
            "NL_BIOMERO_VERSION=1.8.0\nBIOMERO_VERSION=2.9.0 # pinned\nPOSTGRES_PASSWORD=s3cret-value\n")
        (self.site / "web").mkdir()
        (self.site / "web" / "slurm-config.ini").write_text("[SSH]\nhost=localslurm\n")
        self.volumes = self.tmp / "volumes"
        repository = self.volumes / "nl-biomero_omero"
        for directory in ("Pixels", "ManagedRepository/user_0/BioFormatsCache", "BioFormatsCache", "FullText"):
            (repository / directory).mkdir(parents=True)
        (repository / "Pixels" / "1").write_text("pixels")
        (repository / "ManagedRepository" / "user_0" / "BioFormatsCache" / "kept").write_text("not a cache root")
        (repository / "BioFormatsCache" / "cache").write_text("cache")
        (repository / "FullText" / "index").write_text("index")
        self.metabase = self.site / "metabase"
        self.metabase.mkdir()
        (self.metabase / "metabase.db.mv.db").write_text("h2")
        self.backups = self.tmp / "backups"
        self.write_config()

    def write_config(self, extra: str = "", **overrides: str) -> Path:
        values = {
            "CONTAINER_ENGINE": "docker",
            "COMPOSE_DIR": ".",
            "BACKUP_DIR": str(self.backups),
            "DATABASES": "omero:database:omero:omero biomero:database-biomero:biomero:biomero",
            "OMERO_DATA": "nl-biomero_omero",
            "OMERO_SERVER": "omeroserver",
            "RECOVERY_FILES": ".env web/slurm-config.ini",
        }
        values.update(overrides)
        lines = [f"{key}={value}" for key, value in values.items() if value is not None]
        self.config = self.site / "backup.conf"
        self.config.write_text("# test config\n\n" + "\n".join(lines) + "\n" + extra)
        return self.config

    def backup(self, *args: str, path_first: Path = None) -> subprocess.CompletedProcess:
        path = f"{self.bin}:{os.environ['PATH']}"
        if path_first:
            path = f"{path_first}:{path}"
        env = dict(os.environ, PATH=path, FAKE_STATE=str(self.state), FAKE_VOLUMES=str(self.volumes),
                   HOME=str(self.tmp / "home"), XDG_CONFIG_HOME=str(self.tmp / "xdg"))
        return subprocess.run(["bash", str(SCRIPT), *args, "--config", str(self.config)], env=env,
                              capture_output=True, text=True, timeout=RUN_TIMEOUT_SECONDS)

    def sets(self) -> list:
        return sorted(p for p in self.backups.iterdir() if p.is_dir()) if self.backups.exists() else []

    def only_set(self) -> Path:
        sets = self.sets()
        self.assertEqual(len(sets), 1, sets)
        return sets[0]

    def tar_members(self, archive: Path) -> list:
        listing = subprocess.run(["tar", "-tzf", str(archive)], capture_output=True, text=True, check=True)
        return listing.stdout.split()

    def assert_failed_in(self, result: subprocess.CompletedProcess, step: str) -> Path:
        self.assertEqual(result.returncode, 1, result.stderr)
        backup_set = self.only_set()
        self.assertFalse((backup_set / "COMPLETE").exists())
        self.assertIn(f"step: {step}", (backup_set / "FAILED").read_text())
        return backup_set


class RunTests(BackupScriptTestCase):
    def test_run_writes_a_complete_verifiable_set(self):
        result = self.backup("run")
        self.assertEqual(result.returncode, 0, result.stderr)
        backup_set = self.only_set()
        files = sorted(p.name for p in backup_set.iterdir())
        self.assertEqual(files, ["COMPLETE", "SHA256SUMS", "biomero.pg_dump", "manifest.txt",
                                 "omero-files.tar.gz", "omero.pg_dump", "recovery-material.tar.gz"])
        self.assertEqual(stat.S_IMODE(backup_set.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((backup_set / "recovery-material.tar.gz").stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE((backup_set / "omero.pg_dump").stat().st_mode), 0o600)
        checksummed = sorted(line.split()[1] for line in (backup_set / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(checksummed, ["biomero.pg_dump", "manifest.txt", "omero-files.tar.gz",
                                       "omero.pg_dump", "recovery-material.tar.gz"])
        self.assertTrue((backup_set / "omero.pg_dump").read_bytes().startswith(b"PGDMP"))
        verify = self.backup("verify")
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertIn("is complete", verify.stderr)

    def test_dumps_run_inside_the_compose_service_as_the_configured_user(self):
        self.assertEqual(self.backup("run").returncode, 0)
        calls = (self.state / "engine-calls").read_text()
        self.assertIn("ps -a -q database-biomero", calls)
        self.assertIn("exec -i id-database-biomero pg_dump -U biomero -Fc biomero", calls)

    def test_without_compose_dir_names_are_container_names(self):
        self.write_config(COMPOSE_DIR=None, CONTAINER_ENGINE="podman")
        self.assertEqual(self.backup("run").returncode, 0)
        calls = (self.state / "engine-calls").read_text()
        self.assertNotIn("compose", calls)
        self.assertIn("exec -i database pg_dump -U omero -Fc omero", calls)

    def test_repository_archive_leaves_out_the_top_level_caches_only(self):
        self.assertEqual(self.backup("run").returncode, 0)
        members = self.tar_members(self.only_set() / "omero-files.tar.gz")
        self.assertIn("./Pixels/1", members)
        self.assertIn("./ManagedRepository/user_0/BioFormatsCache/kept", members)
        self.assertFalse([m for m in members if m.startswith(("./BioFormatsCache", "./FullText"))], members)

    def test_repository_on_a_host_path(self):
        self.write_config(OMERO_DATA=str(self.volumes / "nl-biomero_omero"))
        self.assertEqual(self.backup("run").returncode, 0)
        self.assertNotIn("volume inspect", (self.state / "engine-calls").read_text())
        self.assertIn("./Pixels/1", self.tar_members(self.only_set() / "omero-files.tar.gz"))

    def test_manifest_states_mode_components_and_versions_without_secrets(self):
        self.assertEqual(self.backup("run").returncode, 0)
        manifest = (self.only_set() / "manifest.txt").read_text()
        self.assertIn("consistency: online", manifest)
        self.assertIn("component: omero.pg_dump included (omero, pg_dump (PostgreSQL) 16.4)", manifest)
        self.assertIn("component: metabase-h2.tar.gz skipped (METABASE_H2_DIR not set)", manifest)
        self.assertIn("version: NL_BIOMERO_VERSION=1.8.0", manifest)
        self.assertIn("version: BIOMERO_VERSION=2.9.0\n", manifest)
        self.assertNotIn("s3cret", manifest)
        self.assertNotIn("PASSWORD", manifest)

    def test_recovery_material_holds_exactly_the_allowlist_and_omero_config(self):
        self.assertEqual(self.backup("run").returncode, 0)
        members = self.tar_members(self.only_set() / "recovery-material.tar.gz")
        relative_site = str(self.site).lstrip("/")
        self.assertEqual(sorted(members), sorted([f"{relative_site}/.env", f"{relative_site}/web/slurm-config.ini",
                                                  "omero.config"]))

    def test_omero_config_is_captured_into_the_recovery_archive_only(self):
        result = self.backup("run")
        self.assertEqual(result.returncode, 0, result.stderr)
        backup_set = self.only_set()
        self.assertIn("exec -i id-omeroserver /opt/omero/server/venv3/bin/omero config get --show-password",
                      (self.state / "engine-calls").read_text())
        self.assertIn("omero.config", self.tar_members(backup_set / "recovery-material.tar.gz"))
        extracted = subprocess.run(["tar", "-xzOf", str(backup_set / "recovery-material.tar.gz"), "omero.config"],
                                   capture_output=True, text=True, check=True).stdout
        self.assertIn("omero.db.pass=db-s3cret", extracted)
        self.assertFalse((backup_set / "omero.config").exists())
        manifest = (backup_set / "manifest.txt").read_text()
        self.assertIn("component: omero.config included in recovery-material.tar.gz (from omeroserver, 3 properties)",
                      manifest)
        for secret in ("db-s3cret", "mail-s3cret"):
            self.assertNotIn(secret, manifest)
            self.assertNotIn(secret, result.stderr)
            self.assertNotIn(secret, result.stdout)

    def test_omero_config_alone_still_writes_the_recovery_archive(self):
        self.write_config(RECOVERY_FILES=None)
        result = self.backup("run")
        self.assertEqual(result.returncode, 0, result.stderr)
        backup_set = self.only_set()
        self.assertEqual(self.tar_members(backup_set / "recovery-material.tar.gz"), ["omero.config"])
        self.assertEqual(stat.S_IMODE((backup_set / "recovery-material.tar.gz").stat().st_mode), 0o600)
        self.assertEqual(self.backup("verify").returncode, 0)

    def test_without_omero_server_the_config_is_skipped(self):
        self.write_config(OMERO_SERVER=None)
        result = self.backup("run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("config get", (self.state / "engine-calls").read_text())
        self.assertIn("OMERO_SERVER not set", result.stderr)
        backup_set = self.only_set()
        self.assertNotIn("omero.config", self.tar_members(backup_set / "recovery-material.tar.gz"))
        self.assertIn("component: omero.config skipped (OMERO_SERVER not set)",
                      (backup_set / "manifest.txt").read_text())

    def test_failing_omero_config_fails_the_run_and_leaves_no_snapshot(self):
        (self.state / "fail-omero-config").touch()
        result = self.backup("run")
        backup_set = self.assert_failed_in(result, "capture OMERO configuration")
        self.assertIn("omero config get failed in omeroserver", result.stderr)
        self.assertFalse((backup_set / "omero.config").exists())

    def test_empty_omero_config_fails_the_run(self):
        (self.state / "empty-omero-config").touch()
        result = self.backup("run")
        backup_set = self.assert_failed_in(result, "capture OMERO configuration")
        self.assertIn("returned no properties", result.stderr)
        self.assertFalse((backup_set / "omero.config").exists())

    def test_missing_omero_server_container_fails(self):
        (self.state / "missing-omeroserver").touch()
        result = self.backup("run")
        self.assert_failed_in(result, "capture OMERO configuration")
        self.assertIn("no container for omeroserver", result.stderr)

    def test_missing_allowlist_entry_fails_the_run(self):
        self.write_config(RECOVERY_FILES=".env web/missing.json")
        result = self.backup("run")
        self.assert_failed_in(result, "archive recovery material")
        self.assertIn("web/missing.json does not exist", result.stderr)

    def test_failing_dump_marks_the_set_failed_and_verify_rejects_it(self):
        (self.state / "fail-dump-biomero").touch()
        self.assert_failed_in(self.backup("run"), "dump biomero")
        verify = self.backup("verify")
        self.assertEqual(verify.returncode, 1)
        self.assertIn("marked FAILED", verify.stderr)

    def test_empty_dump_fails(self):
        (self.state / "empty-dump-omero").touch()
        result = self.backup("run")
        self.assert_failed_in(result, "dump omero")
        self.assertIn("dump omero is empty", result.stderr)

    def test_dump_that_pg_restore_cannot_list_fails(self):
        (self.state / "bad-dump-omero").touch()
        result = self.backup("run")
        self.assert_failed_in(result, "dump omero")
        self.assertIn("cannot be listed by pg_restore", result.stderr)

    def test_missing_container_fails(self):
        (self.state / "missing-database").touch()
        result = self.backup("run")
        self.assert_failed_in(result, "dump omero")
        self.assertIn("no container for database", result.stderr)

    def test_live_metabase_h2_is_refused(self):
        self.write_config(METABASE_H2_DIR="metabase")
        (self.state / "running-id-metabase").touch()
        result = self.backup("run")
        backup_set = self.assert_failed_in(result, "archive Metabase H2")
        self.assertIn("Metabase (metabase) is running", result.stderr)
        self.assertFalse((backup_set / "metabase-h2.tar.gz").exists())

    def test_h2_is_refused_when_metabase_cannot_be_found(self):
        self.write_config(METABASE_H2_DIR="metabase")
        (self.state / "missing-metabase").touch()
        result = self.backup("run")
        backup_set = self.assert_failed_in(result, "archive Metabase H2")
        self.assertIn("cannot confirm that Metabase (metabase) is stopped", result.stderr)
        self.assertFalse((backup_set / "metabase-h2.tar.gz").exists())

    def test_relative_paths_under_an_unsafe_config_directory_are_rejected(self):
        unsafe = self.tmp / "my site"
        unsafe.mkdir()
        self.config = unsafe / "backup.conf"
        self.config.write_text(f"BACKUP_DIR={self.backups}\nDATABASES=omero:database:omero:omero\n"
                               "RECOVERY_FILES=.env\n")
        result = self.backup("run")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("invalid path in RECOVERY_FILES", result.stderr)
        self.assertEqual(self.sets(), [])

    def test_stopped_metabase_h2_is_archived(self):
        self.write_config(METABASE_H2_DIR="metabase", METABASE_CONTAINER="my-metabase")
        result = self.backup("run")
        self.assertEqual(result.returncode, 0, result.stderr)
        backup_set = self.only_set()
        self.assertIn("./metabase.db.mv.db", self.tar_members(backup_set / "metabase-h2.tar.gz"))
        self.assertIn("inspect --format {{.State.Running}} id-my-metabase", (self.state / "engine-calls").read_text())
        self.assertEqual(self.backup("verify").returncode, 0)


class TarRetryTests(BackupScriptTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.tar_bin = self.tmp / "tar-bin"
        self.tar_bin.mkdir()
        write_executable(self.tar_bin / "tar", FAKE_TAR)
        os.environ["REAL_TAR"] = shutil.which("tar")
        self.addCleanup(os.environ.pop, "REAL_TAR", None)

    def tar_create_calls(self) -> int:
        return len((self.state / "tar-create-calls").read_text().splitlines())

    def test_retries_when_files_changed_and_then_succeeds(self):
        (self.state / "tar-changed-left").write_text("2")
        result = self.backup("run", path_first=self.tar_bin)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.tar_create_calls(), 3)
        self.assertIn("changed during attempt 2/3", result.stderr)

    def test_gives_up_after_three_changed_attempts(self):
        (self.state / "tar-changed-left").write_text("5")
        result = self.backup("run", path_first=self.tar_bin)
        self.assert_failed_in(result, "archive OMERO repository")
        self.assertEqual(self.tar_create_calls(), 3)

    def test_other_tar_errors_are_not_retried(self):
        (self.state / "tar-fatal").touch()
        result = self.backup("run", path_first=self.tar_bin)
        self.assert_failed_in(result, "archive OMERO repository")
        self.assertEqual(self.tar_create_calls(), 1)


class ConfigTests(BackupScriptTestCase):
    def assert_rejected(self, message: str) -> None:
        result = self.backup("run")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(message, result.stderr)
        self.assertEqual(self.sets(), [])

    def test_shipped_example_is_a_valid_config(self):
        shutil.copy(SCRIPT.parent / "backup.conf.example", self.config)
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("no backup set in /var/backups/nl-biomero", result.stderr)

    def test_unknown_key_is_rejected(self):
        self.write_config(extra="REMOTE_DIR=/mnt/offsite\n")
        self.assert_rejected("unknown key REMOTE_DIR")

    def test_config_is_parsed_not_sourced(self):
        marker = self.tmp / "sourced"
        self.write_config(extra=f"$(touch {marker})\n")
        self.assert_rejected("is not KEY=value")
        self.assertFalse(marker.exists())

    def test_names_outside_the_pattern_are_rejected(self):
        self.write_config(DATABASES="omero:database:omero:omero;rm")
        self.assert_rejected("invalid database name 'omero;rm'")

    def test_omero_server_outside_the_name_pattern_is_rejected(self):
        self.write_config(OMERO_SERVER="omero;rm")
        self.assert_rejected("invalid container 'omero;rm'")

    def test_malformed_database_entry_is_rejected(self):
        self.write_config(DATABASES="omero:database:omero")
        self.assert_rejected("is not label:container:user:dbname")

    def test_duplicate_label_is_rejected(self):
        self.write_config(DATABASES="omero:database:omero:omero omero:database-biomero:biomero:biomero")
        self.assert_rejected("label 'omero' is used twice")

    def test_duplicate_key_is_rejected(self):
        self.write_config(extra="MAX_AGE_HOURS=4\nMAX_AGE_HOURS=5\n")
        self.assert_rejected("MAX_AGE_HOURS is set twice")

    def test_path_with_unit_specifier_is_rejected(self):
        self.write_config(RECOVERY_FILES="web/50%.ini")
        self.assert_rejected("invalid path in RECOVERY_FILES")

    def test_backup_dir_is_required(self):
        self.write_config(BACKUP_DIR=None)
        self.assert_rejected("BACKUP_DIR is required")

    def test_quoted_values_and_crlf_lines_are_accepted(self):
        text = self.write_config(BACKUP_DIR=f'"{self.backups}"').read_text()
        self.config.write_text(text.replace("\n", "\r\n"))
        self.assertEqual(self.backup("run").returncode, 0)
        self.assertEqual(len(self.sets()), 1)


class VerifyTests(BackupScriptTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.assertEqual(self.backup("run").returncode, 0)
        self.backup_set = self.only_set()

    def test_tampered_file_fails_the_checksums(self):
        with open(self.backup_set / "omero.pg_dump", "ab") as dump:
            dump.write(b"x")
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("checksums do not match", result.stderr)

    def test_set_without_complete_marker_fails(self):
        (self.backup_set / "COMPLETE").unlink()
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no COMPLETE marker", result.stderr)

    def test_stale_set_fails(self):
        three_days_ago = time.time() - 3 * 24 * 3600
        os.utime(self.backup_set / "COMPLETE", (three_days_ago, three_days_ago))
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("older than 26h", result.stderr)

    def test_set_missing_a_configured_component_fails(self):
        self.write_config(DATABASES="omero:database:omero:omero biomero:database-biomero:biomero:biomero "
                                    "metabase:database-biomero:biomero:metabase")
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("metabase.pg_dump missing from the set", result.stderr)

    def test_verify_checks_the_newest_set_unless_one_is_named(self):
        newer = self.backups / "29991231T000000Z"
        newer.mkdir()
        self.assertIn("no COMPLETE marker", self.backup("verify").stderr)
        self.assertEqual(self.backup("verify", "--set", str(self.backup_set)).returncode, 0)

    def rewrite_checksums(self) -> None:
        names = [line.split()[1].lstrip("*") for line in (self.backup_set / "SHA256SUMS").read_text().splitlines()]
        names = [name for name in names if (self.backup_set / name).exists()]
        sums = subprocess.run(["sha256sum", *names], cwd=self.backup_set, capture_output=True, text=True, check=True)
        (self.backup_set / "SHA256SUMS").write_text(sums.stdout)

    def test_dump_that_pg_restore_cannot_list_fails(self):
        (self.backup_set / "biomero.pg_dump").write_bytes(b"not a dump")
        self.rewrite_checksums()
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL: biomero.pg_dump cannot be listed by pg_restore", result.stderr)

    def test_recovery_archive_without_omero_config_fails(self):
        archive = self.backup_set / "recovery-material.tar.gz"
        subprocess.run(["tar", "-czf", str(archive), "-C", str(self.site), ".env"], check=True)
        self.rewrite_checksums()
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL: omero.config missing from recovery-material.tar.gz", result.stderr)

    def test_set_without_recovery_archive_fails_when_only_omero_server_is_set(self):
        self.write_config(RECOVERY_FILES=None)
        (self.backup_set / "recovery-material.tar.gz").unlink()
        self.rewrite_checksums()
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("recovery-material.tar.gz missing from the set", result.stderr)

    def test_unreadable_archive_fails(self):
        (self.backup_set / "omero-files.tar.gz").write_bytes(b"not gzip")
        self.rewrite_checksums()
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL: omero-files.tar.gz is not a readable archive", result.stderr)

    def test_no_set_fails(self):
        self.write_config(BACKUP_DIR=str(self.tmp / "empty"))
        result = self.backup("verify")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no backup set", result.stderr)


class InstallTests(BackupScriptTestCase):
    def test_install_user_writes_and_enables_the_units(self):
        self.write_config(ON_CALENDAR="*-*-* 03:15:00", OMERO_DATA="/srv/omero")
        result = self.backup("install", "--user")
        self.assertEqual(result.returncode, 0, result.stderr)
        unit_dir = self.tmp / "xdg" / "systemd" / "user"
        service = (unit_dir / "nl-biomero-backup.service").read_text()
        timer = (unit_dir / "nl-biomero-backup.timer").read_text()
        self.assertIn(f"ExecStart={SCRIPT} run --config {self.config}", service)
        self.assertIn(f"RequiresMountsFor={self.backups} /srv/omero", service)
        self.assertNotIn("docker.service", service)
        self.assertIn("OnCalendar=*-*-* 03:15:00", timer)
        self.assertIn("Persistent=true", timer)
        self.assertEqual((self.state / "systemctl-calls").read_text().splitlines(),
                         ["--user daemon-reload", "--user enable --now nl-biomero-backup.timer"])

    def test_remove_disables_and_deletes_the_units(self):
        self.assertEqual(self.backup("install", "--user").returncode, 0)
        result = self.backup("install", "--user", "--remove")
        self.assertEqual(result.returncode, 0, result.stderr)
        unit_dir = self.tmp / "xdg" / "systemd" / "user"
        self.assertEqual(list(unit_dir.iterdir()), [])
        self.assertIn("--user disable --now nl-biomero-backup.timer",
                      (self.state / "systemctl-calls").read_text())

    def test_calendar_with_unit_syntax_is_rejected(self):
        self.write_config(ON_CALENDAR="daily%n")
        result = self.backup("install", "--user")
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not a calendar expression", result.stderr)


MASTER_SCRIPT = Path(__file__).resolve().parents[2] / "backup_and_restore" / "backup" / "backup_master.sh"


class MasterBackupMetabaseTests(unittest.TestCase):
    """The legacy master script skips Metabase on a deployment without its folder."""

    def run_master(self, *args):
        site = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, site, ignore_errors=True)
        return subprocess.run(["bash", str(MASTER_SCRIPT), "--skip-database", "--skip-server", *args],
                              cwd=site, capture_output=True, text=True, timeout=RUN_TIMEOUT_SECONDS)

    def test_missing_default_folder_is_a_skip_not_a_failure(self):
        result = self.run_master()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("this deployment has no Metabase", result.stdout)

    def test_folder_named_on_the_command_line_must_exist(self):
        result = self.run_master("--metabase-folder", "missing")
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn("Metabase folder not found", result.stdout)


if __name__ == "__main__":
    unittest.main()

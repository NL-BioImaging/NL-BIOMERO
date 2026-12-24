# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Tests for server/55-restore-config.sh in the real OMERO.server base image.

The hook interacts with the base image's own start-up step (50-config.py drops
the configuration and rebuilds it), so a fake `omero` would not catch a
regression. Each test starts the base image named in server/Dockerfile with no
network and no database, runs 50-config.py and then the hook, as the image's
entrypoint does, and prints what it needs. Skipped without Linux and Docker.
"""
from pathlib import Path
import platform
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "server" / "55-restore-config.sh"
RUN_TIMEOUT_SECONDS = 300

PASSWORD = "s3cret-PW-t216"
SNAPSHOT_PATH = "/OMERO/backup/omero.config"
MARKER_PATH = "/OMERO/backup/RESTORE_CONFIG"

# Environment the deployment sets; the snapshot below disagrees with it.
ENV = {
    "CONFIG_omero_db_host": "db-from-env",
    "CONFIG_omero_sessions_timeout": "222",
}


def base_image():
    for line in (ROOT / "server" / "Dockerfile").read_text().splitlines():
        match = re.match(r"FROM\s+(\S*omero-server\S*)", line)
        if match:
            return match.group(1)
    raise RuntimeError("no omero-server base image in server/Dockerfile")


# Start-up as the entrypoint does it: 50-config.py, then the hook. `start`
# can be called more than once to model a restart of the same container.
PRELUDE = r"""
set -u
. /opt/omero/server/venv3/bin/activate
O=/opt/omero/server/venv3/bin/omero
start() { /startup/50-config.py >/dev/null 2>&1; /startup/55-restore-config.sh; }
listing() { $O config get | sort; }
mkdir -p /OMERO/backup
"""


@unittest.skipUnless(platform.system() == "Linux" and shutil.which("docker"),
                     "needs Linux and Docker")
class RestoreConfigHookTest(unittest.TestCase):

    def run_in_image(self, script, env=None, snapshot=None):
        """Run `script` in the base image; return (returncode, output)."""
        env = dict(ENV, **(env or {}))
        cmd = ["docker", "run", "--rm", "--network", "none",
               "-v", f"{HOOK.as_posix()}:/startup/55-restore-config.sh:ro"]
        for key, value in env.items():
            cmd += ["-e", f"{key}={value}"]
        prelude = PRELUDE
        if snapshot is not None:
            cmd += ["-e", f"SNAPSHOT={snapshot}"]
            prelude += f'printf "%s\\n" "$SNAPSHOT" > {SNAPSHOT_PATH}\n'
        cmd += ["--entrypoint", "bash", base_image(), "-c", prelude + script]
        result = subprocess.run(cmd, capture_output=True, text=True,
                                timeout=RUN_TIMEOUT_SECONDS)
        return result.returncode, result.stdout + result.stderr

    def test_normal_start_without_snapshot_is_unchanged(self):
        rc, out = self.run_in_image(r"""
/startup/50-config.py >/dev/null 2>&1; listing > /tmp/before
start; echo "rc=$?"; listing > /tmp/after
[ "$(cat /tmp/before)" = "$(cat /tmp/after)" ] && echo SAME
""")
        self.assertIn("rc=0", out)
        self.assertIn("No configuration snapshot at", out)
        self.assertIn("SAME", out)

    def test_snapshot_without_marker_is_not_applied(self):
        # What the deprecated backup_server script leaves: a full dump with an
        # extra and a differing key, rewritten at every backup, no marker.
        rc, out = self.run_in_image(r"""
/startup/50-config.py >/dev/null 2>&1; listing > /tmp/before
start; echo "rc=$?"; listing > /tmp/after
[ "$(cat /tmp/before)" = "$(cat /tmp/after)" ] && echo SAME
test -f /OMERO/backup/omero.config && echo SNAPSHOT_KEPT
""", snapshot="omero.t216.extra=yes\nomero.db.host=old-host")
        self.assertIn("rc=0", out)
        self.assertIn("not applied", out)
        self.assertIn("SAME", out)
        self.assertIn("SNAPSHOT_KEPT", out)

    def test_marker_restores_missing_keys_and_is_consumed(self):
        rc, out = self.run_in_image(r"""
touch /OMERO/backup/RESTORE_CONFIG
start; echo "rc=$?"
echo "extra=[$($O config get omero.t216.extra)]"
test -e /OMERO/backup/RESTORE_CONFIG && echo MARKER_LEFT || echo MARKER_GONE
echo "scratch=$(ls -d /tmp/tmp.* 2>/dev/null | wc -l)"
start | grep -q "not applied" && echo NOT_APPLIED
echo "extra2=[$($O config get omero.t216.extra)]"
""", snapshot="omero.t216.extra=yes")
        self.assertIn("rc=0", out)
        self.assertIn("Restored from /OMERO/backup/omero.config: "
                      "omero.t216.extra", out)
        self.assertIn("extra=[yes]", out)
        self.assertIn("MARKER_GONE", out)
        self.assertIn("scratch=0", out)
        # Second start without marker: not applied, and 50-config.py has
        # dropped the setting again (the documented behaviour).
        self.assertIn("NOT_APPLIED", out)
        self.assertIn("extra2=[]", out)

    def test_deployment_configuration_wins_over_snapshot(self):
        snapshot = ("omero.t216.extra=yes\n"
                    "omero.db.host=old-host\n"
                    "omero.sessions.timeout=111")
        rc, out = self.run_in_image(r"""
touch /OMERO/backup/RESTORE_CONFIG
start; echo "rc=$?"
echo "host=[$($O config get omero.db.host)]"
echo "timeout=[$($O config get omero.sessions.timeout)]"
echo "extra=[$($O config get omero.t216.extra)]"
# restart with the marker put back: still no conflict
touch /OMERO/backup/RESTORE_CONFIG
start; echo "rc2=$?"
echo "host2=[$($O config get omero.db.host)]"
""", snapshot=snapshot)
        self.assertIn("rc=0", out)
        self.assertIn("rc2=0", out)
        self.assertIn("host=[db-from-env]", out)
        self.assertIn("host2=[db-from-env]", out)
        self.assertIn("timeout=[222]", out)
        self.assertIn("extra=[yes]", out)
        self.assertNotIn("Duplicate property", out)

    def test_values_with_equals_and_spaces_survive(self):
        snapshot = ("# a comment\n"
                    "\n"
                    "omero.t216.url=https://x.example/?a=b&c=d\n"
                    "omero.t216.text=two words  and more")
        rc, out = self.run_in_image(r"""
touch /OMERO/backup/RESTORE_CONFIG
start; echo "rc=$?"
echo "url=[$($O config get omero.t216.url)]"
echo "text=[$($O config get omero.t216.text)]"
""", snapshot=snapshot)
        self.assertIn("rc=0", out)
        self.assertIn("url=[https://x.example/?a=b&c=d]", out)
        self.assertIn("text=[two words  and more]", out)

    def test_log_names_keys_but_not_values(self):
        snapshot = (f"omero.t216.pass={PASSWORD}\n"
                    f"omero.t216.other=visible-value")
        rc, out = self.run_in_image(r"""
touch /OMERO/backup/RESTORE_CONFIG
start; echo "rc=$?"
""", snapshot=snapshot)
        self.assertIn("rc=0", out)
        self.assertIn("omero.t216.pass", out)
        self.assertNotIn(PASSWORD, out)
        self.assertNotIn("visible-value", out)

    def test_every_key_already_set_restores_nothing(self):
        rc, out = self.run_in_image(r"""
/startup/50-config.py >/dev/null 2>&1
$O config get --show-password > /OMERO/backup/omero.config
touch /OMERO/backup/RESTORE_CONFIG
start; echo "rc=$?"
test -e /OMERO/backup/RESTORE_CONFIG && echo MARKER_LEFT || echo MARKER_GONE
""")
        self.assertIn("rc=0", out)
        self.assertIn("Nothing to restore", out)
        self.assertIn("MARKER_GONE", out)

    def test_hand_set_property_is_gone_after_restart(self):
        # Pins the documented behaviour: 50-config.py rebuilds the
        # configuration at every start, so `omero config set` does not last.
        rc, out = self.run_in_image(r"""
/startup/50-config.py >/dev/null 2>&1
$O config set omero.t216.hand yes
echo "before=[$($O config get omero.t216.hand)]"
/startup/50-config.py >/dev/null 2>&1
echo "after=[$($O config get omero.t216.hand)]"
""")
        self.assertIn("before=[yes]", out)
        self.assertIn("after=[]", out)


if __name__ == "__main__":
    unittest.main()

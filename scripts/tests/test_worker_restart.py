# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Container tests for the worker start script and IceGrid.Node.DisableOnFailure.

The real 99-run.sh runs in the real omero-server base image (only the final
`omero node start` is replaced by a stub), renders worker.cfg, and an
icegridnode with a collocated registry then runs the rendered configuration.
The deployed server uses activation="always" and exits 1 before its adapter is
active, like a Processor-0 whose registration failed (NL-BIOMERO#117).
IceGrid disables such a server, and only enables it again when the rendered
configuration sets IceGrid.Node.DisableOnFailure. A control run without that
line must therefore see exactly one start.

Needs Docker and the base image; set RUN_CONTAINER_TESTS=1 to run it (the
worker-restart-tests workflow does).
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
IMAGE = os.environ.get("OMERO_SERVER_IMAGE", "openmicroscopy/omero-server:5.6.18-1")
OMERO = "/opt/omero/server/venv3/bin/omero"
ETC = "/opt/omero/server/OMERO.server/etc"
DELAY = 2
# Time for the node to start, deploy, fail, wait the delay and start again.
OBSERVE_SECONDS = 15

APP_XML = """<icegrid><application name="Test"><node name="worker1">
  <server id="Flaky" exe="/bin/sh" activation="always">
    <option>/work/flaky.sh</option>
    <adapter name="Flaky" endpoints="tcp"/>
  </server></node></application></icegrid>
"""
FLAKY = "#!/bin/sh\necho start >>/work/starts\nexit 1\n"
STUB_OMERO = "#!/bin/bash\necho \"stub omero $*\"\n"

# Rendered by the real script, then extended with a collocated registry.
CONTAINER_SCRIPT = r"""
set -eu
cd /opt/omero/server
mkdir -p var/log var/worker1 var/registry
export CONFIG_omero_master_host=worker1 OMERO_WORKER_NAME=worker1
bash /startup/99-run.sh
cat >>OMERO.server/etc/worker1.cfg <<CFG
Ice.Default.Locator=Test/Locator:tcp -h 127.0.0.1 -p 14061
IceGrid.InstanceName=Test
IceGrid.Node.CollocateRegistry=1
IceGrid.Registry.Client.Endpoints=tcp -h 127.0.0.1 -p 14061
IceGrid.Registry.Server.Endpoints=tcp -h 127.0.0.1
IceGrid.Registry.Internal.Endpoints=tcp -h 127.0.0.1
IceGrid.Registry.Data=var/registry
IceGrid.Registry.PermissionsVerifier=Test/NullPermissionsVerifier
IceGrid.Registry.AdminPermissionsVerifier=Test/NullPermissionsVerifier
CFG
cp OMERO.server/etc/worker1.cfg /work/rendered.cfg
"""
RUN_NODE = r"""icegridnode --Ice.Config=OMERO.server/etc/worker1.cfg >/work/node.log 2>&1 &
for i in $(seq 1 20); do
  icegridadmin --Ice.Default.Locator="Test/Locator:tcp -h 127.0.0.1 -p 14061" \
    -u u -p p -e "application add '/work/app.xml'" >>/work/admin.log 2>&1 && break
  sleep 1
done
sleep %(observe)d
"""


def docker_available():
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "image", "inspect", IMAGE],
                          capture_output=True).returncode == 0


@unittest.skipUnless(os.environ.get("RUN_CONTAINER_TESTS") == "1",
                     "set RUN_CONTAINER_TESTS=1 to run the container tests")
class WorkerRestartTests(unittest.TestCase):
    def setUp(self):
        # Opted in: a missing Docker or base image is a failure, not a skip.
        self.assertTrue(docker_available(),
                        f"RUN_CONTAINER_TESTS=1 but Docker or {IMAGE} is missing")

    def run_script(self, script_dir, cfg_template, env=None, observe=OBSERVE_SECONDS,
                   script=None):
        """Run the container; return (returncode, output, work directory)."""
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        # Bytes, so Windows hosts do not turn the scripts into CRLF.
        (work / "app.xml").write_bytes(APP_XML.encode())
        (work / "flaky.sh").write_bytes(FLAKY.encode())
        stub = work / "omero-stub"
        stub.write_bytes(STUB_OMERO.encode())
        for f in (work, work / "app.xml", work / "flaky.sh", stub):
            os.chmod(f, 0o777)
        cmd = ["docker", "run", "--rm", "--add-host", "worker1:127.0.0.1",
               "-v", f"{work}:/work",
               "-v", f"{stub}:{OMERO}:ro",
               "-v", f"{script_dir / '99-run.sh'}:/startup/99-run.sh:ro",
               "-v", f"{cfg_template}:{ETC}/templates/worker.cfg:ro",
               "-v", f"{ROOT / 'biomeroworker' / 'ice.config'}:{ETC}/templates/ice.config:ro"]
        for key, value in (env or {}).items():
            cmd += ["-e", f"{key}={value}"]
        cmd += ["--entrypoint", "bash", IMAGE, "-c",
                (script if script is not None else CONTAINER_SCRIPT + RUN_NODE) % {"observe": observe}]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        return proc, work

    def starts(self, work):
        path = work / "starts"
        return len(path.read_text().split()) if path.exists() else 0

    def stripped_template(self, directory):
        """A copy of the worker.cfg template without the DisableOnFailure line."""
        out = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out, True)
        lines = (directory / "worker.cfg").read_text().replace("\r\n", "\n").splitlines(keepends=True)
        kept = [x for x in lines if "DisableOnFailure" not in x]
        self.assertLess(len(kept), len(lines), "template lost its DisableOnFailure line")
        (out / "worker.cfg").write_bytes("".join(kept).encode())
        return out / "worker.cfg"

    def check_worker_dir(self, name):
        directory = ROOT / name
        env = {"OMERO_WORKER_RESTART_DELAY_SECONDS": str(DELAY)}

        proc, work = self.run_script(directory, directory / "worker.cfg", env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(f"IceGrid.Node.DisableOnFailure={DELAY}",
                      (work / "rendered.cfg").read_text())
        self.assertGreaterEqual(
            self.starts(work), 2,
            "the failed server was not started again\n" + (work / "node.log").read_text())

        # Control: the same run without the line must not retry.
        proc, work = self.run_script(directory, self.stripped_template(directory), env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(
            self.starts(work), 1,
            "control without DisableOnFailure should start the server once")

    def test_biomeroworker_restarts_failed_server(self):
        self.check_worker_dir("biomeroworker")

    def test_worker_restarts_failed_server(self):
        self.check_worker_dir("worker")

    def test_default_delay_is_ten(self):
        directory = ROOT / "biomeroworker"
        proc, work = self.run_script(directory, directory / "worker.cfg", observe=0,
                                     script=CONTAINER_SCRIPT)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("IceGrid.Node.DisableOnFailure=10\n",
                      (work / "rendered.cfg").read_text())

    def test_rejects_invalid_delay(self):
        directory = ROOT / "biomeroworker"
        for bad in ("abc", "0", "-5", "1.5", " "):
            with self.subTest(value=bad):
                proc, _ = self.run_script(
                    directory, directory / "worker.cfg",
                    {"OMERO_WORKER_RESTART_DELAY_SECONDS": bad}, observe=0)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("OMERO_WORKER_RESTART_DELAY_SECONDS must be a positive integer",
                              proc.stderr)


if __name__ == "__main__":
    unittest.main()

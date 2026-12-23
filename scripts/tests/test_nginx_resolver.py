# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Container tests for the supplied nginx proxies (NL-BIOMERO#214).

The proxies must follow a recreated omeroweb/metabase container (new IP)
without an nginx restart. Each test starts stub web servers on a throwaway
network, mounts the conf as in docker-compose.yml (an nginx image template with
the local-resolver entrypoint), recreates the stub on a different address and
waits for the proxy to serve the new one.

Needs a container engine and the nginx:alpine image (pulled if absent); skipped
otherwise. Set NGINX_CONF_UNDER_TEST to a conf file to test another conf, for
example the previous version, which must fail.
"""
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]
IMAGE = "nginx:alpine"
FOLLOW_SECONDS = 30
ENGINE = os.environ.get("CONTAINER_ENGINE") or shutil.which("docker") or shutil.which("podman")


def engine(*args, check=True):
    return subprocess.run([ENGINE, *args], check=check, capture_output=True, text=True, timeout=120)


def engine_usable():
    if not ENGINE:
        return False
    try:
        return subprocess.run([ENGINE, "info"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def stub_command(port, name):
    conf = "server { listen %d; location / { return 200 '%s'; } }" % (port, name)
    return ["sh", "-c", "echo \"%s\" > /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'" % conf]


class ProxyFollowsRecreatedUpstream:
    """Mixin: ROUTES maps an upstream alias to (proxy port, upstream port)."""

    CONF = None
    MOUNT_CERTS = False
    SCHEME = "http"
    ROUTES = {}

    @classmethod
    def setUpClass(cls):
        if engine("image", "inspect", IMAGE, check=False).returncode != 0:
            engine("pull", IMAGE)
        cls.tag = "nginxtest-" + uuid.uuid4().hex[:8]
        cls.tmp = tempfile.mkdtemp(prefix=cls.tag)
        engine("network", "create", cls.tag)
        cls.addClassCleanup(cls.cleanup)

    @classmethod
    def cleanup(cls):
        ids = engine("ps", "-aq", "--filter", "label=nginxtest=" + cls.tag, check=False).stdout.split()
        if ids:
            engine("rm", "-f", *ids, check=False)
        engine("network", "rm", cls.tag, check=False)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_container(self, name, *args, alias=None):
        cmd = ["run", "-d", "--name", f"{self.tag}-{name}", "--label", "nginxtest=" + self.tag,
               "--network", self.tag]
        if alias:
            cmd += ["--network-alias", alias]
        return engine(*cmd, *args).stdout.strip()

    def ip_of(self, container):
        out = engine("inspect", "-f", "{{json .NetworkSettings.Networks}}", container).stdout
        return json.loads(out)[self.tag]["IPAddress"]

    def start_stub(self, alias, label):
        port = self.ROUTES[alias][1]
        return self.run_container(f"{alias}-{label}", IMAGE, *stub_command(port, f"{alias}-{label}"), alias=alias)

    def start_proxy(self):
        args = []
        for proxy_port, _ in self.ROUTES.values():
            args += ["-p", f"127.0.0.1::{proxy_port}"]
        args += ["-e", "NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1",
                 "-e", "NGINX_ENVSUBST_OUTPUT_DIR=/etc/nginx",
                 "-e", "NGINX_ENVSUBST_FILTER=NGINX_LOCAL_RESOLVERS",
                 "-v", f"{self.CONF.resolve()}:/etc/nginx/templates/nginx.conf.template:ro"]
        if self.MOUNT_CERTS:
            certs = Path(self.tmp) / "letsencrypt"
            live = certs / "live" / "your.server.org"
            live.mkdir(parents=True)
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                            "-subj", "/CN=your.server.org",
                            "-keyout", str(live / "privkey.pem"), "-out", str(live / "fullchain.pem")],
                           check=True, capture_output=True)
            args += ["-v", f"{certs}:/etc/letsencrypt:ro"]
        proxy = self.run_container("proxy", *args, IMAGE)
        ports = {}
        for alias, (proxy_port, _) in self.ROUTES.items():
            out = engine("port", proxy, str(proxy_port)).stdout.splitlines()[0]
            ports[alias] = int(out.rsplit(":", 1)[1])
        return proxy, ports

    def get(self, port, path="/"):
        url = f"{self.SCHEME}://127.0.0.1:{port}{path}"
        try:
            with urllib.request.urlopen(url, timeout=5, context=ssl._create_unverified_context()) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, ""
        except (urllib.error.URLError, OSError):
            return None, ""

    def wait_for(self, port, expected):
        deadline = time.time() + FOLLOW_SECONDS
        last = None
        while time.time() < deadline:
            # A unique query string bypasses the HTTPS example's response cache.
            last = self.get(port, f"/?cachebust={uuid.uuid4().hex}")
            if last == (200, expected):
                return
            time.sleep(1)
        self.fail(f"proxy did not serve {expected} within {FOLLOW_SECONDS}s (last answer {last})")

    def test_proxy_follows_recreated_upstream(self):
        stubs = {a: self.start_stub(a, "one") for a in self.ROUTES}
        old_ips = {a: self.ip_of(c) for a, c in stubs.items()}
        proxy, ports = self.start_proxy()
        started = engine("inspect", "-f", "{{.State.StartedAt}}", proxy).stdout

        self.assertEqual(engine("exec", proxy, "nginx", "-t", check=False).returncode, 0)
        for alias, port in ports.items():
            self.wait_for(port, f"{alias}-one")

        # Recreate every stub on a different address: free the old addresses,
        # then occupy them, as another container would after a real recreate.
        for container in stubs.values():
            engine("rm", "-f", container)
        for alias in self.ROUTES:
            self.run_container(f"hold-{alias}", IMAGE, "sleep", "600")
        for alias in self.ROUTES:
            new = self.start_stub(alias, "two")
            self.assertNotEqual(self.ip_of(new), old_ips[alias], "the recreated stub kept its address")
        for alias, port in ports.items():
            self.wait_for(port, f"{alias}-two")

        self.assertEqual(engine("inspect", "-f", "{{.State.StartedAt}}", proxy).stdout, started,
                         "nginx was restarted")
        self.assertEqual(self.get(ports["omeroweb"], "/_biomero_zarr_internal/x")[0], 404)


# In CI a missing engine or openssl must fail the run, not skip it silently.
IN_CI = bool(os.environ.get("GITHUB_ACTIONS"))


@unittest.skipUnless(IN_CI or engine_usable(), "no usable container engine")
class ZarrViewerProxy(ProxyFollowsRecreatedUpstream, unittest.TestCase):
    CONF = Path(os.environ.get("NGINX_CONF_UNDER_TEST", ROOT / "nginx" / "zarrviewer.conf"))
    ROUTES = {"omeroweb": (4080, 4080)}


@unittest.skipUnless(IN_CI or (engine_usable() and shutil.which("openssl")),
                     "needs a container engine and openssl")
class HttpsExampleProxy(ProxyFollowsRecreatedUpstream, unittest.TestCase):
    CONF = Path(os.environ.get("NGINX_HTTPS_CONF_UNDER_TEST", ROOT / "nginx" / "nginx.conf"))
    MOUNT_CERTS = True
    SCHEME = "https"
    # The Metabase server block is a commented-out opt-in (legacy backup), so the
    # example proxies only omeroweb; it uses the same resolver form when enabled.
    ROUTES = {"omeroweb": (4443, 4080)}


if __name__ == "__main__":
    unittest.main()

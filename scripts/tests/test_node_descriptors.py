# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Static check: IceStorm (Storm) runs on the master node in every descriptor.

The server finds a processor through IceStorm; with Storm on a node that is
stopped, no script can start (NL-BIOMERO#237).
"""
from pathlib import Path
import re
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
KEY = re.compile(r"CONFIG_omero_server_nodedescriptors\s*[:=]", re.I)


def descriptors():
    files = subprocess.check_output(
        ["git", "grep", "-l", "-i", "CONFIG_omero_server_nodedescriptors",
         "--", "*.yml", "*.env", "*.rst"], cwd=ROOT, text=True).split()
    for name in files:
        text = (ROOT / name).read_text(encoding="utf-8")
        for match in KEY.finditer(text):
            rest = text[match.end():].lstrip(" >-\"'")
            nodes = re.split(r"[\s\"']", rest.split("\n\n")[0])
            yield name, [n for n in nodes if re.match(r"[A-Za-z][\w-]*:\w", n)]


class NodeDescriptorTest(unittest.TestCase):
    def test_storm_on_master(self):
        found = list(descriptors())
        self.assertGreaterEqual(len(found), 8)
        for name, nodes in found:
            with self.subTest(file=name):
                master = [n for n in nodes if n.startswith("master:")]
                self.assertEqual(len(master), 1, nodes)
                self.assertIn("Storm", master[0].split(":")[1].split(","))
                others = [n for n in nodes if "Storm" in n and n not in master]
                self.assertEqual(others, [])


if __name__ == "__main__":
    unittest.main()

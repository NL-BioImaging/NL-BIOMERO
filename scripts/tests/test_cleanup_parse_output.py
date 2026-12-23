# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Offline tests for scripts/cleanup_parse_output.py.

The omero modules are replaced by small fakes and the connection is a mock, so
no OMERO server is needed. The fake query service filters nothing: the tests
check the query it receives and the requests that follow.
"""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "cleanup_parse_output.py"
NOW = datetime(2026, 6, 15, tzinfo=timezone.utc)
MILLISECONDS = 1000
DAY_SECONDS = 86400
BATCH_SIZE = 2
OLD_FILE_IDS = [11, 12, 13, 14, 15]
# Every foreign key to originalfile in the OMERO 5.6 schema that has a model,
# as "Model.property" read from the schema's constraint names (see the PR).
EXPECTED_REFERENCES = {
    "JobOriginalFileLink.child", "FileAnnotation.file",
    "FilesetEntry.originalFile", "PixelsOriginalFileMap.parent",
    "OriginalFileAnnotationLink.parent", "Roi.source"}


class FakeParameters:
    """Stand-in for omero.sys.ParametersI: records what is set."""

    def __init__(self):
        """Start without parameters or paging."""
        self.values = {}
        self.paging = None

    def add(self, name, value):
        """Record a named parameter."""
        self.values[name] = value

    def page(self, offset, limit):
        """Record the paging."""
        self.paging = (offset, limit)


class FakeDelete2:
    """Stand-in for omero.cmd.Delete2: records its targets."""

    def __init__(self, targetObjects):
        """Remember what would be deleted."""
        self.targetObjects = targetObjects


def fake_omero_modules():
    """Build fake omero, omero.rtypes, omero.sys and omero.gateway modules.

    Returns:
        dict: The modules by name, for sys.modules.
    """
    rtypes = types.ModuleType("omero.rtypes")
    rtypes.rlist = list
    rtypes.rlong = int
    rtypes.rstring = str
    rtypes.rtime = lambda milliseconds: ("time", milliseconds)
    rtypes.unwrap = lambda row: row
    omero_sys = types.ModuleType("omero.sys")
    omero_sys.ParametersI = FakeParameters
    gateway = types.ModuleType("omero.gateway")
    gateway.BlitzGateway = mock.Mock()
    cmd = types.ModuleType("omero.cmd")
    cmd.Delete2 = FakeDelete2
    package = types.ModuleType("omero")
    package.rtypes, package.sys, package.gateway = rtypes, omero_sys, gateway
    package.cmd = cmd
    return {"omero": package, "omero.rtypes": rtypes, "omero.sys": omero_sys,
            "omero.gateway": gateway, "omero.cmd": cmd}


def load_script():
    """Import the script from its path.

    Returns:
        module: The script module.
    """
    spec = importlib.util.spec_from_file_location("cleanup_parse_output",
                                                  SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_connection(is_admin=True, batches=None):
    """Build a mock connection.

    Args:
        is_admin (bool): What the event context says.
        batches (list): The ID lists the batch query returns in turn; empty
            afterwards.

    Returns:
        mock.Mock: The connection.
    """
    conn = mock.Mock()
    conn.getEventContext.return_value.isAdmin = is_admin
    pending = list(batches or [])

    def projection(hql, params, opts):
        if "group by" in hql:
            return [("stderr", 3, 30, 11, 13), ("stdout", 2, 20, 12, 15)]
        return [(file_id,) for file_id in (pending.pop(0) if pending else [])]

    conn.getQueryService.return_value.projection.side_effect = projection
    return conn


class CleanupParseOutputTest(unittest.TestCase):
    """The dry run, the delete, the refusal and the query."""

    def setUp(self):
        """Fake omero and load a fresh copy of the script."""
        patcher = mock.patch.dict(sys.modules, fake_omero_modules())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.script = load_script()

    def run_main(self, conn, *args):
        """Run main against a connection.

        Args:
            conn (mock.Mock): The connection to use.
            *args (str): Extra command line arguments.

        Returns:
            int: The exit code.
        """
        with mock.patch.object(self.script, "connect", return_value=conn):
            return self.script.main(list(args), now=NOW)

    def deleted_batches(self, conn):
        """List the OriginalFile IDs of each Delete2 request sent.

        Args:
            conn (mock.Mock): The connection.

        Returns:
            list: One ID list per request.
        """
        return [call.args[0].targetObjects["OriginalFile"]
                for call in conn.c.submit.call_args_list]

    def queries(self, conn):
        """List the (hql, params) the connection was queried with.

        Args:
            conn (mock.Mock): The connection.

        Returns:
            list: Pairs of query and parameters.
        """
        calls = conn.getQueryService.return_value.projection.call_args_list
        return [(call.args[0], call.args[1]) for call in calls]

    def test_dry_run_sends_no_delete(self):
        """Without --delete nothing is deleted."""
        conn = make_connection(batches=[OLD_FILE_IDS])

        self.assertEqual(self.run_main(conn), 0)

        conn.c.submit.assert_not_called()

    def test_dry_run_reports_count_bytes_and_id_range_per_name(self):
        """The summary names count, bytes and ID range of stdout and stderr."""
        conn = make_connection()

        with self.assertLogs("cleanup_parse_output", "INFO") as logs:
            self.run_main(conn)

        messages = [record.getMessage() for record in logs.records]
        self.assertIn("stderr: 3 files, 30 bytes, IDs 11 to 13", messages)
        self.assertIn("stdout: 2 files, 20 bytes, IDs 12 to 15", messages)

    def test_delete_sends_delete_in_batches(self):
        """--delete removes the files in batches of --batch-size."""
        conn = make_connection(batches=[[11, 12], [13, 14], [15]])

        self.assertEqual(self.run_main(conn, "--delete", "--batch-size",
                                       str(BATCH_SIZE)), 0)

        self.assertEqual(self.deleted_batches(conn),
                         [[11, 12], [13, 14], [15]])
        for call in conn.c.submit.call_args_list:
            self.assertGreater(call.kwargs["loops"] * call.kwargs["ms"],
                               60 * MILLISECONDS)
            self.assertIs(call.kwargs["ctx"], conn.SERVICE_OPTS)
        paging = [params.paging for hql, params in self.queries(conn)
                  if "group by" not in hql]
        self.assertEqual(paging, [(0, BATCH_SIZE)] * 4)

    def test_delete_pages_past_the_last_deleted_id(self):
        """Each batch starts after the previous one, so a file that cannot be
        deleted does not make the run loop."""
        conn = make_connection(batches=[[11, 12], [13]])

        self.run_main(conn, "--delete", "--batch-size", str(BATCH_SIZE))

        last_ids = [params.values["last"] for hql, params in
                    self.queries(conn) if "group by" not in hql]
        self.assertEqual(last_ids, [0, 12, 13])

    def test_a_failed_delete_stops_the_run_and_reports_progress(self):
        """An error or timeout of a batch ends the run with a failure code,
        after the batches that did finish."""
        conn = make_connection(batches=[[11, 12], [13, 14], [15]])
        conn.c.submit.side_effect = [None, RuntimeError("timed out")]

        with self.assertLogs("cleanup_parse_output", "ERROR") as logs:
            code = self.run_main(conn, "--delete", "--batch-size",
                                 str(BATCH_SIZE))

        self.assertEqual(code, 1)
        self.assertEqual(self.deleted_batches(conn), [[11, 12], [13, 14]])
        self.assertIn("Delete failed after 2 files were deleted",
                      logs.records[0].getMessage())

    def test_non_admin_is_refused(self):
        """A non-admin neither queries nor deletes."""
        conn = make_connection(is_admin=False)

        self.assertEqual(self.run_main(conn, "--delete"), 2)

        conn.getQueryService.return_value.projection.assert_not_called()
        conn.c.submit.assert_not_called()

    def test_the_query_has_every_exclusion(self):
        """Only unreferenced stdout and stderr of a process dir qualify."""
        conn = make_connection()
        self.run_main(conn)

        hql, params = self.queries(conn)[0]

        self.assertIn("o.name in (:names)", hql)
        self.assertEqual(params.values["names"], ["stdout", "stderr"])
        self.assertIn("o.path like :path", hql)
        self.assertEqual(params.values["path"], "%/process%.dir/")
        self.assertIn("o.repo is null", hql)
        references = set()
        for model, prop in self.script.REFERENCES:
            self.assertIn("not exists (select 1 from %s " % model, hql)
            self.assertIn(".%s.id = o.id)" % prop, hql)
            references.add("%s.%s" % (model, prop))
        self.assertEqual(references, EXPECTED_REFERENCES)
        self.assertEqual(hql.count("not exists"), len(EXPECTED_REFERENCES))

    def test_the_age_cutoff_is_applied(self):
        """Only files older than --min-age-days qualify."""
        conn = make_connection()

        self.run_main(conn, "--min-age-days", "10")
        self.run_main(conn)

        (hql, ten_days), (_, default) = [
            q for q in self.queries(conn) if "group by" in q[0]]
        self.assertIn("o.details.creationEvent.time < :cutoff", hql)
        expected = (NOW - timedelta(days=10)).timestamp() * MILLISECONDS
        self.assertEqual(ten_days.values["cutoff"], ("time", int(expected)))
        expected = (NOW - timedelta(days=7)).timestamp() * MILLISECONDS
        self.assertEqual(default.values["cutoff"], ("time", int(expected)))

    def test_queries_run_across_all_groups(self):
        """The group context is -1, so other users' files are found."""
        conn = make_connection()

        self.run_main(conn)

        conn.SERVICE_OPTS.setOmeroGroup.assert_called_once_with(-1)


if __name__ == "__main__":
    unittest.main()

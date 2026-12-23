#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Delete the unlinked stdout and stderr files left behind by script parses.

Before the biomeroworker stopped uploading them, every parse of a script's
parameters uploaded its stdout and stderr, and OMERO then deleted the ParseJob
and its links but not the files. This script finds those OriginalFiles and
deletes them through OMERO (Delete2), so the database rows and the binaries go
together. It is a dry run unless --delete is given. Back up first; see
docs/sysadmin/cleanup-parse-output.rst.

Run it inside the omeroserver container as an OMERO administrator::

    OMERO_PASSWORD=... python cleanup_parse_output.py            # dry run
    OMERO_PASSWORD=... python cleanup_parse_output.py --delete
"""
import argparse
from datetime import datetime, timedelta, timezone
import getpass
import logging
import os
import sys
from typing import Any, List, NamedTuple, Optional, Sequence

LOGGER = logging.getLogger("cleanup_parse_output")

OUTPUT_NAMES = ("stdout", "stderr")
# The processor's temporary directory of a script process.
PROCESS_DIR_PATTERN = "%/process%.dir/"
DEFAULT_MIN_AGE_DAYS = 7
DEFAULT_BATCH_SIZE = 500
DEFAULT_HOST = "localhost"
DEFAULT_PORT = 4064
DEFAULT_USER = "root"
PASSWORD_ENV = "OMERO_PASSWORD"
ALL_GROUPS = -1
MILLISECONDS = 1000
EXIT_OK = 0
EXIT_REFUSED = 2
EXIT_FAILED = 1
# Waiting for one Delete2 request: 10 minutes at most, then it fails.
DELETE_WAIT_LOOPS = 600
DELETE_WAIT_MS = 1000

# Every foreign key to originalfile in the OMERO 5.6 database schema, as
# (model class, property). A file is only deleted when none of them points at
# it. Derived from the schema, see docs/sysadmin/cleanup-parse-output.rst:
# annotation.file is FileAnnotation.file. The two count_OriginalFile_* tables
# are server bookkeeping without a model class, and OMERO removes their rows
# with the file.
REFERENCES = (
    ("JobOriginalFileLink", "child"),
    ("FileAnnotation", "file"),
    ("FilesetEntry", "originalFile"),
    ("PixelsOriginalFileMap", "parent"),
    ("OriginalFileAnnotationLink", "parent"),
    ("Roi", "source"),
)


class NameSummary(NamedTuple):
    """The deletable files of one name."""

    name: str
    count: int
    size: int
    first_id: int
    last_id: int


def candidate_conditions() -> str:
    """Build the HQL conditions that select a deletable OriginalFile.

    Returns:
        str: The conditions on OriginalFile alias ``o``, using the parameters
            ``names``, ``path``, ``cutoff`` and ``last``.
    """
    conditions = [
        "o.name in (:names)",
        "o.path like :path",
        "o.repo is null",
        "o.details.creationEvent.time < :cutoff",
        "o.id > :last",
    ]
    for index, (model, prop) in enumerate(REFERENCES):
        conditions.append(
            "not exists (select 1 from %s r%d where r%d.%s.id = o.id)"
            % (model, index, index, prop))
    return " and ".join(conditions)


def build_parameters(cutoff: datetime, last_id: int,
                     batch_size: Optional[int] = None) -> Any:
    """Build the query parameters.

    Args:
        cutoff (datetime): Only files created before this moment qualify.
        last_id (int): Only files with a higher ID qualify (keyset paging).
        batch_size (Optional[int]): Maximum number of rows, or None.

    Returns:
        Any: The omero.sys.ParametersI.
    """
    from omero.rtypes import rlist, rlong, rstring, rtime
    from omero.sys import ParametersI
    params = ParametersI()
    params.add("names", rlist([rstring(name) for name in OUTPUT_NAMES]))
    params.add("path", rstring(PROCESS_DIR_PATTERN))
    params.add("cutoff", rtime(int(cutoff.timestamp() * MILLISECONDS)))
    params.add("last", rlong(last_id))
    if batch_size:
        params.page(0, batch_size)
    return params


def summarise(conn: Any, cutoff: datetime) -> List[NameSummary]:
    """Count the deletable files per name.

    Args:
        conn (Any): The BlitzGateway connection.
        cutoff (datetime): Only files created before this moment qualify.

    Returns:
        List[NameSummary]: Count, bytes and ID range per name.
    """
    from omero.rtypes import unwrap
    hql = ("select o.name, count(o.id), sum(o.size), min(o.id), max(o.id) "
           "from OriginalFile o "
           "where %s group by o.name order by o.name" % candidate_conditions())
    rows = conn.getQueryService().projection(
        hql, build_parameters(cutoff, 0), conn.SERVICE_OPTS)
    summary = []
    for row in rows:
        name, count, size, first_id, last_id = unwrap(row)
        summary.append(NameSummary(name, int(count), int(size or 0),
                                   int(first_id), int(last_id)))
    return summary


def next_batch(conn: Any, cutoff: datetime, last_id: int,
               batch_size: int) -> List[int]:
    """Select the IDs of the next batch of deletable files.

    Args:
        conn (Any): The BlitzGateway connection.
        cutoff (datetime): Only files created before this moment qualify.
        last_id (int): Only files with a higher ID qualify.
        batch_size (int): Maximum number of IDs.

    Returns:
        List[int]: The IDs in ascending order.
    """
    from omero.rtypes import unwrap
    hql = ("select o.id from OriginalFile o where %s order by o.id"
           % candidate_conditions())
    rows = conn.getQueryService().projection(
        hql, build_parameters(cutoff, last_id, batch_size), conn.SERVICE_OPTS)
    return [int(unwrap(row)[0]) for row in rows]


def delete_batch(conn: Any, ids: List[int]) -> None:
    """Delete one batch through OMERO and wait until it has finished.

    Args:
        conn (Any): The BlitzGateway connection.
        ids (List[int]): The OriginalFile IDs.

    Raises:
        Exception: When the delete fails or does not finish in time.
    """
    from omero.cmd import Delete2
    request = Delete2(targetObjects={"OriginalFile": ids})
    conn.c.submit(request, loops=DELETE_WAIT_LOOPS, ms=DELETE_WAIT_MS,
                  ctx=conn.SERVICE_OPTS)


def delete_all(conn: Any, cutoff: datetime, batch_size: int,
               deleted: List[int]) -> None:
    """Delete the deletable files in batches through OMERO.

    Args:
        conn (Any): The BlitzGateway connection.
        cutoff (datetime): Only files created before this moment qualify.
        batch_size (int): Number of files per Delete2 request.
        deleted (List[int]): Receives each deleted ID, so the caller can
            report progress when a batch fails.
    """
    last_id = 0
    while True:
        ids = next_batch(conn, cutoff, last_id, batch_size)
        if not ids:
            return
        LOGGER.info("Deleting %d files, IDs %d to %d", len(ids), ids[0],
                    ids[-1])
        delete_batch(conn, ids)
        deleted.extend(ids)
        LOGGER.info("Deleted %d files so far", len(deleted))
        last_id = ids[-1]


def connect(args: argparse.Namespace) -> Any:
    """Open an OMERO connection with the credentials from the arguments.

    Args:
        args (argparse.Namespace): The parsed command line.

    Returns:
        Any: The connected BlitzGateway.

    Raises:
        ConnectionError: When OMERO refuses the connection.
    """
    from omero.gateway import BlitzGateway
    password = os.environ.get(PASSWORD_ENV) or getpass.getpass(
        "OMERO password for %s: " % args.user)
    conn = BlitzGateway(args.user, password, host=args.host, port=args.port,
                        secure=True)
    if not conn.connect():
        raise ConnectionError(
            "Cannot connect to %s:%s as %s"
            % (args.host, args.port, args.user))
    return conn


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    """Parse the command line.

    Args:
        argv (Optional[Sequence[str]]): The arguments, or None for sys.argv.

    Returns:
        argparse.Namespace: The parsed command line.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--delete", action="store_true",
                        help="delete the files; without it, only report")
    parser.add_argument("--min-age-days", type=float,
                        default=DEFAULT_MIN_AGE_DAYS,
                        help="only files older than this many days "
                        "(default: %(default)s)")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE,
                        help="files per delete request (default: %(default)s)")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--user", default=DEFAULT_USER)
    args = parser.parse_args(argv)
    if args.batch_size < 1 or args.min_age_days < 0:
        parser.error("--batch-size must be at least 1 and --min-age-days "
                     "must not be negative")
    return args


def main(argv: Optional[Sequence[str]] = None,
         now: Optional[datetime] = None) -> int:
    """Report on, or delete, the unlinked parse output files.

    Args:
        argv (Optional[Sequence[str]]): The arguments, or None for sys.argv.
        now (Optional[datetime]): The current time, for tests.

    Returns:
        int: The process exit code.
    """
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    args = parse_args(argv)
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(
        days=args.min_age_days)
    conn = connect(args)
    try:
        if not conn.getEventContext().isAdmin:
            LOGGER.error("Refusing to run: %s is not an OMERO administrator",
                         args.user)
            return EXIT_REFUSED
        conn.SERVICE_OPTS.setOmeroGroup(ALL_GROUPS)
        summary = summarise(conn, cutoff)
        for item in summary:
            LOGGER.info("%s: %d files, %d bytes, IDs %d to %d", item.name,
                        item.count, item.size, item.first_id, item.last_id)
        total = sum(item.count for item in summary)
        LOGGER.info("Found %d unlinked parse output files older than %s",
                    total, cutoff.isoformat())
        if not args.delete:
            LOGGER.info("Dry run: nothing deleted. Use --delete to delete.")
            return EXIT_OK
        deleted: List[int] = []
        try:
            delete_all(conn, cutoff, args.batch_size, deleted)
        except Exception:
            LOGGER.error("Delete failed after %d files were deleted",
                         len(deleted), exc_info=True)
            return EXIT_FAILED
        LOGGER.info("Deleted %d files", len(deleted))
        return EXIT_OK
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())

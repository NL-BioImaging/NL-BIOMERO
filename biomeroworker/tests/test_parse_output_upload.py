# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Isolated tests for the output upload of the processor's ProcessI.

A successful parse must not upload stdout and stderr, because ParamsCache
deletes the ParseJob and its links and the files would stay behind unlinked.
ProcessI runs from source with OMERO stubbed: no running server required.
"""
import ast
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional
from unittest.mock import Mock

import pytest

SOURCE = Path(__file__).parents[1] / "processor.py"
JOB_ID = 7
FILE_BYTES = b"output"
PARAMS_STDOUT_FORMAT = "text/x-stdout"
PARAMS_STDERR_FORMAT = "text/x-stderr"
DEFAULT_FORMAT = "text/plain"
PARSE_OUTPUT = "omero.scripts.parse"


class StubProcess:
    """Stand-in for omero.grid.Process."""


class StubServant:
    """Stand-in for omero.util.SimpleServant."""


class StubLinkParent:
    """Stand-in for the job proxies the link is built from."""

    def __init__(self, kind: str, job_id: Any, loaded: bool) -> None:
        """Remember what the link points at."""
        self.kind = kind
        self.job_id = job_id


class StubLink:
    """Stand-in for omero.model.JobOriginalFileLinkI."""


def processor_namespace() -> Dict[str, Any]:
    """Execute ProcessI from the processor's source with OMERO stubbed.

    Returns:
        Dict[str, Any]: The namespace holding the executed class.
    """
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if isinstance(node, ast.ClassDef) and node.name == "ProcessI"]
    identity = lambda function: function  # noqa: E731
    namespace = dict(
        omero=SimpleNamespace(
            grid=SimpleNamespace(
                Process=StubProcess,
                ProcessCallbackPrx=SimpleNamespace(uncheckedCast=None)),
            util=SimpleNamespace(SimpleServant=StubServant),
            model=SimpleNamespace(
                JobOriginalFileLinkI=StubLink,
                ParseJobI=lambda job_id, loaded: StubLinkParent(
                    "parse", job_id, loaded),
                ScriptJobI=lambda job_id, loaded: StubLinkParent(
                    "script", job_id, loaded))),
        subprocess=SimpleNamespace(Popen=None),
        locked=identity, perf=identity, remoted=identity,
        rlong=lambda value: value, os=__import__("os"),
        path=SimpleNamespace(getcwd=lambda: "."))
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE),
                 "exec"), namespace)
    return namespace


def make_process(tmp_path: Path, params: Optional[Any]) -> Any:
    """Build a ProcessI with non-empty stdout and stderr files.

    Args:
        tmp_path (Path): Directory for the output files.
        params (Optional[Any]): The JobParams; None makes it a parse.

    Returns:
        Any: The process.
    """
    process_class = processor_namespace()["ProcessI"]
    process_class.__del__ = lambda self: None  # skip the real cleanup
    process = process_class.__new__(process_class)
    process.stdout_path = tmp_path / "out"
    process.stderr_path = tmp_path / "err"
    process.stdout_path.write_bytes(FILE_BYTES)
    process.stderr_path.write_bytes(FILE_BYTES)
    process.params = params
    process.pid = 1
    process.uuid = "uuid"
    process.logger = logging.getLogger("test_parse_output_upload")
    process.status = Mock()
    return process


def make_client(parse_output: Any = None,
                get_output: Optional[Mock] = None) -> Mock:
    """Build a client that records uploads.

    Args:
        parse_output (Any): What getOutput returns for the parse output.
        get_output (Optional[Mock]): Replaces getOutput, to make it raise.

    Returns:
        Mock: The client.
    """
    client = Mock()
    client.getOutput = get_output or Mock(return_value=parse_output)
    client.getProperty.return_value = str(JOB_ID)
    return client


def script_params() -> SimpleNamespace:
    """Make the JobParams of a ScriptJob with their own formats.

    Returns:
        SimpleNamespace: The params.
    """
    return SimpleNamespace(stdoutFormat=PARAMS_STDOUT_FORMAT,
                           stderrFormat=PARAMS_STDERR_FORMAT)


def uploaded(client: Mock) -> List[Dict[str, Any]]:
    """List what the client uploaded.

    Args:
        client (Mock): The client.

    Returns:
        List[Dict[str, Any]]: The name and format of every upload.
    """
    return [{"name": call.kwargs["name"], "type": call.kwargs["type"]}
            for call in client.upload.call_args_list]


def test_successful_parse_uploads_nothing(tmp_path: Path) -> None:
    """A parse that set its output leaves no unlinked stdout or stderr."""
    process = make_process(tmp_path, None)
    client = make_client(parse_output=object())

    process.upload_output(client)

    assert uploaded(client) == []
    client.getOutput.assert_called_once_with(PARSE_OUTPUT)


def test_parse_without_output_uploads_both(tmp_path: Path) -> None:
    """A failed parse keeps its output for the "Can't find params" error."""
    process = make_process(tmp_path, None)
    client = make_client(parse_output=None)

    process.upload_output(client)

    assert uploaded(client) == [
        {"name": "stdout", "type": DEFAULT_FORMAT},
        {"name": "stderr", "type": DEFAULT_FORMAT}]
    link_parents = [
        call.args[0].parent.kind for call in
        client.getSession().getUpdateService().saveObject.call_args_list]
    assert link_parents == ["parse", "parse"]


def test_parse_with_unreadable_output_uploads_both(tmp_path: Path) -> None:
    """When the parse output cannot be read, behave as before."""
    process = make_process(tmp_path, None)
    client = make_client(get_output=Mock(side_effect=RuntimeError("gone")))

    process.upload_output(client)

    assert uploaded(client) == [
        {"name": "stdout", "type": DEFAULT_FORMAT},
        {"name": "stderr", "type": DEFAULT_FORMAT}]


def test_script_job_uploads_both_without_reading_parse_output(
        tmp_path: Path) -> None:
    """A ScriptJob is unchanged: its own formats, no parse check."""
    process = make_process(tmp_path, script_params())
    client = make_client(parse_output=object())

    process.upload_output(client)

    assert uploaded(client) == [
        {"name": "stdout", "type": PARAMS_STDOUT_FORMAT},
        {"name": "stderr", "type": PARAMS_STDERR_FORMAT}]
    client.getOutput.assert_not_called()
    link_parents = [
        call.args[0].parent.kind for call in
        client.getSession().getUpdateService().saveObject.call_args_list]
    assert link_parents == ["script", "script"]


def test_no_client_logs_the_failure_and_uploads_nothing(
        tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """Without a client the failure is logged at error level."""
    process = make_process(tmp_path, None)

    with caplog.at_level(logging.ERROR, logger="test_parse_output_upload"):
        process.upload_output(None)

    assert [record.levelno for record in caplog.records] == [logging.ERROR]
    assert "No client" in caplog.records[0].getMessage()

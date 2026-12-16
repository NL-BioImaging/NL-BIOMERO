# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Isolated tests for the cluster status monitor of the processor.

The processor imports OMERO, so these run the monitor from source with the
biomero Slurm client stubbed: no running OMERO server or cluster required.
"""
import ast
import contextlib
import logging
import os
from pathlib import Path
import sys
from threading import Event, Thread, current_thread
from types import SimpleNamespace
from typing import Any, Dict, Iterator, List, Optional, Tuple
from unittest.mock import Mock, patch

import pytest

SOURCE = Path(__file__).parents[1] / "processor.py"
CLASSES = {"ClusterStatusMonitor", "ProcessorI"}
FUNCTIONS = {"start_cluster_status_monitor"}
SHIPPED_CONSTANTS = {"CLUSTER_STATUS_WAKE_SECONDS",
                     "CLUSTER_STATUS_RETRY_MAX_SECONDS",
                     "CLUSTER_STATUS_STOP_TIMEOUT_SECONDS",
                     "cluster_status_logger"}
INTERVAL_SECONDS = 60
JOIN_SECONDS = 5


class StubProcessor:
    """Stand-in for omero.grid.Processor."""


class StubServant:
    """Stand-in for omero.util.Servant."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Start with a resource registry and no cleanup."""
        self.resources = Mock()
        self.cleanups = 0

    def cleanup(self) -> None:
        """Record that the servant was cleaned up."""
        self.cleanups += 1


def processor_namespace(**overrides: Any) -> Dict[str, Any]:
    """Execute the processor's monitor and ProcessorI from source.

    Args:
        **overrides (Any): Names to replace after the source ran.

    Returns:
        Dict[str, Any]: The namespace holding the executed definitions.
    """
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    nodes = [node for node in tree.body
             if (isinstance(node, ast.ClassDef) and node.name in CLASSES)
             or (isinstance(node, ast.FunctionDef)
                 and node.name in FUNCTIONS)]
    constants = [node for node in tree.body
                 if isinstance(node, ast.Assign)
                 and isinstance(node.targets[0], ast.Name)
                 and node.targets[0].id in SHIPPED_CONSTANTS]
    namespace = dict(
        Any=Any, Dict=Dict, List=List, Optional=Optional, Tuple=Tuple,
        TYPE_CHECKING=False, Thread=Thread, Event=Event,
        current_thread=current_thread, contextlib=contextlib, os=os,
        logging=logging,
        omero=SimpleNamespace(grid=SimpleNamespace(Processor=StubProcessor),
                              util=SimpleNamespace(Servant=StubServant)),
        path=SimpleNamespace(getcwd=lambda: "."),
        remoted=lambda function: function, perf=lambda function: function,
        biomero_logger=logging.getLogger("biomero.detached"),
        UseSessionHolder=Mock(), WorkflowSupervisor=Mock())
    exec(compile(ast.Module(body=constants + nodes, type_ignores=[]),
                 str(SOURCE), "exec"), namespace)
    namespace.update(overrides)
    return namespace


class FakeSlurmClientClass:
    """Stand-in for the SlurmClient class: settings, config files, clients."""

    def __init__(self, interval_seconds: Optional[int] = INTERVAL_SECONDS,
                 config_paths: Optional[List[str]] = None) -> None:
        """Configure what the class reports.

        Args:
            interval_seconds (Optional[int]): The configured interval.
            config_paths (Optional[List[str]]): The configuration files.
        """
        self.settings = SimpleNamespace(interval_seconds=interval_seconds,
                                        retention_days=30)
        self.config_paths = config_paths or []
        self.clients: List[Mock] = []
        self.refresh_error: Optional[Exception] = None

    def read_cluster_status_settings(self) -> SimpleNamespace:
        """Return the configured settings."""
        return self.settings

    def get_config_paths(self) -> List[str]:
        """Return the configured files."""
        return self.config_paths

    def from_config(self, config_only: bool = False) -> Mock:
        """Return a new client that works as a context manager.

        Args:
            config_only (bool): Must be True: a full client would contact
                the cluster on creation.
        """
        assert config_only, "the monitor must not validate on creation"
        client = Mock()
        client.__enter__ = Mock(return_value=client)
        client.__exit__ = Mock(return_value=False)
        if self.refresh_error:
            client.refresh_cluster_status_if_due.side_effect = (
                self.refresh_error)
        self.clients.append(client)
        return client


@pytest.fixture
def slurm_client_class() -> Iterator[FakeSlurmClientClass]:
    """Put a fake SlurmClient class where the monitor imports it from.

    Yields:
        FakeSlurmClientClass: The fake class.
    """
    fake = FakeSlurmClientClass()
    with patch.dict(sys.modules, {
            "biomero.slurm_client": SimpleNamespace(SlurmClient=fake)}):
        yield fake


def new_monitor(**overrides: Any) -> Any:
    """Make a monitor executed from the processor's source."""
    return processor_namespace(**overrides)["ClusterStatusMonitor"]()


def test_checks_are_off_without_an_interval(
        slurm_client_class: FakeSlurmClientClass,
        caplog: pytest.LogCaptureFixture) -> None:
    """No client is opened and the off state is logged once.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
        caplog (pytest.LogCaptureFixture): Captures the log records.
    """
    slurm_client_class.settings.interval_seconds = None
    monitor = new_monitor()

    with caplog.at_level(logging.INFO, logger="biomero.cluster_status"):
        monitor.check_once()
        monitor.check_once()

    assert slurm_client_class.clients == []
    assert [record.getMessage() for record in caplog.records] == [
        "Cluster status checks are off: no cluster_status_interval is "
        "configured"]


def test_one_client_is_reused_while_the_configuration_is_unchanged(
        slurm_client_class: FakeSlurmClientClass) -> None:
    """Each round asks the same client to refresh if a check is due.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
    """
    monitor = new_monitor()

    monitor.check_once()
    monitor.check_once()

    assert len(slurm_client_class.clients) == 1
    client = slurm_client_class.clients[0]
    assert client.refresh_cluster_status_if_due.call_count == 2
    client.refresh_cluster_status_if_due.assert_called_with(
        slurm_client_class.settings)


def test_a_changed_configuration_file_opens_a_new_client(
        slurm_client_class: FakeSlurmClientClass, tmp_path: Path) -> None:
    """Admin changes (partitions, GPU settings) apply without a restart.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
        tmp_path (Path): A temporary folder for the configuration file.
    """
    config_file = tmp_path / "slurm-config.ini"
    config_file.write_text("[SLURM]\n")
    slurm_client_class.config_paths = [str(config_file), ""]
    monitor = new_monitor()
    monitor.check_once()

    os.utime(config_file, (1, 1))
    monitor.check_once()

    first, second = slurm_client_class.clients
    first.__exit__.assert_called_once()
    second.refresh_cluster_status_if_due.assert_called_once()


def test_turning_checks_off_closes_the_client(
        slurm_client_class: FakeSlurmClientClass) -> None:
    """No SSH connection stays open while the checks are off.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
    """
    monitor = new_monitor()
    monitor.check_once()

    slurm_client_class.settings.interval_seconds = None
    monitor.check_once()

    slurm_client_class.clients[0].__exit__.assert_called_once()
    assert monitor.slurm_client is None


def test_a_failed_round_is_logged_and_retried_with_the_same_client(
        slurm_client_class: FakeSlurmClientClass,
        caplog: pytest.LogCaptureFixture) -> None:
    """A failure never ends the thread; rounds back off, then recover.

    Rebuilding the client would repeat its GitHub lookups for nothing: the
    SSH connection reopens on its own and core rolls its session back.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
        caplog (pytest.LogCaptureFixture): Captures the log records.
    """
    slurm_client_class.refresh_error = OSError("database restarted")
    namespace = processor_namespace()
    monitor = namespace["ClusterStatusMonitor"]()
    wake_seconds = namespace["CLUSTER_STATUS_WAKE_SECONDS"]

    with caplog.at_level(logging.INFO, logger="biomero.cluster_status"):
        monitor.check_once()
        monitor.check_once()
        assert monitor.next_wait_seconds() > wake_seconds
        slurm_client_class.clients[0].refresh_cluster_status_if_due \
            .side_effect = None
        monitor.check_once()

    client, = slurm_client_class.clients
    client.__exit__.assert_not_called()
    assert client.refresh_cluster_status_if_due.call_count == 3
    assert monitor.next_wait_seconds() == wake_seconds
    warnings = [record for record in caplog.records
                if record.levelno == logging.WARNING]
    assert len(warnings) == 2
    assert warnings[0].exc_info and not warnings[1].exc_info
    assert caplog.records[-1].getMessage() == (
        "Cluster status checks work again after 2 failed rounds")


def test_a_client_that_cannot_be_created_is_tried_again(
        slurm_client_class: FakeSlurmClientClass) -> None:
    """A failed creation (for example GitHub unreachable) is retried.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
    """
    monitor = new_monitor()
    create = slurm_client_class.from_config
    slurm_client_class.from_config = Mock(side_effect=OSError("offline"))
    monitor.check_once()
    slurm_client_class.from_config = create

    monitor.check_once()

    assert monitor.failed_rounds == 0
    slurm_client_class.clients[0].refresh_cluster_status_if_due \
        .assert_called_once()


def test_backoff_is_capped(slurm_client_class: FakeSlurmClientClass) -> None:
    """Many failed rounds wait at most the retry maximum.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
    """
    namespace = processor_namespace()
    monitor = namespace["ClusterStatusMonitor"]()
    monitor.failed_rounds = 50

    assert monitor.next_wait_seconds() == (
        namespace["CLUSTER_STATUS_RETRY_MAX_SECONDS"])


def test_stopping_ends_the_thread_and_closes_the_client(
        slurm_client_class: FakeSlurmClientClass) -> None:
    """stop() wakes the monitor, which closes its client on the way out.

    Args:
        slurm_client_class (FakeSlurmClientClass): The fake client class.
    """
    checked = Event()
    monitor = new_monitor(CLUSTER_STATUS_WAKE_SECONDS=JOIN_SECONDS * 10)
    original_check = monitor.check_once

    def check_and_signal() -> None:
        original_check()
        checked.set()
    monitor.check_once = check_and_signal
    monitor.start()
    assert checked.wait(JOIN_SECONDS)

    monitor.stop(timeout=JOIN_SECONDS)

    assert not monitor.is_alive()
    slurm_client_class.clients[0].__exit__.assert_called_once()


@pytest.mark.parametrize("detached", [True, False])
def test_the_processor_starts_and_stops_the_monitor_in_both_modes(
        detached: bool) -> None:
    """Inline deployments get the indicator too.

    Args:
        detached (bool): Whether detached workflows are enabled.
    """
    monitor = Mock()
    start = Mock(return_value=monitor)
    namespace = processor_namespace(start_cluster_status_monitor=start)
    with patch.dict(sys.modules, {"biomero.detached": SimpleNamespace(
            detached_mode_enabled=lambda: detached)}):
        processor = namespace["ProcessorI"](ctx=Mock())

    start.assert_called_once_with()
    processor.cleanup()
    processor.cleanup()  # the servant's __del__ calls it again
    monitor.stop.assert_called_once_with()
    assert processor.cluster_status_monitor is None

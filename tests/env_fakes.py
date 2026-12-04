"""Fakes for the outer machine: its colour settings and its hardware probes."""

import contextlib
import os
import types
from unittest import mock

from agl.platform import hardware


@contextlib.contextmanager
def color_env():
    """Run with NO_COLOR unset, then put the outer environment back."""
    with mock.patch.dict(os.environ):
        os.environ.pop("NO_COLOR", None)
        yield


def _no_such_probe(*args, **kwargs):
    raise FileNotFoundError("tests do not probe the real hardware")


def no_hardware_probes():
    """nvidia-smi and friends are "not installed" for the length of a test."""
    fake = types.SimpleNamespace(check_output=_no_such_probe, DEVNULL=-3)
    return mock.patch.object(hardware, "subprocess", fake)

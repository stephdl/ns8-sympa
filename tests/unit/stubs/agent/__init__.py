#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Stand-in for the agent package of the NS8 core. A call that a test did not fake fails."""

import warnings

import pytest

SD_ERR = "<3>"
SD_WARNING = "<4>"


def _not_faked(*args, **kwargs):
    # Not an AssertionError: the module catches every Exception in some places
    pytest.fail(f"agent call not faked by this test: {args} {kwargs}")


# Before __getattr__ below, which would answer for the name "tasks" and hide the submodule
from . import ldapproxy, tasks  # noqa: E402,F401


def __getattr__(name):
    # Any name the stub does not define is a call that fails the test, not an AttributeError
    if name.startswith("__"):
        raise AttributeError(name)
    return _not_faked


# The tests check the files, so these two work like the core ones
def read_envfile(file_path):
    env = {}
    with open(file_path) as fp:
        for lineno, line in enumerate(fp, 1):
            record = line.rstrip("\n")
            if record == "" or record[0] == "#":
                continue
            variable, sep, value = record.partition("=")
            if not sep:
                warnings.warn(f"read_envfile: Cannot parse line {lineno} in {file_path}", stacklevel=2)
                continue
            env[variable] = value
    return env


def write_envfile(file_path, envmap):
    entries = sorted(key + "=" + str(value) for key, value in envmap.items())
    with open(file_path, "w") as fp:
        fp.write("\n".join(entries) + "\n")

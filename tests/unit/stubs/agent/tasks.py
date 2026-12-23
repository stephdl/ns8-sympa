#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Stand-in for agent.tasks. Every name is a call that fails the test."""

from . import _not_faked


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _not_faked

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""Stand-in for agent.ldapproxy. A test that needs the proxy replaces the class."""

from . import _not_faked


class Ldapproxy:
    def __init__(self, *args, **kwargs):
        _not_faked(*args, **kwargs)

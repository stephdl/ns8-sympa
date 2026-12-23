#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

"""A call that a test did not fake must fail it, even where the module catches every Exception."""

import os
import socket
import subprocess
import urllib.request

import pytest


def swallow(call):
    try:
        call()
    except Exception:
        pass


def test_agent_call_not_faked(sm):
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: sm.agent.set_env("SMTP_PORT", "1"))


def test_unknown_agent_name_not_faked(sm):
    # The stub does not define these, and a plain AttributeError would be swallowed
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: sm.agent.redis_connect())
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: sm.agent.assert_exp(False))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: sm.agent.tasks.run("module/mail1", action="list-relay-rules", data={}))
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: sm.agent.tasks.other())


def test_dunder_names_stay_attribute_errors(sm):
    assert not hasattr(sm.agent, "__wrapped__")
    assert not hasattr(sm.agent.tasks, "__wrapped__")


def test_module_call_without_a_fake_fails(sm, monkeypatch):
    # Nothing is faked here: the first agent call of the module fails the test
    monkeypatch.setenv("INBOUND_DOMAIN", "sympa1.invalid")
    with pytest.raises(pytest.fail.Exception, match="agent call not faked"):
        swallow(lambda: sm.ensure_relay_rule("mail-uuid-1"))


@pytest.mark.parametrize("call", [
    lambda: subprocess.run(["true"]),
    lambda: subprocess.Popen(["true"]),
    lambda: os.system("true"),
    lambda: urllib.request.urlopen("http://127.0.0.1:9"),
    lambda: socket.socket().connect(("127.0.0.1", 9)),
    lambda: socket.socket().connect_ex(("127.0.0.1", 9)),
    lambda: socket.socket(type=socket.SOCK_DGRAM).sendto(b"x", ("127.0.0.1", 9)),
    lambda: socket.getaddrinfo("localhost", 9),
], ids=["run", "Popen", "system", "urlopen", "connect", "connect_ex", "sendto", "getaddrinfo"])
def test_command_or_network_not_faked(sm, call):
    with pytest.raises(pytest.fail.Exception, match="command not faked"):
        swallow(call)

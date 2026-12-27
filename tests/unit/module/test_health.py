#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import http.client
import json
import runpy
import signal
import subprocess
import threading
import time

import pytest

import agent
import agent.ldapproxy
import sympa_health
import sympa_lists
from conftest import ROOT

SCRIPT = str(ROOT / "imageroot/actions/get-health/20read")
NOW = 1_800_000_000
FIELDS = ["host", "list_domain", "user_domain", "has_route", "smarthost_enabled", "mail_module",
          "user_domain_found", "web_answers", "lists", "queue"]


def message(age, *recipients):
    return json.dumps({"arrival_time": NOW - age, "recipients": [
        {"address": address, "delay_reason": reason} if reason else {"address": address}
        for address, reason in recipients]})


class Health:
    """The instance around the action, all good until a test changes it."""

    def __init__(self, cluster, monkeypatch, capsys):
        self.cluster = cluster
        self.monkeypatch = monkeypatch
        self.capsys = capsys
        self.route = {"host": "sympa.example.org"}
        self.route_exit = 0
        self.smarthost = {"enabled": True, "host": "smtp.example.org"}
        self.domains = ["example.org"]
        self.status = 200
        self.web_error = None
        self.requests = []
        self.commands = []
        self.answers = {
            "psql": (0, "news\tclosed\t3\nteam\topen\t12\n"),
            "postqueue": (0, message(10, ("a@example.net", "")) + "\n"),
            "inspect": (0, "true\n"),
        }
        self.errors = {}
        for name, value in {"TRAEFIK_HOST": "sympa.example.org", "LIST_DOMAIN": "example.org",
                            "USER_DOMAIN": "example.org", "MAIL_SERVER": "mail-uuid-1",
                            "TCP_PORT": "20009"}.items():
            monkeypatch.setenv(name, value)
        health = self

        class Connection:
            def __init__(self, host, port, timeout):
                health.target = (host, port, timeout)

            def request(self, method, path, headers):
                health.requests.append((method, path, headers))
                if health.web_error:
                    raise health.web_error

            def getresponse(self):
                return type("Response", (), {"status": health.status})()

            def close(self):
                pass

        class FakeLdapproxy:
            def get_domains_list(self):
                health.fail("ldap")
                return list(health.domains)

        def resolve_agent_id(name):
            assert name == "traefik@node"
            return "module/traefik1"

        def tasks_run(agent_id, action, data, extra):
            assert (agent_id, action) == ("module/traefik1", "get-route")
            assert (data, extra) == ({"instance": "sympa1"}, {"isNotificationHidden": True})
            self.fail("route")
            return {"exit_code": self.route_exit, "output": self.route, "error": "task error text"}

        def get_smarthost_settings(rdb):
            self.fail("smarthost")
            return self.smarthost

        monkeypatch.setattr(http.client, "HTTPConnection", Connection)
        monkeypatch.setattr(agent, "resolve_agent_id", resolve_agent_id, raising=False)
        monkeypatch.setattr(agent.tasks, "run", tasks_run, raising=False)
        monkeypatch.setattr(agent, "get_smarthost_settings", get_smarthost_settings, raising=False)
        monkeypatch.setattr(agent.ldapproxy, "Ldapproxy", FakeLdapproxy)
        monkeypatch.setattr(subprocess, "run", self.podman)
        monkeypatch.setattr(time, "time", lambda: NOW)

    def fail(self, what):
        if what in self.errors:
            raise self.errors[what]

    def podman(self, argv, input=None, capture_output=False, text=False):
        self.commands.append(argv)
        for word, (code, output) in self.answers.items():
            if word in argv:
                self.fail(word)
                return subprocess.CompletedProcess(argv, code, output if not code else "", output if code else "")
        pytest.fail(f"podman command not faked by this test: {argv}")

    def run(self):
        runpy.run_path(SCRIPT, run_name="__main__")
        captured = self.capsys.readouterr()
        return json.loads(captured.out), captured.err.splitlines()


@pytest.fixture
def health(cluster, monkeypatch, capsys):
    return Health(cluster, monkeypatch, capsys)


GOOD = {
    "host": "sympa.example.org", "list_domain": "example.org", "user_domain": "example.org",
    "has_route": True, "smarthost_enabled": True, "mail_module": "mail1", "user_domain_found": True,
    "web_answers": True, "lists": {"total": 2, "subscriptions": 15},
    "queue": {"waiting": 1, "stuck": 0, "stuck_reason": None},
}


def test_all_good(health):
    assert health.run() == (GOOD, [])
    assert list(GOOD) == FIELDS
    assert health.target == ("127.0.0.1", 20009, 5)
    assert health.requests == [
        ("GET", "/sympa", {"Host": "sympa.example.org", "User-Agent": "Python-urllib"})]


def test_not_configured(health, monkeypatch):
    for name in ("TRAEFIK_HOST", "LIST_DOMAIN", "USER_DOMAIN", "MAIL_SERVER"):
        monkeypatch.delenv(name)
    health.errors["route"] = AssertionError("no Traefik call expected")
    output, warnings = health.run()
    assert output == {
        "host": "", "list_domain": "", "user_domain": "", "has_route": False, "smarthost_enabled": True,
        "mail_module": "", "user_domain_found": None, "web_answers": None, "lists": None, "queue": None}
    assert warnings == []
    assert health.commands == []
    assert health.requests == []


def only_null(health, field):
    output, warnings = health.run()
    assert output == {**GOOD, field: None}
    assert len(warnings) == 1 and warnings[0].startswith("<4>Cannot read ")
    return warnings[0]


@pytest.mark.parametrize("what,field", [
    ("route", "has_route"), ("smarthost", "smarthost_enabled"), ("ldap", "user_domain_found"),
    ("psql", "lists"), ("postqueue", "queue"),
])
def test_read_that_raises(health, what, field):
    health.errors[what] = OSError("broken")
    only_null(health, field)


def test_mail_server_read_that_raises(health, monkeypatch):
    def broken(*args):
        raise OSError("broken")

    monkeypatch.setattr(agent, "list_service_providers", broken)
    only_null(health, "mail_module")


@pytest.mark.parametrize("command,field", [("psql", "lists"), ("postqueue", "queue")])
def test_command_that_fails(health, command, field):
    health.answers[command] = (125, "no such container\nsecond line\n")
    assert only_null(health, field).endswith("no such container second line")


def test_no_address_in_the_warnings(health):
    health.answers["psql"] = (1, "role boss@example.org, <john doe@example.org>\n")
    assert "@" not in only_null(health, "lists")


def test_mail_server_gone(health, monkeypatch):
    monkeypatch.setenv("MAIL_SERVER", "gone")
    assert health.run() == ({**GOOD, "mail_module": ""}, [])


def test_user_domain_gone(health):
    health.domains = []
    assert health.run() == ({**GOOD, "user_domain_found": False}, [])


def test_no_user_domain(health, monkeypatch):
    monkeypatch.setenv("USER_DOMAIN", "")
    assert health.run() == ({**GOOD, "user_domain": "", "user_domain_found": None}, [])


@pytest.mark.parametrize("smarthost", [{"enabled": False, "host": "smtp.example.org"},
                                       {"enabled": True, "host": ""}])
def test_no_smarthost(health, smarthost):
    health.smarthost = smarthost
    assert health.run()[0]["smarthost_enabled"] is False


def test_no_route(health):
    health.route = {}
    assert health.run() == ({**GOOD, "has_route": False}, [])


def test_route_task_that_fails(health):
    health.route, health.route_exit = {}, 1
    assert only_null(health, "has_route").endswith("get-route exit code 1")


@pytest.mark.parametrize("status", [200, 302])
def test_web_answers(health, status):
    health.status = status
    assert health.run()[0]["web_answers"] is True


FAILURES = [(421, None), (502, None), (200, ConnectionRefusedError("refused")), (200, TimeoutError("timed out"))]


@pytest.mark.parametrize("status,error", FAILURES)
def test_web_fails_while_the_container_runs(health, status, error):
    health.status, health.web_error = status, error
    assert health.run() == ({**GOOD, "web_answers": False}, [])


@pytest.mark.parametrize("inspect", [(0, "false\n"), (125, "no such container\n")])
@pytest.mark.parametrize("status,error", FAILURES)
def test_web_without_container(health, status, error, inspect):
    health.status, health.web_error = status, error
    health.answers["inspect"] = inspect
    only_null(health, "web_answers")


@pytest.mark.parametrize("rows,expected", [
    ("", {"total": 0, "subscriptions": 0}),
    ("a\tclosed\t\nb\topen\t4\nc\topen\t1\n", {"total": 3, "subscriptions": 5}),
])
def test_list_counts(health, rows, expected):
    health.answers["psql"] = (0, rows)
    assert health.run()[0]["lists"] == expected


def test_list_counts_use_the_rows_of_the_lists_page(health):
    health.answers["sh"] = (0, "")
    health.answers = {"sh": health.answers.pop("sh"), **health.answers}
    lists = sympa_lists.get_lists("example.org")
    assert sympa_health.list_counts("example.org") == {
        "total": len(lists), "subscriptions": sum(item["subscribers"] for item in lists)}


def queue(*lines):
    return sympa_health.parse_queue("".join(line + "\n" for line in lines), NOW)


def test_queue_empty():
    assert queue() == {"waiting": 0, "stuck": 0, "stuck_reason": None}


def test_queue_ignores_messages_for_invalid_addresses_only():
    lines = message(9000, ("x@sympa1.invalid", "why"), ("y@SYMPA1.INVALID", "why"))
    assert queue(lines) == {"waiting": 0, "stuck": 0, "stuck_reason": None}


def test_queue_mixed_recipients():
    line = message(9000, ("x@sympa1.invalid", "not this one"), ("a@example.net", ""), ("b@example.net", "this one"))
    assert queue(line) == {"waiting": 1, "stuck": 1, "stuck_reason": "this one"}


@pytest.mark.parametrize("age,stuck", [(3600, 0), (3601, 1)])
def test_queue_stuck_after_one_hour(age, stuck):
    assert queue(message(age, ("a@example.net", "why")))["stuck"] == stuck


def test_queue_reason_of_the_oldest_stuck_message():
    result = queue(message(4000, ("a@example.net", "newer")),
                   message(8000, ("b@example.net", "<b@example.net>: refused")),
                   message(10, ("c@example.net", "fresh")))
    assert result == {"waiting": 3, "stuck": 2, "stuck_reason": "<...>: refused"}


def test_queue_oldest_stuck_message_without_reason():
    result = queue(message(4000, ("a@example.net", "newer")), message(8000, ("b@example.net", "")))
    assert result["stuck_reason"] is None


def test_queue_invalid_line(health):
    health.answers["postqueue"] = (0, message(10, ("a@example.net", "")) + "\nnot json\n")
    only_null(health, "queue")


@pytest.mark.parametrize("text,expected", [
    ("to <user@host.org>: no", "to <...>: no"),
    ('to "john doe"@host.org now', "to ... now"),
    ("to <john doe@host.org>", "to <...>"),
    ('to <"a>b"@host.org>', "to <...>"),
    ("to user@[192.0.2.1] now", "to ... now"),
    ("to user@[IPv6:2001:db8::1] now", "to ... now"),
    ("to o'brien+tag=x/y@host.org. Bye", "to ... Bye"),
    ("from list-owner+user=host.org@example.org", "from ..."),
    ("rfc822;user@host.org", "rfc822;..."),
    ("550 see http://spf.example.net/why?id=user%40host.org now", "550 see http:... now"),
    ("a@host.org,b@host.org", "...,..."),
    ("to rené@exämple.org", "to ..."),
    ("a lone @ here", "a lone ... here"),
    ("connect to mx.example.org[192.0.2.1]:25: timed out", "connect to mx.example.org[192.0.2.1]:25: timed out"),
])
def test_hide_addresses(text, expected):
    assert sympa_health.hide_addresses(text) == expected


def test_time_limit_stops_a_blocked_call():
    previous = signal.getsignal(signal.SIGALRM)
    with pytest.raises(sympa_health.TimeLimit):
        with sympa_health.time_limit(0.05):
            threading.Event().wait(5)
    assert signal.getsignal(signal.SIGALRM) is previous
    assert signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0)


def test_time_limit_clears_the_timer():
    previous = signal.getsignal(signal.SIGALRM)
    with sympa_health.time_limit(30):
        pass
    assert signal.getsignal(signal.SIGALRM) is previous
    assert signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0)


def test_time_limit_is_not_caught_as_a_network_error():
    assert not issubclass(sympa_health.TimeLimit, (TimeoutError, OSError))

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import contextlib
import json
import runpy
import subprocess

import pytest

import agent
import sympa_health
from conftest import ROOT, relay_rule

SCRIPT = str(ROOT / "imageroot/actions/get-mail-link/20read")
# Written by hand: what a Sympa with the open list "team" must have in the mail module
ROBOTS = ["sympa1", "sympa1-request", "sympa1-owner", "sympa1-listmaster", "sympa1-bounce",
          "sympa1-abuse-feedback-report"]
TEAM = ["team", "team-request", "team-editor", "team-unsubscribe", "team-owner"]
ROWS = "old\tclosed\t0\nteam\topen\t12\nnew\tpending\t0\nbad\terror_config\t0\n"
ADDUSER = {"atype": "adduser", "local": "admin"}


def address(local, domain="example.org", inbound="sympa1.invalid", destinations=None):
    if destinations is None:
        destinations = [{"dtype": "external", "name": f"{local}@{inbound}"}]
    return {"atype": "domain", "local": local, "domain": domain, "destinations": destinations}


class Link:
    """The instance around the action, all good until a test changes it."""

    def __init__(self, cluster, monkeypatch, capsys):
        self.mail = cluster.mail
        self.capsys = capsys
        self.psql = (0, ROWS)
        self.commands = []
        self.extras = []
        for name, value in {"TRAEFIK_HOST": "sympa.example.org", "LIST_DOMAIN": "example.org",
                            "MAIL_SERVER": "mail-uuid-1"}.items():
            monkeypatch.setenv(name, value)
        self.mail.rules = [relay_rule()]
        self.mail.addresses = [ADDUSER] + [address(local) for local in ROBOTS + TEAM]
        tasks_run = agent.tasks.run

        def run(agent_id, action, data, extra=None):
            self.extras.append(extra)
            return tasks_run(agent_id, action, data, extra)

        monkeypatch.setattr(agent.tasks, "run", run)
        monkeypatch.setattr(subprocess, "run", self.podman)

    def podman(self, argv, input=None, capture_output=False, text=False):
        assert "psql" in argv, argv
        self.commands.append(argv)
        code, output = self.psql
        return subprocess.CompletedProcess(argv, code, output if not code else "", output if code else "")

    def replace(self, local, entry):
        self.mail.addresses = [a for a in self.mail.addresses if a["local"] != local] + ([entry] if entry else [])

    def called(self):
        return [call[0] for call in self.mail.calls]

    def run(self):
        runpy.run_path(SCRIPT, run_name="__main__")
        captured = self.capsys.readouterr()
        # No action step may show an address or a list name
        assert "@" not in captured.out + captured.err
        assert "team" not in captured.out + captured.err
        return json.loads(captured.out), captured.err.splitlines()


@pytest.fixture
def link(cluster, monkeypatch, capsys):
    return Link(cluster, monkeypatch, capsys)


def result(mail_module="mail1", mail_server_read=True, relay_rule_ok=True, missing_addresses=0):
    return {"mail_module": mail_module, "mail_server_read": mail_server_read,
            "relay_rule_ok": relay_rule_ok, "missing_addresses": missing_addresses}


def test_all_good(link):
    assert link.run() == (result(), [])
    assert link.mail.calls == [("list-relay-rules", {}), ("list-addresses", {})]
    assert link.extras == [{"isNotificationHidden": True}] * 2
    assert link.mail.writes() == []


@pytest.mark.parametrize("rules,ok", [
    ([relay_rule(port="20010")], True),
    ([relay_rule(subject="SYMPA1.Invalid")], True),
    ([], False),
    ([relay_rule(enabled=False)], False),
    ([relay_rule(host="10.5.4.7")], False),
    ([relay_rule(port=20004)], False),
    ([relay_rule(rule_type="sender")], False),
    ([relay_rule(subject="sympa2.invalid")], False),
])
def test_relay_rule(link, rules, ok):
    link.mail.rules = rules
    assert link.run() == (result(relay_rule_ok=ok), [])


@pytest.mark.parametrize("local", ["sympa1-bounce", "team-editor"])
def test_missing_address(link, local):
    link.replace(local, None)
    assert link.run() == (result(missing_addresses=1), [])


def test_only_open_lists_count(link):
    link.mail.addresses = [ADDUSER]
    assert link.run()[0]["missing_addresses"] == len(ROBOTS + TEAM)


@pytest.mark.parametrize("entry", [
    address("team", destinations=[{"dtype": "external", "name": "team@sympa1.invalid"},
                                  {"dtype": "user", "name": "admin"}]),
    address("team", destinations=[{"dtype": "user", "name": "team@sympa1.invalid"}]),
    address("team", inbound="sympa2.invalid"),
    address("team", domain="other.example.org"),
])
def test_address_that_does_not_forward_here(link, entry):
    link.replace("team", entry)
    assert link.run() == (result(missing_addresses=1), [])


def test_address_in_another_case(link):
    link.replace("team", address("Team", domain="Example.ORG", inbound="SYMPA1.invalid"))
    assert link.run() == (result(), [])


@pytest.mark.parametrize("name", ["TRAEFIK_HOST", "LIST_DOMAIN", "MAIL_SERVER", "gone"])
def test_nothing_to_ask(link, monkeypatch, name):
    if name == "gone":
        monkeypatch.setenv("MAIL_SERVER", "gone")
    else:
        monkeypatch.delenv(name)
    assert link.run() == (result("", None, None, None), [])
    assert link.mail.calls == []
    assert link.commands == []


def test_redis_that_cannot_be_read(link, monkeypatch):
    def broken(*args):
        raise OSError("broken")

    monkeypatch.setattr(agent, "list_service_providers", broken)
    output, warnings = link.run()
    assert output == result(None, None, None, None)
    assert warnings == ["<4>Cannot read the mail server: broken"]
    assert link.mail.calls == []


def break_action(link, action, how):
    if how == "exit code":
        link.mail.failing.add(action)
    else:
        link.mail.raising[action] = OSError("no answer for boss@example.org")


HOWS = ["exit code", "exception"]


@pytest.mark.parametrize("how", HOWS)
def test_relay_rules_not_read(link, how):
    break_action(link, "list-relay-rules", how)
    link.replace("team", None)
    output, warnings = link.run()
    assert output == result(mail_server_read=False, relay_rule_ok=None, missing_addresses=1)
    assert len(warnings) == 1 and warnings[0].startswith("<4>Cannot read the relay rule: ")


@pytest.mark.parametrize("how", HOWS)
def test_addresses_not_read(link, how):
    break_action(link, "list-addresses", how)
    output, warnings = link.run()
    assert output == result(mail_server_read=False, missing_addresses=None)
    assert len(warnings) == 1 and warnings[0].startswith("<4>Cannot read the mail addresses: ")


def test_empty_address_list_is_not_read(link):
    link.mail.addresses = []
    output, warnings = link.run()
    assert output == result(mail_server_read=False, missing_addresses=None)
    assert warnings == ["<4>Cannot read the mail addresses: list-addresses returned no address"]


@pytest.mark.parametrize("how", HOWS)
def test_both_reads_fail(link, how):
    break_action(link, "list-relay-rules", how)
    break_action(link, "list-addresses", how)
    output, warnings = link.run()
    assert output == result(mail_server_read=False, relay_rule_ok=None, missing_addresses=None)
    assert len(warnings) == 2


@pytest.mark.parametrize("how", HOWS + ["empty"])
@pytest.mark.parametrize("rules,ok", [([], None), ([relay_rule(host="10.5.4.7")], False)])
def test_relay_rule_without_readable_addresses(link, how, rules, ok):
    link.mail.rules = rules
    if how == "empty":
        link.mail.addresses = []
    else:
        break_action(link, "list-addresses", how)
    assert link.run()[0] == result(mail_server_read=False, relay_rule_ok=ok, missing_addresses=None)


def test_mail_server_that_does_not_answer(link, monkeypatch):
    real = sympa_health.time_limit
    limits = []

    @contextlib.contextmanager
    def short(seconds):
        limits.append(seconds)
        with real(seconds / 100):
            yield

    monkeypatch.setattr(sympa_health, "time_limit", short)
    link.mail.blocking = {"list-relay-rules", "list-addresses"}
    output, warnings = link.run()
    assert output == result(mail_server_read=False, relay_rule_ok=None, missing_addresses=None)
    assert len(warnings) == 2
    assert limits == [3, 10, 8, 8]


@pytest.mark.parametrize("rules,addresses_read,expected", [
    ([relay_rule()], True, result(missing_addresses=None)),
    ([], True, result(relay_rule_ok=False, missing_addresses=None)),
    ([relay_rule()], False, result(mail_server_read=False, missing_addresses=None)),
    ([], False, result(mail_server_read=False, relay_rule_ok=None, missing_addresses=None)),
])
def test_postgresql_stopped(link, rules, addresses_read, expected):
    link.psql = (125, "no such container\n")
    link.mail.rules = rules
    if not addresses_read:
        link.mail.failing = {"list-addresses"}
    output, warnings = link.run()
    assert output == expected
    assert warnings[0].startswith("<4>Cannot read the lists: ")
    assert len(warnings) == (1 if addresses_read else 2)
    assert link.called() == ["list-relay-rules", "list-addresses"]

#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import io
import json
import runpy
import sys

import pytest

import agent
import agent.ldapproxy
import sympa_lists
from conftest import OUR_UUID, ROOT

SCRIPT = str(ROOT / "imageroot/actions/configure-module/01validate")
MAIL = "mail-uuid-1"
HOST = "sympa.example.org"
REQUEST = {"host": HOST, "list_domain": "example.org", "mail_server": MAIL, "user_domain": "",
           "listmasters": ["admin@example.org"]}


class Result:
    def __init__(self, code, out, err):
        self.code = code
        self.out = out
        self.err = err
        self.errors = json.loads(out) if out else []


class Validation:
    """The cluster around the step 01validate, with a request that is valid until a test changes it."""

    def __init__(self, cluster, monkeypatch, capsys):
        self.cluster = cluster
        self.capsys = capsys
        self.used_hosts = set()
        self.routes = {}
        self.route_lookups = []
        self.statuses = []
        self.weights = []
        self.lists = 0
        self.list_counts = 0
        self.ldap_domains = ["example.org"]
        cluster.mail.domains = ["example.org"]
        cluster.redis.hashes["cluster/module_uuid"] = {"sympa1": OUR_UUID}

        def get_route(module_id):
            self.route_lookups.append(module_id)
            return self.routes.get(module_id, {})

        def count_lists():
            self.list_counts += 1
            return self.lists

        ldap_domains = lambda: self.ldap_domains  # noqa: E731

        class FakeLdapproxy:
            def get_domains_list(self):
                return list(ldap_domains())

        monkeypatch.setattr(agent, "http_route_in_use", lambda domain=None, path="": domain in self.used_hosts, raising=False)
        monkeypatch.setattr(agent, "get_route", get_route, raising=False)
        monkeypatch.setattr(agent, "set_status", self.statuses.append, raising=False)
        monkeypatch.setattr(agent, "set_weight", lambda name, weight: self.weights.append((name, weight)), raising=False)
        monkeypatch.setattr(agent.ldapproxy, "Ldapproxy", FakeLdapproxy)
        monkeypatch.setattr(sympa_lists, "count_lists", count_lists)
        self.monkeypatch = monkeypatch

    def run(self, **changes):
        request = {**REQUEST, **changes}
        self.monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
        code = None
        try:
            runpy.run_path(SCRIPT, run_name="__main__")
        except SystemExit as exc:
            code = exc.code
        captured = self.capsys.readouterr()
        return Result(code, captured.out, captured.err)

    def lock(self, list_domain="example.org", mail_server=MAIL, lists=1):
        """An instance that was configured before, with this many lists."""
        self.monkeypatch.setenv("LIST_DOMAIN", list_domain)
        self.monkeypatch.setenv("MAIL_SERVER", mail_server)
        self.lists = lists


@pytest.fixture
def validation(cluster, monkeypatch, capsys):
    return Validation(cluster, monkeypatch, capsys)


def error(field, value, text):
    return {"field": field, "parameter": field, "value": value, "error": text}


def test_a_valid_request_prints_nothing(validation):
    result = validation.run()
    assert (result.code, result.out) == (None, "")
    assert validation.statuses == []


def test_the_step_has_no_progress_weight(validation):
    validation.run()
    assert validation.weights == [("01validate", 0)]


def test_a_failed_request_exits_with_2_and_sets_the_status(validation):
    validation.used_hosts = {HOST}
    result = validation.run()
    assert result.code == 2
    assert validation.statuses == ["validation-failed"]


def test_host_already_used_by_a_route(validation):
    validation.used_hosts = {HOST}
    result = validation.run()
    assert result.errors == [error("host", HOST, "domain_already_used_in_traefik")]


def test_host_is_checked_in_lower_case(validation):
    validation.used_hosts = {HOST}
    result = validation.run(host="Sympa.Example.ORG")
    assert result.errors == [error("host", HOST, "domain_already_used_in_traefik")]


def test_host_with_our_own_route_is_accepted(validation):
    validation.used_hosts = {HOST}
    validation.routes = {"sympa1": {"host": HOST}}
    assert validation.run().out == ""


def test_host_with_the_route_of_the_source_of_a_move_is_accepted(validation):
    validation.used_hosts = {HOST}
    validation.cluster.redis.hashes["cluster/module_uuid"]["sympa7"] = OUR_UUID
    validation.routes = {"sympa7": {"host": HOST}}
    assert validation.run().out == ""


def test_host_with_the_route_of_another_module_is_refused(validation):
    validation.used_hosts = {HOST}
    validation.cluster.redis.hashes["cluster/module_uuid"]["webtop1"] = "44444444-aaaa-bbbb-cccc-000000000004"
    validation.routes = {"webtop1": {"host": HOST}}
    result = validation.run()
    assert result.errors == [error("host", HOST, "domain_already_used_in_traefik")]
    assert "webtop1" not in validation.route_lookups


def test_host_with_the_route_of_a_copy_source_is_refused(validation):
    # A copy has its own UUID: the source keeps its route
    validation.used_hosts = {HOST}
    validation.cluster.redis.hashes["cluster/module_uuid"]["sympa7"] = "55555555-aaaa-bbbb-cccc-000000000005"
    validation.routes = {"sympa7": {"host": HOST}}
    result = validation.run()
    assert [e["error"] for e in result.errors] == ["domain_already_used_in_traefik"]


def test_host_with_our_route_on_another_host_is_refused(validation):
    validation.used_hosts = {HOST}
    validation.routes = {"sympa1": {"host": "old.example.org"}}
    result = validation.run()
    assert [e["error"] for e in result.errors] == ["domain_already_used_in_traefik"]


def test_host_with_a_free_name_does_not_read_the_routes(validation):
    validation.run()
    assert validation.route_lookups == []


def test_mail_server_not_found_stops_the_domain_checks(validation):
    result = validation.run(mail_server="unknown-uuid", list_domain="other.example.com")
    assert result.errors == [error("mail_server", "unknown-uuid", "mail_server_not_found")]
    assert validation.cluster.mail.calls == []


@pytest.mark.parametrize("domain", ["mail.local", "Mail.Local", "dept.mail.local", "a.b.mail.local"])
def test_list_domain_of_the_mail_internal_domain_is_refused(validation, domain):
    validation.cluster.mail.user_domain = "mail.local"
    validation.cluster.mail.domains = [domain.lower()]
    result = validation.run(list_domain=domain)
    assert result.errors == [error("list_domain", domain, "list_domain_is_mail_internal_domain")]
    assert validation.cluster.mail.calls == []


def test_list_domain_that_only_ends_like_the_internal_domain_is_accepted(validation):
    validation.cluster.mail.user_domain = "mail.local"
    validation.cluster.mail.domains = ["notmail.local"]
    assert validation.run(list_domain="notmail.local").out == ""


def test_list_domain_used_by_another_instance_is_refused(validation):
    validation.cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="example.org")
    result = validation.run()
    assert result.errors == [error("list_domain", "example.org", "list_domain_used_by_another_instance")]
    assert validation.cluster.mail.calls == []


def test_list_domain_used_by_another_instance_is_refused_in_any_case(validation):
    validation.cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="Example.ORG")
    result = validation.run(list_domain="EXAMPLE.org")
    assert result.errors == [error("list_domain", "EXAMPLE.org", "list_domain_used_by_another_instance")]


def test_list_domain_of_the_source_of_a_move_is_accepted(validation):
    validation.cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid", LIST_DOMAIN="example.org")
    assert validation.run().out == ""


def test_list_domain_not_in_the_mail_server_is_refused(validation):
    validation.cluster.mail.domains = ["other.example.com"]
    result = validation.run()
    assert result.errors == [error("list_domain", "example.org", "list_domain_not_in_mail_server")]
    assert validation.cluster.mail.calls == [("list-domains", {})]


def test_list_domain_is_matched_in_any_case_with_the_mail_server(validation):
    validation.cluster.mail.domains = ["Example.ORG"]
    assert validation.run(list_domain="eXample.org").out == ""


def test_list_domain_keeps_its_case_in_the_error(validation):
    validation.cluster.mail.domains = []
    result = validation.run(list_domain="Example.ORG")
    assert result.errors == [error("list_domain", "Example.ORG", "list_domain_not_in_mail_server")]


def test_mail_server_that_cannot_list_its_domains_stops_the_step(validation):
    validation.cluster.mail.failing = {"list-domains"}
    result = validation.run()
    assert result.code == 2
    assert result.out == ""
    assert "Cannot list the domains of the mail server" in result.err
    assert validation.statuses == []


def test_user_domain_not_found_is_refused(validation):
    result = validation.run(user_domain="corp.example.com")
    assert result.errors == [error("user_domain", "corp.example.com", "user_domain_not_found")]


def test_user_domain_of_the_cluster_is_accepted(validation):
    validation.ldap_domains = ["corp.example.com", "example.org"]
    assert validation.run(user_domain="corp.example.com").out == ""


def test_without_a_user_domain_the_proxy_is_not_asked(validation, monkeypatch):
    def not_asked(*args):
        pytest.fail("the user domains were read without a user domain")

    monkeypatch.setattr(agent.ldapproxy, "Ldapproxy", not_asked)
    assert validation.run(user_domain="").out == ""


def test_two_errors_come_together_in_the_order_of_the_checks(validation):
    validation.used_hosts = {HOST}
    result = validation.run(user_domain="corp.example.com")
    assert result.code == 2
    assert result.errors == [
        error("host", HOST, "domain_already_used_in_traefik"),
        error("user_domain", "corp.example.com", "user_domain_not_found"),
    ]


def test_every_error_comes_in_one_answer(validation):
    validation.used_hosts = {HOST}
    validation.cluster.mail.domains = []
    validation.lock(list_domain="locked.example.org")
    result = validation.run(user_domain="corp.example.com")
    assert [e["error"] for e in result.errors] == [
        "domain_already_used_in_traefik",
        "list_domain_not_in_mail_server",
        "list_domain_locked",
        "user_domain_not_found",
    ]


def test_list_domain_is_locked_once_a_list_exists(validation):
    validation.lock(list_domain="example.org")
    validation.cluster.mail.domains = ["example.org", "new.example.org"]
    result = validation.run(list_domain="new.example.org")
    assert result.code == 2
    assert result.errors == [error("list_domain", "new.example.org", "list_domain_locked")]


def test_list_domain_is_locked_with_two_lists_too(validation):
    validation.lock(lists=2)
    validation.cluster.mail.domains = ["new.example.org"]
    assert [e["error"] for e in validation.run(list_domain="new.example.org").errors] == ["list_domain_locked"]


def test_list_domain_in_another_case_is_not_a_change(validation):
    validation.lock(list_domain="Example.ORG")
    assert validation.run(list_domain="example.org").out == ""


def test_mail_server_is_locked_once_a_list_exists(validation):
    validation.lock()
    validation.cluster.mail.uuid = "mail-uuid-2"
    result = validation.run(mail_server="mail-uuid-2")
    assert result.errors == [error("mail_server", "mail-uuid-2", "mail_server_locked")]


def test_list_domain_and_mail_server_are_locked_together(validation):
    validation.lock()
    validation.cluster.mail.uuid = "mail-uuid-2"
    validation.cluster.mail.domains = ["new.example.org"]
    result = validation.run(list_domain="new.example.org", mail_server="mail-uuid-2")
    assert [e["error"] for e in result.errors] == ["list_domain_locked", "mail_server_locked"]


def test_the_same_settings_pass_when_a_list_exists(validation):
    validation.lock()
    assert validation.run().out == ""


def test_list_domain_and_mail_server_are_free_when_no_list_exists(validation):
    validation.lock(lists=0)
    validation.cluster.mail.uuid = "mail-uuid-2"
    validation.cluster.mail.domains = ["new.example.org"]
    assert validation.run(list_domain="new.example.org", mail_server="mail-uuid-2").out == ""
    assert validation.list_counts == 1


def test_lists_are_not_counted_before_the_first_configuration(validation):
    assert validation.run().out == ""
    assert validation.list_counts == 0

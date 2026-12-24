#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import io
import json
import runpy
import subprocess
import sys

import pytest

import agent
from agent import ldapproxy
from conftest import OUR_UUID, ROOT

SCRIPT = ROOT / "imageroot/actions/restore-module/50configure"
SYSTEMCTL = (["systemctl", "--user", "enable", "--now", "sympa.service"], {"check": True})
WARNING = "<4>"

BACKUP = {
    "TRAEFIK_HOST": "lists.example.org",
    "LIST_DOMAIN": "example.org",
    "LISTMASTERS": "admin@example.org,boss@example.org",
    "MAIL_SERVER": "mail-uuid-1",
    "USER_DOMAIN": "dom.test",
    "DEFAULT_LANG": "fr-FR",
}


class Restore:
    """Runs the script whole and records what it asked for."""

    def __init__(self, cluster, monkeypatch):
        self.cluster = cluster
        self.monkeypatch = monkeypatch
        self.configure_calls = []
        self.configure_exit = 0
        self.mail_fails = False
        self.route_calls = []
        self.route_used = False
        self.systemctl_calls = []
        self.env_at_start = None
        self.ldap_domains = ["dom.test"]
        self.ldap_asked = 0
        cluster.mail.domains = ["example.org"]
        # The saved SMTP address must come from the node, not from the old environment
        cluster.redis.hashes["node/1/vpn"] = {"ip_address": "10.5.4.9"}
        monkeypatch.setenv("AGENT_ID", "module/sympa1")

        mail_run = agent.tasks.run

        def tasks_run(agent_id, action, data):
            if agent_id != "module/sympa1":
                if self.mail_fails:
                    # A failed answer that still lists the domain: only the exit code can tell
                    return {"exit_code": 1, "output": [{"domain": "example.org"}]}
                return mail_run(agent_id, action, data)
            if action != "configure-module":
                pytest.fail(f"unexpected action of our module: {action}")
            self.configure_calls.append(data)
            return {"exit_code": self.configure_exit, "output": {}}

        def http_route_in_use(domain):
            self.route_calls.append(domain)
            return self.route_used

        def run(command, **kwargs):
            self.systemctl_calls.append((command, kwargs))
            # The service reads the saved address when it starts
            self.env_at_start = list(cluster.env_calls)
            return subprocess.CompletedProcess(command, 0)

        restore = self

        class FakeLdapproxy:
            def get_domains_list(self):
                restore.ldap_asked += 1
                return restore.ldap_domains

        monkeypatch.setattr(agent.tasks, "run", tasks_run, raising=False)
        monkeypatch.setattr(agent, "http_route_in_use", http_route_in_use, raising=False)
        monkeypatch.setattr(subprocess, "run", run)
        monkeypatch.setattr(ldapproxy, "Ldapproxy", FakeLdapproxy)

    def run(self, **changes):
        """Run the script with the backup environment, minus the names set to None. Returns the exit code."""
        env = {**BACKUP, **changes}
        env = {key: value for key, value in env.items() if value is not None}
        self.monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"environment": env})))
        try:
            runpy.run_path(str(SCRIPT), run_name="__main__")
        except SystemExit as exit:
            return exit.code
        return None


@pytest.fixture
def restore(cluster, monkeypatch):
    return Restore(cluster, monkeypatch)


def assert_started_without_configuration(restore, capsys, reason):
    """The lists run, with the SMTP address of the node saved and no configure-module"""
    assert restore.systemctl_calls == [SYSTEMCTL]
    assert restore.configure_calls == []
    assert ("SMTP_BIND_ADDRESS", "10.5.4.9") in restore.cluster.env_calls
    assert ("SMTP_PORT", "20010") in restore.cluster.env_calls
    # Saved before the start, not after
    assert ("SMTP_BIND_ADDRESS", "10.5.4.9") in restore.env_at_start
    assert ("SMTP_PORT", "20010") in restore.env_at_start
    err = capsys.readouterr().err
    assert WARNING + reason + ", open Settings to complete the configuration\n" in err


def test_complete_backup_configures_once_with_the_saved_settings(restore, cluster):
    assert restore.run() is None
    assert restore.configure_calls == [{
        "host": "lists.example.org",
        "lets_encrypt": False,
        "list_domain": "example.org",
        "listmasters": ["admin@example.org", "boss@example.org"],
        "mail_server": "mail-uuid-1",
        "user_domain": "dom.test",
        "default_lang": "fr-FR",
    }]
    assert restore.route_calls == ["lists.example.org"]
    assert restore.systemctl_calls == []
    assert cluster.env_calls == []


def test_complete_backup_does_not_ask_the_mail_server_to_change_anything(restore, cluster):
    restore.run()
    assert cluster.mail.calls == [("list-domains", {})]


def test_empty_listmasters_gives_an_empty_list(restore):
    restore.run(LISTMASTERS="")
    assert restore.configure_calls[0]["listmasters"] == []


def test_listmasters_skip_empty_items(restore):
    restore.run(LISTMASTERS="admin@example.org,,boss@example.org,")
    assert restore.configure_calls[0]["listmasters"] == ["admin@example.org", "boss@example.org"]


def test_missing_default_lang_is_english(restore):
    restore.run(DEFAULT_LANG=None)
    assert restore.configure_calls[0]["default_lang"] == "en-US"


def test_without_user_domain_the_directory_is_not_asked(restore, cluster):
    restore.run(USER_DOMAIN=None)
    assert restore.ldap_asked == 0
    assert restore.configure_calls[0]["user_domain"] == ""
    assert cluster.env_calls == []


def test_empty_user_domain_does_not_ask_the_directory_either(restore):
    restore.run(USER_DOMAIN="")
    assert restore.ldap_asked == 0
    assert restore.configure_calls[0]["user_domain"] == ""


def test_list_domain_in_another_case_in_the_mail_server_is_found(restore, cluster):
    cluster.mail.domains = ["Example.ORG"]
    restore.run()
    assert len(restore.configure_calls) == 1
    assert restore.systemctl_calls == []


def test_existing_user_domain_is_kept(restore, cluster):
    restore.ldap_domains = ["other.test", "dom.test"]
    restore.run()
    assert restore.ldap_asked == 1
    assert restore.configure_calls[0]["user_domain"] == "dom.test"
    assert cluster.env_calls == []


def test_missing_user_domain_is_cleared_with_a_warning_and_the_restore_goes_on(restore, cluster, capsys):
    restore.ldap_domains = ["other.test"]
    assert restore.run() is None
    assert cluster.env_calls == [("USER_DOMAIN", "")]
    assert WARNING + "User domain dom.test does not exist on this cluster, LDAP login is disabled\n" in capsys.readouterr().err
    assert restore.configure_calls[0]["user_domain"] == ""
    assert restore.systemctl_calls == []


def test_missing_user_domain_is_cleared_when_the_lists_start_without_configuration(restore, cluster, capsys):
    restore.ldap_domains = []
    restore.route_used = True
    assert restore.run() == 0
    assert ("USER_DOMAIN", "") in cluster.env_calls
    assert "User domain dom.test does not exist" in capsys.readouterr().err
    assert restore.configure_calls == []


def test_host_used_by_another_application(restore, capsys):
    restore.route_used = True
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Host lists.example.org is used by another application")
    # The mail server is not asked once the host is taken
    assert restore.cluster.mail.calls == []


def test_mail_server_missing_on_this_cluster(restore, capsys):
    assert restore.run(MAIL_SERVER="uuid-of-another-cluster") == 0
    assert_started_without_configuration(restore, capsys, "The mail server of the backup does not exist on this cluster")
    assert restore.cluster.mail.calls == []


def test_list_domain_missing_in_the_mail_server(restore, cluster, capsys):
    cluster.mail.domains = ["other.org"]
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Domain example.org does not exist in the mail server")


def test_mail_server_without_any_domain(restore, cluster, capsys):
    cluster.mail.domains = []
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Domain example.org does not exist in the mail server")


def test_mail_server_that_does_not_answer_counts_as_a_missing_domain(restore, capsys):
    restore.mail_fails = True
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Domain example.org does not exist in the mail server")


def test_list_domain_used_by_another_instance(restore, cluster, capsys):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="example.org")
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Domain example.org is used by sympa2")


def test_list_domain_used_by_another_instance_in_another_case(restore, cluster, capsys):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="EXAMPLE.org")
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Domain example.org is used by sympa2")


def test_list_domain_of_another_instance_is_found_among_two(restore, cluster, capsys):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="other.org")
    cluster.add_instance("sympa3", uuid="33333333-aaaa-bbbb-cccc-000000000003",
                         INBOUND_DOMAIN="sympa3.invalid", LIST_DOMAIN="example.org")
    assert restore.run() == 0
    assert_started_without_configuration(restore, capsys, "Domain example.org is used by sympa3")


def test_list_domain_of_another_instance_on_another_domain_does_not_block(restore, cluster):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="other.org")
    assert restore.run() is None
    assert len(restore.configure_calls) == 1


def test_our_own_list_domain_does_not_block(restore, cluster):
    cluster.redis.hashes["module/sympa1/environment"]["LIST_DOMAIN"] = "example.org"
    assert restore.run() is None
    assert len(restore.configure_calls) == 1
    assert restore.systemctl_calls == []


def test_source_of_a_move_does_not_block(restore, cluster):
    cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid", LIST_DOMAIN="example.org")
    assert restore.run() is None
    assert len(restore.configure_calls) == 1


def test_failed_configure_module_fails_the_restore(restore, capsys):
    restore.configure_exit = 1
    assert restore.run() == 2
    assert "The configure-module subtask failed!" in capsys.readouterr().err
    assert len(restore.configure_calls) == 1
    assert restore.systemctl_calls == []

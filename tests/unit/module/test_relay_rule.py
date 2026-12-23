#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import pytest

from conftest import relay_rule

MAIL = "mail-uuid-1"
# Written by hand: what the mail module must receive for our instance
WANTED = {
    "rule_type": "recipient",
    "rule_subject": "sympa1.invalid",
    "host": "10.5.4.1",
    "port": 20010,
    "mandatory_tls": False,
    "username": "",
    "password": "",
    "enabled": True,
}


def test_ensure_creates_a_missing_rule(cluster, sm, capsys):
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.calls == [("list-relay-rules", {}), ("add-relay-rule", WANTED)]
    assert cluster.mail.rules == [WANTED]
    assert "Relay rule sympa1.invalid -> 10.5.4.1:20010 set on mail1" in capsys.readouterr().err


def test_ensure_keeps_a_right_rule(cluster, sm):
    cluster.mail.rules = [relay_rule()]
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.writes() == []


def test_ensure_accepts_a_port_given_as_text(cluster, sm):
    cluster.mail.rules = [relay_rule(port="20010")]
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.writes() == []


def test_ensure_accepts_a_subject_in_another_case(cluster, sm):
    cluster.mail.rules = [relay_rule(subject="SYMPA1.Invalid")]
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.writes() == []


def test_ensure_ignores_the_rule_of_another_domain(cluster, sm):
    cluster.mail.rules = [relay_rule(subject="other.example.com", host="10.9.9.9")]
    sm.ensure_relay_rule(MAIL)
    assert [call[0] for call in cluster.mail.writes()] == ["add-relay-rule"]
    assert relay_rule(subject="other.example.com", host="10.9.9.9") in cluster.mail.rules


def test_ensure_moves_a_rule_with_an_old_address(cluster, sm):
    cluster.mail.rules = [relay_rule(host="10.5.4.7")]
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.writes() == [("alter-relay-rule", WANTED)]
    assert cluster.mail.rules == [WANTED]


def test_ensure_moves_a_rule_with_an_old_port(cluster, sm):
    cluster.mail.rules = [relay_rule(port=20004)]
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.writes() == [("alter-relay-rule", WANTED)]
    assert cluster.mail.rules == [WANTED]


def test_ensure_enables_a_disabled_rule(cluster, sm):
    cluster.mail.rules = [relay_rule(enabled=False)]
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.writes() == [("alter-relay-rule", WANTED)]


def test_ensure_stops_when_the_mail_server_is_not_found(cluster, sm):
    with pytest.raises(SystemExit) as exc:
        sm.ensure_relay_rule("unknown-uuid")
    assert exc.value.code == 2
    assert cluster.mail.calls == []


@pytest.mark.parametrize("action", ["list-relay-rules", "add-relay-rule"])
def test_ensure_stops_when_a_mail_action_fails_on_a_new_rule(cluster, sm, action):
    cluster.mail.failing = {action}
    with pytest.raises(SystemExit) as exc:
        sm.ensure_relay_rule(MAIL)
    assert exc.value.code == 2
    assert cluster.mail.rules == []


@pytest.mark.parametrize("action", ["list-relay-rules", "alter-relay-rule"])
def test_ensure_stops_when_a_mail_action_fails_on_an_old_rule(cluster, sm, action):
    cluster.mail.rules = [relay_rule(host="10.5.4.7")]
    cluster.mail.failing = {action}
    with pytest.raises(SystemExit) as exc:
        sm.ensure_relay_rule(MAIL)
    assert exc.value.code == 2
    assert cluster.mail.rules == [relay_rule(host="10.5.4.7")]


def test_ensure_stops_when_another_instance_owns_the_domain(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa1.invalid")
    cluster.mail.rules = [relay_rule(host="10.5.4.7")]
    with pytest.raises(SystemExit) as exc:
        sm.ensure_relay_rule(MAIL)
    assert exc.value.code == 2
    assert cluster.mail.calls == []
    assert cluster.mail.rules == [relay_rule(host="10.5.4.7")]


def test_ensure_stops_when_another_instance_owns_the_domain_in_upper_case(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="SYMPA1.INVALID")
    with pytest.raises(SystemExit) as exc:
        sm.ensure_relay_rule(MAIL)
    assert exc.value.code == 2
    assert cluster.mail.calls == []


def test_ensure_goes_on_when_the_other_instance_is_the_source_of_our_move(cluster, sm):
    cluster.add_instance("sympa7", uuid="11111111-aaaa-bbbb-cccc-000000000001", INBOUND_DOMAIN="sympa1.invalid")
    sm.ensure_relay_rule(MAIL)
    assert cluster.mail.rules == [WANTED]


def test_remove_deletes_our_rule(cluster, sm):
    cluster.mail.rules = [relay_rule(), relay_rule(subject="sympa2.invalid", host="10.5.4.2")]
    sm.remove_relay_rule(MAIL)
    assert cluster.mail.writes() == [("remove-relay-rule", {"rule_subject": "sympa1.invalid"})]
    assert cluster.mail.rules == [relay_rule(subject="sympa2.invalid", host="10.5.4.2")]


def test_remove_deletes_our_rule_with_a_port_given_as_text(cluster, sm):
    cluster.mail.rules = [relay_rule(port="20010")]
    sm.remove_relay_rule(MAIL)
    assert [call[0] for call in cluster.mail.writes()] == ["remove-relay-rule"]


def test_remove_keeps_a_rule_taken_over_with_another_address(cluster, sm):
    cluster.mail.rules = [relay_rule(host="10.5.4.9")]
    sm.remove_relay_rule(MAIL)
    assert cluster.mail.writes() == []
    assert cluster.mail.rules == [relay_rule(host="10.5.4.9")]


def test_remove_keeps_a_rule_taken_over_with_another_port(cluster, sm):
    cluster.mail.rules = [relay_rule(port=20004)]
    sm.remove_relay_rule(MAIL)
    assert cluster.mail.writes() == []
    assert cluster.mail.rules == [relay_rule(port=20004)]


def test_remove_does_nothing_without_a_rule(cluster, sm):
    cluster.mail.rules = [relay_rule(subject="sympa2.invalid")]
    sm.remove_relay_rule(MAIL)
    assert cluster.mail.writes() == []


def test_remove_does_not_fail_without_the_mail_server(cluster, sm, capsys):
    sm.remove_relay_rule("unknown-uuid")
    assert cluster.mail.calls == []
    assert capsys.readouterr().err == "<4>Mail server unknown-uuid not found, relay rule not removed\n"


def test_remove_only_warns_when_the_removal_fails(cluster, sm, capsys):
    cluster.mail.rules = [relay_rule()]
    cluster.mail.failing = {"remove-relay-rule"}
    sm.remove_relay_rule(MAIL)
    assert capsys.readouterr().err == "<4>remove-relay-rule failed on mail1\n"


def test_remove_stops_when_the_list_fails(cluster, sm):
    cluster.mail.failing = {"list-relay-rules"}
    with pytest.raises(SystemExit) as exc:
        sm.remove_relay_rule(MAIL)
    assert exc.value.code == 2


@pytest.mark.parametrize("value", [None, ""])
def test_remove_does_nothing_without_an_inbound_domain(cluster, sm, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("INBOUND_DOMAIN")
    else:
        monkeypatch.setenv("INBOUND_DOMAIN", value)
    cluster.mail.rules = [relay_rule()]
    sm.remove_relay_rule(MAIL)
    assert cluster.mail.calls == []


def test_remove_keeps_a_rule_when_our_address_is_not_set(cluster, sm, monkeypatch):
    monkeypatch.delenv("SMTP_BIND_ADDRESS")
    cluster.mail.rules = [relay_rule()]
    sm.remove_relay_rule(MAIL)
    assert cluster.mail.writes() == []

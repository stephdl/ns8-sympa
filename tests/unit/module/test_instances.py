#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#


from conftest import OUR_UUID



def test_owner_is_none_in_a_cluster_with_only_us(cluster, sm):
    assert sm.inbound_domain_owner(cluster.redis, "sympa1.invalid") is None


def test_owner_finds_the_right_instance_among_two(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid")
    cluster.add_instance("sympa3", uuid="33333333-aaaa-bbbb-cccc-000000000003", INBOUND_DOMAIN="sympa3.invalid")
    assert sm.inbound_domain_owner(cluster.redis, "sympa3.invalid") == "sympa3"
    assert sm.inbound_domain_owner(cluster.redis, "sympa2.invalid") == "sympa2"
    assert sm.inbound_domain_owner(cluster.redis, "sympa4.invalid") is None


def test_owner_ignores_the_case_of_the_stored_domain(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="SYMPA2.Invalid")
    assert sm.inbound_domain_owner(cluster.redis, "sympa2.invalid") == "sympa2"


def test_owner_ignores_the_case_of_the_asked_domain(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid")
    assert sm.inbound_domain_owner(cluster.redis, "SYMPA2.INVALID") == "sympa2"


def test_owner_is_never_our_own_module(cluster, sm):
    assert sm.inbound_domain_owner(cluster.redis, "sympa1.invalid") is None
    assert sm.inbound_domain_owner(cluster.redis, "SYMPA1.INVALID") is None


def test_owner_skips_a_module_that_is_not_sympa(cluster, sm):
    cluster.add_instance("mail1", uuid="mail-uuid-1")
    cluster.add_instance("webtop1", INBOUND_DOMAIN="")
    assert sm.inbound_domain_owner(cluster.redis, "") is None


def test_owner_skips_the_source_of_a_move(cluster, sm):
    cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid")
    assert sm.inbound_domain_owner(cluster.redis, "sympa1.invalid") is None


def test_owner_sees_another_instance_next_to_the_source_of_a_move(cluster, sm):
    cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid")
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa1.invalid")
    assert sm.inbound_domain_owner(cluster.redis, "sympa1.invalid") == "sympa2"


def test_owner_skips_a_module_without_an_environment(cluster, sm):
    cluster.redis.hashes["cluster/module_node"]["ghost1"] = "1"
    assert sm.inbound_domain_owner(cluster.redis, "sympa1.invalid") is None


def test_free_domain_is_the_module_id_when_nobody_uses_it(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid")
    assert sm.free_inbound_domain(cluster.redis) == "sympa1.invalid"


def test_free_domain_adds_the_uuid_when_another_instance_uses_the_name(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa1.invalid")
    assert sm.free_inbound_domain(cluster.redis) == "sympa1-11111111.invalid"


def test_free_domain_adds_the_uuid_when_the_name_is_used_in_upper_case(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="SYMPA1.INVALID")
    assert sm.free_inbound_domain(cluster.redis) == "sympa1-11111111.invalid"


def test_free_domain_ignores_the_source_of_a_move(cluster, sm):
    cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid")
    assert sm.free_inbound_domain(cluster.redis) == "sympa1.invalid"


def test_domains_in_use_is_empty_with_only_us(cluster, sm):
    cluster.redis.hashes["module/sympa1/environment"]["LIST_DOMAIN"] = "lists.example.com"
    assert sm.list_domains_in_use(cluster.redis) == {}


def test_domains_in_use_maps_each_domain_to_its_instance(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="lists.example.com")
    cluster.add_instance("sympa3", uuid="33333333-aaaa-bbbb-cccc-000000000003",
                         INBOUND_DOMAIN="sympa3.invalid", LIST_DOMAIN="news.example.org")
    assert sm.list_domains_in_use(cluster.redis) == {
        "lists.example.com": "sympa2",
        "news.example.org": "sympa3",
    }


def test_domains_in_use_are_in_lower_case(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="Lists.Example.COM")
    assert sm.list_domains_in_use(cluster.redis) == {"lists.example.com": "sympa2"}


def test_domains_in_use_skips_an_instance_without_a_list_domain(cluster, sm):
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid")
    cluster.add_instance("sympa3", uuid="33333333-aaaa-bbbb-cccc-000000000003",
                         INBOUND_DOMAIN="sympa3.invalid", LIST_DOMAIN="")
    assert sm.list_domains_in_use(cluster.redis) == {}


def test_domains_in_use_skips_a_module_that_is_not_sympa(cluster, sm):
    cluster.add_instance("mail1", uuid="mail-uuid-1", LIST_DOMAIN="mail.example.com")
    assert sm.list_domains_in_use(cluster.redis) == {}


def test_domains_in_use_skips_the_source_of_a_move(cluster, sm):
    cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid", LIST_DOMAIN="lists.example.com")
    assert sm.list_domains_in_use(cluster.redis) == {}


def test_domains_in_use_keeps_another_instance_next_to_the_source_of_a_move(cluster, sm):
    cluster.add_instance("sympa7", uuid=OUR_UUID, INBOUND_DOMAIN="sympa1.invalid", LIST_DOMAIN="lists.example.com")
    cluster.add_instance("sympa2", INBOUND_DOMAIN="sympa2.invalid", LIST_DOMAIN="news.example.org")
    assert sm.list_domains_in_use(cluster.redis) == {"news.example.org": "sympa2"}


def test_smtp_endpoint_is_the_vpn_address_and_the_second_port(cluster, sm):
    sm.set_smtp_endpoint(cluster.redis)
    assert cluster.env_calls == [("SMTP_BIND_ADDRESS", "10.5.4.1"), ("SMTP_PORT", "20010")]


def test_smtp_endpoint_follows_the_node_of_the_module(cluster, sm, monkeypatch):
    cluster.redis.hashes["node/2/vpn"] = {"ip_address": "10.5.4.2"}
    monkeypatch.setenv("NODE_ID", "2")
    monkeypatch.setenv("TCP_PORTS", "20019,20020,20021")
    sm.set_smtp_endpoint(cluster.redis)
    assert cluster.env_calls == [("SMTP_BIND_ADDRESS", "10.5.4.2"), ("SMTP_PORT", "20020")]


def test_robot_local_parts_use_the_instance_prefix(cluster, sm):
    assert sm.robot_local_parts() == [
        "sympa1", "sympa1-request", "sympa1-owner", "sympa1-listmaster", "sympa1-bounce",
        "sympa1-abuse-feedback-report",
    ]


def test_robot_local_parts_keep_the_uuid_of_a_renamed_domain(cluster, sm, monkeypatch):
    monkeypatch.setenv("INBOUND_DOMAIN", "sympa1-11111111.invalid")
    assert sm.robot_local_parts()[:2] == ["sympa1-11111111", "sympa1-11111111-request"]


def test_robot_prefix_drops_only_the_end_of_the_domain(cluster, sm, monkeypatch):
    monkeypatch.setenv("INBOUND_DOMAIN", "a.invalid.example.com")
    assert sm.robot_prefix() == "a.invalid.example.com"


def test_list_local_parts(sm):
    assert sm.list_local_parts("news") == [
        "news", "news-request", "news-editor", "news-unsubscribe", "news-owner",
    ]

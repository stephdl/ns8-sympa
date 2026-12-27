#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

import copy
import os
import pathlib
import socket
import subprocess
import sys
import threading
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "tests/unit/stubs"), str(ROOT / "imageroot/pypkg")]

import agent  # noqa: E402
import sympa_mail  # noqa: E402

OUR_UUID = "11111111-aaaa-bbbb-cccc-000000000001"
MODULE_VARIABLES = [
    "MODULE_ID", "MODULE_UUID", "NODE_ID", "TCP_PORTS", "INBOUND_DOMAIN", "LIST_DOMAIN",
    "SMTP_BIND_ADDRESS", "SMTP_PORT", "MAIL_SERVER",
]


@pytest.fixture(autouse=True)
def guards(monkeypatch):
    """No real command, request or connection in a test, even where the module catches every Exception."""

    def not_faked(*args, **kwargs):
        pytest.fail(f"command not faked by this test: {args}")

    monkeypatch.setattr(subprocess, "run", not_faked)
    monkeypatch.setattr(subprocess, "Popen", not_faked)
    monkeypatch.setattr(os, "system", not_faked)
    monkeypatch.setattr(urllib.request, "urlopen", not_faked)
    for name in ("connect", "connect_ex", "sendto"):
        monkeypatch.setattr(socket.socket, name, not_faked)
    monkeypatch.setattr(socket, "getaddrinfo", not_faked)


@pytest.fixture
def sm(tmp_path, monkeypatch):
    """The relay rule library, in an empty directory and without the variables of a module."""
    for key in MODULE_VARIABLES:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    return sympa_mail


class FakeRedis:
    """The hashes of the cluster that the module reads."""

    def __init__(self):
        self.hashes = {"cluster/module_node": {}}

    def _hash(self, key):
        if key not in self.hashes:
            pytest.fail(f"redis key not faked by this test: {key}")
        return self.hashes[key]

    def hkeys(self, key):
        return list(self._hash(key))

    def hgetall(self, key):
        # A module that left the cluster has no environment hash
        return dict(self.hashes.get(key, {})) if key.startswith("module/") else dict(self._hash(key))

    def hget(self, key, field):
        return self._hash(key).get(field)


class FakeMail:
    """A mail module that keeps relay rules and addresses, and answers its actions."""

    def __init__(self, module_id, uuid):
        self.module_id = module_id
        self.uuid = uuid
        self.rules = []
        self.domains = []
        self.user_domain = ""
        self.calls = []
        self.failing = set()
        self.addresses = []
        self.raising = {}
        self.blocking = set()

    def writes(self):
        return [call for call in self.calls if call[0] not in ("list-relay-rules", "list-addresses")]

    def run(self, action, data):
        self.calls.append((action, copy.deepcopy(data)))
        if action in self.blocking:
            threading.Event().wait(5)
            pytest.fail(f"nothing stopped the blocked call: {action}")
        if action in self.raising:
            raise self.raising[action]
        if action in self.failing:
            return {"exit_code": 1, "output": {}}
        if action == "list-relay-rules":
            return {"exit_code": 0, "output": {"rules": copy.deepcopy(self.rules)}}
        if action == "list-addresses":
            return {"exit_code": 0, "output": {"addresses": copy.deepcopy(self.addresses)}}
        if action == "list-domains":
            return {"exit_code": 0, "output": [{"domain": domain} for domain in self.domains]}
        # Like the mail module: subjects and types are compared exactly
        subject = data["rule_subject"]
        found = [r for r in self.rules if r["rule_subject"] == subject]
        if action == "add-relay-rule":
            if found:
                return {"exit_code": 4, "output": {}}
            self.rules.append(copy.deepcopy(data))
        elif action == "alter-relay-rule":
            found = [r for r in found if r["rule_type"] == data["rule_type"]]
            if not found:
                return {"exit_code": 2, "output": {"error": "relay_not_found"}}
            # The real action updates these fields only: the type and the subject stay
            for field in ("host", "port", "username", "password", "enabled", "mandatory_tls"):
                found[0][field] = data[field]
        elif action == "remove-relay-rule":
            if not found:
                return {"exit_code": 2, "output": {}}
            self.rules = [r for r in self.rules if r["rule_subject"] != subject]
        else:
            pytest.fail(f"mail action not faked by this test: {action}")
        return {"exit_code": 0, "output": {}}


class Cluster:
    def __init__(self, redis, mail, env_calls):
        self.redis = redis
        self.mail = mail
        self.env_calls = env_calls

    def add_instance(self, module_id, uuid="22222222-aaaa-bbbb-cccc-000000000002", **env):
        """Another module in the cluster. Pass INBOUND_DOMAIN and LIST_DOMAIN to make it a Sympa."""
        self.redis.hashes["cluster/module_node"][module_id] = "1"
        self.redis.hashes[f"module/{module_id}/environment"] = {"MODULE_UUID": uuid, **env}


@pytest.fixture
def cluster(sm, monkeypatch):
    """Our instance, sympa1 on node 1, a mail module that holds no rule yet, and the agent calls faked."""
    monkeypatch.setenv("MODULE_ID", "sympa1")
    monkeypatch.setenv("MODULE_UUID", OUR_UUID)
    monkeypatch.setenv("NODE_ID", "1")
    monkeypatch.setenv("TCP_PORTS", "20009,20010")
    monkeypatch.setenv("INBOUND_DOMAIN", "sympa1.invalid")
    monkeypatch.setenv("SMTP_BIND_ADDRESS", "10.5.4.1")
    monkeypatch.setenv("SMTP_PORT", "20010")

    redis = FakeRedis()
    redis.hashes["cluster/module_node"]["sympa1"] = "1"
    redis.hashes["module/sympa1/environment"] = {"MODULE_UUID": OUR_UUID, "INBOUND_DOMAIN": "sympa1.invalid"}
    redis.hashes["node/1/vpn"] = {"ip_address": "10.5.4.1"}
    mail = FakeMail("mail1", "mail-uuid-1")
    env_calls = []

    def redis_connect(use_replica=False):
        # The module reads only: a write connection would be a change
        if use_replica is not True:
            pytest.fail("redis_connect without use_replica")
        return redis

    def list_service_providers(rdb, service, transport, filter):
        if (rdb, service, transport) != (redis, "imap", "tcp"):
            pytest.fail(f"unexpected provider lookup: {service} {transport}")
        if filter == {"module_uuid": mail.uuid}:
            return [{"module_id": mail.module_id, "user_domain": mail.user_domain}]
        return []

    def tasks_run(agent_id, action, data, extra=None):
        if agent_id != f"module/{mail.module_id}":
            pytest.fail(f"unexpected module called: {agent_id}")
        return mail.run(action, data)

    def assert_exp(exp, message=""):
        # SystemExit like the core: except Exception does not catch it
        if not exp:
            print(message, file=sys.stderr)
            raise SystemExit(2)

    monkeypatch.setattr(agent, "redis_connect", redis_connect, raising=False)
    monkeypatch.setattr(agent, "list_service_providers", list_service_providers, raising=False)
    monkeypatch.setattr(agent, "assert_exp", assert_exp, raising=False)
    monkeypatch.setattr(agent, "set_env", lambda name, value: env_calls.append((name, value)), raising=False)
    monkeypatch.setattr(agent.tasks, "run", tasks_run, raising=False)
    return Cluster(redis, mail, env_calls)


def relay_rule(subject="sympa1.invalid", host="10.5.4.1", port=20010, **fields):
    rule = {"rule_type": "recipient", "rule_subject": subject, "host": host, "port": port,
            "mandatory_tls": False, "username": "", "password": "", "enabled": True}
    rule.update(fields)
    return rule

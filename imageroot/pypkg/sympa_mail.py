#
# Copyright (C) 2026 Nethesis S.r.l.
# SPDX-License-Identifier: GPL-3.0-or-later
#

#
# Relay rule on the mail module: <local>@<INBOUND_DOMAIN> goes to our Postfix
#

import os
import sys
import agent


def set_smtp_endpoint(rdb):
    """Publish our Postfix on the cluster VPN, so the mail module reaches it from any node"""
    node_id = os.environ['NODE_ID']
    agent.set_env("SMTP_BIND_ADDRESS", rdb.hget(f'node/{node_id}/vpn', 'ip_address'))
    agent.set_env("SMTP_PORT", os.environ["TCP_PORTS"].split(",")[1])


def mail_module_id(rdb, mail_uuid):
    providers = agent.list_service_providers(rdb, 'imap', 'tcp', {'module_uuid': mail_uuid})
    return providers[0]['module_id'] if providers else None


def _run(module_id, action, data, **kwargs):
    return agent.tasks.run(f"module/{module_id}", action=action, data=data, **kwargs)


def _rule_of(rules, subject):
    return next((rule for rule in rules if rule['rule_subject'].lower() == subject.lower()), None)


def _rule_is_right(rule, host, port):
    return bool(rule and rule['rule_type'] == 'recipient' and rule['host'] == host
                and int(rule['port']) == port and rule['enabled'])


def _find_rule(module_id, subject):
    result = _run(module_id, 'list-relay-rules', {})
    agent.assert_exp(result['exit_code'] == 0, f"list-relay-rules failed on {module_id}")
    return _rule_of(result['output'].get('rules', []), subject)


def ensure_relay_rule(mail_uuid):
    """Create the rule, or move it to our current address and port"""
    rdb = agent.redis_connect(use_replica=True)
    module_id = mail_module_id(rdb, mail_uuid)
    agent.assert_exp(module_id is not None, f"Mail server {mail_uuid} not found")
    subject = os.environ["INBOUND_DOMAIN"]
    other = inbound_domain_owner(rdb, subject)
    agent.assert_exp(other is None, f"Inbound domain {subject} is used by {other}: its relay rule is not changed")
    host = os.environ["SMTP_BIND_ADDRESS"]
    port = int(os.environ["SMTP_PORT"])

    rule = _find_rule(module_id, subject)
    if _rule_is_right(rule, host, port):
        return

    rule_data = {
        "rule_type": "recipient",
        "rule_subject": subject,
        "host": host,
        "port": port,
        "mandatory_tls": False,
        "username": "",
        "password": "",
        "enabled": True,
    }
    # After a restore or a move the rule still points to the old node: update
    # it in place, so list mail always has a route
    action = 'alter-relay-rule' if rule else 'add-relay-rule'
    result = _run(module_id, action, rule_data)
    agent.assert_exp(result['exit_code'] == 0, f"{action} failed on {module_id}")
    print(f"Relay rule {subject} -> {host}:{port} set on {module_id}", file=sys.stderr)


def remove_relay_rule(mail_uuid):
    """Remove the rule only if it still points to this instance"""
    rdb = agent.redis_connect(use_replica=True)
    module_id = mail_module_id(rdb, mail_uuid)
    if module_id is None:
        print(agent.SD_WARNING + f"Mail server {mail_uuid} not found, relay rule not removed", file=sys.stderr)
        return
    subject = os.environ.get("INBOUND_DOMAIN", "")
    rule = _find_rule(module_id, subject) if subject else None
    # A move installs the new instance first: never remove a rule it already took over
    if not rule or rule['host'] != os.environ.get("SMTP_BIND_ADDRESS") \
            or str(rule['port']) != os.environ.get("SMTP_PORT"):
        return
    result = _run(module_id, 'remove-relay-rule', {'rule_subject': subject})
    if result['exit_code'] != 0:
        print(agent.SD_WARNING + f"remove-relay-rule failed on {module_id}", file=sys.stderr)


def _read(module_id, action):
    # Not agent.assert_exp: SystemExit would fail the whole read-only action
    result = _run(module_id, action, {}, extra={"isNotificationHidden": True})
    if result['exit_code'] != 0:
        raise RuntimeError(f"{action} exit code {result['exit_code']}")
    return result['output']


def relay_rules(module_id):
    return _read(module_id, 'list-relay-rules')['rules']


def relay_rule_ok(rules):
    rule = _rule_of(rules, os.environ["INBOUND_DOMAIN"])
    return _rule_is_right(rule, os.environ["SMTP_BIND_ADDRESS"], int(os.environ["SMTP_PORT"]))


def mail_addresses(module_id):
    addresses = _read(module_id, 'list-addresses')['addresses']
    # An unreadable database gives an empty list with exit code 0: postmaster is always there otherwise
    if not addresses:
        raise RuntimeError("list-addresses returned no address")
    return addresses


#
# Mail addresses of Sympa. The mail module does not let us create them: the
# UI declares them with the token of the logged admin.
#

# Robot addresses of the EPEL package, before the instance prefix
LEGACY_ROBOT_LOCAL_PARTS = ["sympa", "sympa-request", "sympa-owner", "listmaster", "bounce", "abuse-feedback-report"]
ROBOT_SUFFIXES = ["", "-request", "-owner", "-listmaster", "-bounce", "-abuse-feedback-report"]
# Addresses of one list, from Sympa default/list_aliases.tt2
LIST_SUFFIXES = ["", "-request", "-editor", "-unsubscribe", "-owner"]


def robot_prefix():
    return os.environ.get("INBOUND_DOMAIN", "").removesuffix(".invalid")


def robot_local_parts():
    """sympa1, sympa1-request, ... set in sympa.conf by the entrypoint"""
    return [robot_prefix() + suffix for suffix in ROBOT_SUFFIXES]


def list_local_parts(name):
    return [name + suffix for suffix in LIST_SUFFIXES]


def missing_addresses(addresses, domain, local_parts):
    """Number of local parts that do not forward to this instance, as forwardsTo in the UI"""
    inbound = os.environ["INBOUND_DOMAIN"]
    forwarding = set()
    for address in addresses:
        if address['atype'] != 'domain' or address['domain'].lower() != domain.lower():
            continue
        destinations = address['destinations']
        if len(destinations) == 1 and destinations[0]['dtype'] == 'external' \
                and destinations[0]['name'].lower() == f"{address['local']}@{inbound}".lower():
            forwarding.add(address['local'].lower())
    return len({local.lower() for local in local_parts} - forwarding)


def _other_instances(rdb):
    """Environment of the other Sympa instances, as (module_id, env).

    INBOUND_DOMAIN marks a Sympa instance. The source of a move has our
    UUID and is not another instance.
    """
    for module_id in rdb.hkeys('cluster/module_node'):
        if module_id == os.environ['MODULE_ID']:
            continue
        env = rdb.hgetall(f'module/{module_id}/environment')
        if env.get('INBOUND_DOMAIN') and env.get('MODULE_UUID') != os.environ['MODULE_UUID']:
            yield module_id, env


def inbound_domain_owner(rdb, inbound):
    """Module ID of another Sympa instance with this inbound domain, or None.

    Two instances with the same inbound domain would share one relay rule,
    and the mail of one would go to the other.
    """
    for module_id, env in _other_instances(rdb):
        if env['INBOUND_DOMAIN'].lower() == inbound.lower():
            return module_id
    return None


def free_inbound_domain(rdb):
    """A new inbound domain from our module ID, not used by another instance"""
    candidate = os.environ["MODULE_ID"] + ".invalid"
    if inbound_domain_owner(rdb, candidate):
        candidate = os.environ["MODULE_ID"] + "-" + os.environ["MODULE_UUID"][:8] + ".invalid"
    return candidate


def list_domains_in_use(rdb):
    """List domains of the other Sympa instances: {domain: module_id}.

    Sympa runs one robot per domain, and two instances on one domain would
    fight over the same list addresses in the mail module.
    """
    return {env['LIST_DOMAIN'].lower(): module_id
            for module_id, env in _other_instances(rdb) if env.get('LIST_DOMAIN')}

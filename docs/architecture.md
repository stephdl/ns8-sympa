# Architecture

**English** · [Français](fr/architecture.md) · [Español](es/architecture.md) · [Italiano](it/architecture.md) · [Deutsch](de/architecture.md)

How ns8-sympa works inside. For the daily use of the module, see the
[admin guide](admin-guide.md).

## Mail flow

```mermaid
flowchart TB
    I[Internet] -- ":25" --> M["Mail application<br/>antispam"]
    M -- "address mylist@example.org<br/>forwards to mylist@sympa1.invalid" --> R["relay rule sympa1.invalid<br/>recipient type"]
    R -- "smtp to node VPN address<br/>and module SMTP port" --> P
    subgraph Pod["rootless pod sympa"]
        P["postfix-app<br/>relay_domains = sympa1.invalid"]
        D["sympa-deliver<br/>pipe"]
        Q[("Sympa spools")]
        S["sympa-app<br/>sympa_msg, bulk, bounced,<br/>archived, task_manager"]
        P --> D --> Q --> S
        S -- "sendmail" --> P
    end
    P -- "relayhost" --> SH["cluster smarthost"] --> O[Subscribers]
```

The module Postfix accepts mail only for the inbound domain, so it cannot be used as an open
relay. Without a smarthost, outgoing mail waits in its queue with `4.3.2 smarthost is not
configured`. It never sends mail directly.

Each instance has an inbound domain, `<module_id>.invalid`, saved in `INBOUND_DOMAIN`. The
`.invalid` top level domain never resolves, so this mail cannot leave the cluster by mistake. The
Sympa addresses take their prefix from it, so they survive a restore and a move.

### Relay rule

At each configuration, the module creates a `recipient` relay rule on the selected Mail
application: `<INBOUND_DOMAIN>` goes to the module Postfix, published on the VPN address of the
node and the second TCP port given by the core. When the rule already exists, for example after a
restore or a move, the module updates it with `alter-relay-rule`. When the mail server changes,
the rule is removed from the previous one. When the instance is removed, the rule is removed only
if it still points to this instance. The `mailadm` role changes the relay rules and reads the
addresses, it cannot create or remove them.

### Delivery to Sympa

Postfix hands each message to `sympa-deliver`, which maps `<local>@<INBOUND_DOMAIN>` to the list
domain:

| Local part | Goes to |
| --- | --- |
| `sympa1-bounce`, `sympa1-abuse-feedback-report` | bounce queue |
| `sympa1`, `sympa1-listmaster` | Sympa queue |
| `sympa1-request`, `sympa1-owner` | listmaster, bounces dropped |
| `<list>-owner` | bounce queue of the list |
| anything else | Sympa queue |

A bounce sent to `sympa1-request` or `sympa1-owner` is dropped: a listmaster address that bounces
would loop forever. VERP bounce addresses like `sympa1-bounce+...@example.org` work with the
single bounce address: the Mail application keeps the `+` extension when it forwards.

## Web

```mermaid
flowchart LR
    B[Browser] -- "https://host/sympa" --> T["Traefik :443"]
    T -- "127.0.0.1:TCP_PORT" --> N["wwsympa-app<br/>nginx :8080"]
    N -- "FastCGI 127.0.0.1:9000" --> W["wwsympa.fcgi<br/>3 workers"]
    W -- "accountprovider = 10.0.2.2" --> L["LDAP proxy of the node"]
```

Traefik always redirects HTTP to HTTPS, as the wwsympa cookies are secure only over HTTPS. Login
first tries LDAP, with `uid` on OpenLDAP or `sAMAccountName` on Active Directory, or the `mail`
attribute, then the Sympa accounts.

## Containers

The rootless pod `sympa` uses slirp4netns with `allow_host_loopback`. The node loopback is
`10.0.2.2` inside the pod: the name `accountprovider` points to it, and a smarthost on
`127.0.0.1` of the node is reached there too.

| Service | Image | Role |
| --- | --- | --- |
| `postgresql-app.service` | `docker.io/postgres`, 18 | database `sympa` |
| `sympa-app.service` | `ghcr.io/stephdl/sympa-app` | `sympa_msg`, `bulk`, `bounced`, `archived`, `task_manager` |
| `postfix-app.service` | `ghcr.io/stephdl/sympa-app` | inbound SMTP from the Mail application, relay to the smarthost |
| `wwsympa-app.service` | `ghcr.io/stephdl/sympa-app` | nginx and the wwsympa FastCGI backend |

`sympa-app` is built in this repository from Rocky Linux with the EPEL packages `sympa` and
`sympa-nginx`. Renovate follows the EPEL version. The three Sympa containers render their
configuration from environment variables at each start. The `sympa-app` container creates or
upgrades the database schema when it starts. If one Sympa daemon exits, the container stops and
systemd restarts it.

`sympa.service` creates the pod and runs `bin/sympa-config` before. `sympa-config` writes:

- `state/sympa.env`: domain, listmasters, web URL, inbound domain, robot prefix, language,
- `state/secrets/ldap.env`: user domain connection, mode 0600,
- `state/secrets/smarthost.env`: smarthost settings, mode 0600.

When the user domain or the smarthost cannot be read, it keeps the previous file, so the pod
still starts. `create-module` generates the database password and the Sympa cookie secret in
`state/secrets/`. No secret is stored in the module environment.

Sympa runs with `dmarc_protection.mode dmarc_reject` and Postfix accepts messages up to 100 MB.

### Volumes

| Volume | Holds | Backup |
| --- | --- | --- |
| `sympa-etc` | `/etc/sympa`, generated configuration and list templates | yes |
| `sympa-data` | `/var/lib/sympa`, list configurations and web archives, can go on an additional disk | yes |
| `sympa-spool` | `/var/spool/sympa` | yes |
| `postfix-queue` | the module Postfix queue | no |
| `postgres-data` | the database | through a dump |

## Backup and restore

```mermaid
flowchart LR
    DB[("postgres-data")] -- "module-dump-state<br/>pg_dump" --> F["state/sympa.pg_dump"]
    F --> R[("Restic backup")]
    V["sympa-etc, sympa-data,<br/>sympa-spool"] --> R
    S["secrets: postgres.env,<br/>sympa.env"] --> R
    R -- "restore-module" --> T["temporary PostgreSQL,<br/>no network, pg_restore"]
    T --> C["configure-module<br/>Let's Encrypt off"]
```

`restore-module` copies the settings back and keeps the inbound domain. If another instance
uses it, it takes `<module_id>.invalid`, or `<module_id>-<uuid>.invalid`. It loads the dump in a
temporary PostgreSQL container with no network. Then it runs `configure-module`, or starts the
pod without route and relay rule when the configuration cannot work on this cluster.

`clone-module` without `replace` gives the copy its own inbound domain and restarts it, without
route and relay rule. With `replace`, a move, it takes back the inbound domain of the source and
runs `configure-module`.

## Events and update

- `smarthost-changed`: restarts the pod, so Postfix reads the new settings.
- `user-domain-changed`: restarts the pod when the configured user domain changed.
- `update-module.d/20restart`: restarts the pod on the new images. Sympa upgrades its schema at
  start.

## Actions

| Action | Does |
| --- | --- |
| `create-module` | database password and cookie secret |
| `configure-module` | validates, sets the environment and the route, restarts the pod, waits for the SMTP greeting, sets the relay rule |
| `get-configuration` | settings, mail servers, user domains, smarthost state, domains in use, number of lists |
| `get-health` | read only: host, route, smarthost, mail server, user domain, web answer, list and subscription counts, mail queue. No address, no list name |
| `get-mail-link` | read only: relay rule state and number of missing mail addresses. No address, no list name |
| `list-lists` | lists, list types, Sympa addresses and list suffixes |
| `create-list`, `destroy-list` | create a list from a template, purge a list |
| `clone-module`, `restore-module` | copy and restore |
| `destroy-module` | removes the relay rule, leaves the addresses |

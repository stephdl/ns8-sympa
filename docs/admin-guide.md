# Admin guide

**English** · [Français](fr/admin-guide.md) · [Español](es/admin-guide.md) · [Italiano](it/admin-guide.md) · [Deutsch](de/admin-guide.md)

This guide is for the NS8 administrator who runs the module. List owners and subscribers have
their own [user guide](user-guide.md). How the module works inside is in
[architecture](architecture.md).

The examples use the instance `sympa1`, the mail server `mail1` and the list domain
`example.org`.

## Requirements

- A Mail application instance in the cluster. It can run on another node.
- The cluster smarthost, set in Settings > Email notifications of the cluster. Without it, outgoing mail
  stays in the queue of the module.
- Optional: a user domain, OpenLDAP or Active Directory, for the web login.

## Install

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

The output of the command returns the instance name, for example `sympa1`. The `sympa-data`
volume can go on an additional disk at install. It holds the list configurations and the web
archives.

## Pages of the module

**Status** shows the health of Sympa, lists the failed or stopped services, and shows the
images and the volumes. The **Sympa health** section appears after the first configuration. It
shows a warning for each problem found, then three cards: **Mailing lists**, with the number of
lists and subscriptions, **Incoming mail**, which is ready or gives what is missing, and
**Outgoing mail**, which is ready, has no smarthost, or gives the number of messages waiting.

**Settings** has four sections: **Web access**, with the host name and Let's Encrypt, **List
mail**, with the mail server and the list domain, **Administrators and login**, with the
listmasters and the user domain, and **General**, with the language. Each warning shows next
to its field. One **Save settings** button saves the four sections. Under the form, the section
**Before removing the instance** removes the mail addresses.

**Lists** shows the lists, creates and destroys them, and manages their mail addresses.

## Settings

The Settings page has four sections and one **Save settings** button. Fill it in, or run
`configure-module`:

```sh
api-cli run module/sympa1/configure-module --data - <<EOF
{
  "host": "sympa.example.org",
  "lets_encrypt": false,
  "list_domain": "example.org",
  "listmasters": ["admin@example.org"],
  "mail_server": "<mail module UUID>",
  "user_domain": "example.org",
  "default_lang": "en-US"
}
EOF
```

Read the settings with `api-cli run module/sympa1/get-configuration`. Its `mail_servers` field
gives the UUID of each Mail application.

### Fields

`host`, `list_domain`, `listmasters` and `mail_server` are required.

- `host`: host name of the web interface, with at least one dot. Sympa answers on
  `https://<host>/sympa`. HTTP is always redirected to HTTPS.
- `lets_encrypt`: request a Let's Encrypt certificate for `host`. Left out, the current value
  stays.
- `list_domain`: mail domain of the lists, like `mylist@example.org`. It must be a domain of the
  Mail application. It can be a domain that already holds mailboxes. It cannot be the internal
  LDAP domain of the mail server or one of its subdomains. It cannot be used by another Sympa
  instance: Sympa runs one robot per domain. The Settings page marks the domains already used.
- `listmasters`: email addresses of the Sympa administrators, at least one.
- `mail_server`: UUID of the Mail application instance.
- `user_domain`: user domain for the web login. Empty disables LDAP login. Sympa accounts keep
  working.
- `default_lang`: default language of Sympa, like `en-US` or `fr`. Left out, the current value
  stays, `en-US` by default.

Saving the settings restarts the pod. For a few seconds, the Mail application keeps the list
mail in its queue and retries.

### Validation errors

| Error | Means |
| --- | --- |
| `host_format`, `host_pattern` | `host` is not a full host name, for example it has no dot |
| `domain_already_used_in_traefik` | another application uses `host` |
| `newcert_acme_error` | Let's Encrypt cannot give a certificate for `host` |
| `mail_server_not_found` | no Mail application with this UUID |
| `list_domain_not_in_mail_server` | the Mail application has no such domain |
| `list_domain_is_mail_internal_domain` | the domain is the internal LDAP domain of the mail server, or under it |
| `list_domain_used_by_another_instance` | another Sympa instance serves this domain |
| `list_domain_locked`, `mail_server_locked` | the instance has lists |
| `user_domain_not_found` | the user domain does not exist |

Once the instance has lists, the list domain and the mail server cannot change. Sympa stores the
lists and their subscribers under the list domain: with another domain they would disappear. To
serve another domain, install another instance.

## Mail addresses

```mermaid
flowchart LR
    A["mylist@example.org<br/>address in the Mail application"] -- "forwards to" --> B["mylist@sympa1.invalid"]
    B -- "relay rule sympa1.invalid" --> C["Postfix of sympa1"]
    C --> D["Sympa<br/>mylist@example.org"]
```

The Mail application rejects a message to an unknown address during the SMTP session. So each
Sympa address must exist in the Mail application. Each one is an address of the list domain with
an external destination: the same name at the inbound domain of the instance, for example
`mylist@sympa1.invalid`. The relay rule of the instance then carries the mail to the module.

An instance needs 6 addresses for Sympa itself, plus 5 per list. With 3 lists, that makes 21
addresses. The Sympa addresses start with the instance name, so they never collide with a user:

| Address | Purpose |
| --- | --- |
| `sympa1@example.org` | mail commands, like `subscribe` or `help` |
| `sympa1-request@example.org` | goes to the listmasters |
| `sympa1-owner@example.org` | goes to the listmasters |
| `sympa1-listmaster@example.org` | goes to the listmasters |
| `sympa1-bounce@example.org` | bounces, with VERP |
| `sympa1-abuse-feedback-report@example.org` | abuse reports, handled as bounces |

Each list, for example `mylist`, has 5 addresses:

| Address | Purpose |
| --- | --- |
| `mylist@example.org` | posts to the list |
| `mylist-request@example.org` | the list owners |
| `mylist-editor@example.org` | the list moderators |
| `mylist-unsubscribe@example.org` | unsubscribe by mail |
| `mylist-owner@example.org` | bounces of the list |

### The Lists page manages them

The module can read the addresses of the Mail application, but it cannot create or remove them:
its `mailadm` role does not allow it. The Lists page does it with the token of the logged-in administrator, who needs the right to
run `add-address` and `remove-address` on the mail server.

- When the Sympa addresses are missing, a banner shows them with a **Create Sympa addresses**
  button. Do this once, after the first save of Settings.
- Creating a list creates its 5 addresses first, or none if one is refused. The page checks that
  no user, group or other address has the same name. If Sympa then fails to create the list, the
  addresses are removed again.
- Destroying a list removes its addresses.
- When the addresses of a list are missing, the list shows a red **Missing** tag and a **Create
  addresses** button. Use it, for example, after someone removed them in the Mail application.
- Addresses that forward to the instance but match no list are shown with a **Remove unused
  addresses** button. This happens when a list is closed in the Sympa web interface.
- When the mail server or the list domain changes in Settings, the page moves the Sympa
  addresses after saving. This is possible only before the first list. If the move fails, the
  **List mail** section shows **Mail addresses not moved**. Create the missing addresses from
  the Lists page. The old addresses stay in the Mail application: remove them there. **Before
  removing the instance** also finds them, unless the mail server changed.

The page removes only the addresses that forward to this instance.

Nothing is automatic outside the Lists page. `create-list` and `destroy-list` called with
`api-cli` do not touch the addresses. A list created or closed in the Sympa web interface gets no
addresses, or keeps them: use the buttons of the Lists page.

## Lists

The Lists page shows the lists of the instance with their subject, status, number of subscribers
and the state of their mail addresses.

**Create list** asks for:

- the name: lowercase letters, digits, dot, dash and underscore, up to 50 characters. The names
  of the Sympa addresses and the names ending with a list suffix, like `-owner`, are refused.
- the subject.
- the type, a Sympa list template. See the [user guide](user-guide.md#list-types).
- the owners, at least one address.
- an optional description.

**Destroy list** purges the list, its subscribers and its archives. The page asks to type the
list name.

```sh
api-cli run module/sympa1/list-lists
api-cli run module/sympa1/create-list --data '{"name": "mylist", "subject": "My list", "type": "discussion_list", "owners": ["owner@example.org"]}'
api-cli run module/sympa1/destroy-list --data '{"name": "mylist"}'
```

Subscribers, moderation, archives and the other list settings are managed in the Sympa web
interface, by the owners or the listmasters.

## Web interface and login

With a user domain, users log in with their user name or their email address, and their domain
password. Sympa identifies them by the LDAP `mail` attribute: a user without `mail` cannot log
in. Hidden users of the user domain are left out. Other people, for example external
subscribers, use a Sympa account with a password.

### First login of a listmaster

A listmaster is an address of the `listmasters` setting. Sympa gives the admin rights to whoever
logs in with that address.

- With a user domain, the listmaster address must be the `mail` attribute of a domain user. Log
  in with that user name and password.
- Without a user domain, or for an address outside it, click **First login?** or **Lost
  password?** on the login page and enter the address. Sympa sends a link by mail to set the
  password, so the smarthost must work first.

When the user domain does not exist, the module starts with LDAP login turned off and logs a
warning. When the user domain or the smarthost cannot be read, for example at boot, the pod
starts with the previous settings.

## Backup, restore, clone and move

The backup holds a dump of the database, the database password, the Sympa cookie secret and the
`sympa-etc`, `sympa-data` and `sympa-spool` volumes.

**Restore.** The database comes back, then `configure-module` runs with the saved settings. The
inbound domain is kept, so the addresses in the Mail application stay valid. The relay rule is
updated in place with the new node address and port. Let's Encrypt is turned off: turn it on
again in Settings. A user domain missing from the cluster is dropped with a warning. If another
instance of the cluster already uses the inbound domain, the restored instance takes a new one
with a warning, and its addresses must be created again from the Lists page.

The restored instance starts without web route and without relay rule, with a warning, when:

- the host name is used by another application,
- the mail server of the backup does not exist on the cluster, or lacks the list domain,
- another Sympa instance already uses the list domain.

Complete the configuration in Settings.

**Clone.** The copy gets its own inbound domain and port, no web route and no relay rule. The
source keeps working.

**Move.** The new instance takes over the web route, the inbound domain and the relay rule of the
source. Let's Encrypt is turned off, because the new node may not answer on ports 80 and 443 yet.

A copy, made by a clone or by a restore next to the original instance, keeps the host name and
the list domain of the original. It works only once the original is gone:

1. In the original instance, open Settings. At the bottom of the page, after the Save bar,
   click **Remove all mail addresses**.
2. Remove the original instance.
3. In the copy, open Settings and save.
4. In the copy, open the Lists page and create the missing addresses.

## Uninstall

> **Warning**
> Removing the module does not remove its addresses from the Mail application. Remove them
> first, or you must remove them by hand.

1. Open Settings of the instance. At the bottom of the page, after the Save bar, find the
   section **Before removing the instance** and click **Remove all mail addresses**.
2. Remove the module:

```sh
remove-module --no-preserve sympa1
```

The relay rule is removed from the Mail application, if it still points to this instance.

If the module is already removed, open the Mail application, page Addresses, and delete each
address of the list domain whose destination ends with `@sympa1.invalid`: the 6 Sympa addresses
and the 5 addresses of each list.

## Troubleshooting

Start with the Status page. Its **Sympa health** section warns about these problems:

| Warning | What to do |
|---|---|
| The web interface is not published | The instance was cloned or restored next to the original one. Remove the original instance, then save Settings. |
| The web interface does not answer | Check the logs, then restart the application. |
| The mail server no longer exists | Restore the Mail application, or choose another mail server if the instance has no list. |
| Smarthost not configured | Configure the smarthost of the cluster. |
| List mail does not reach Sympa | The relay rule of the instance is missing, disabled or points elsewhere. Open Settings and save. |
| Mail addresses are missing | Open the Lists page and create the missing addresses. |
| The user domain no longer exists | Restore the user domain, or choose another one in Settings. |
| Outgoing mail is stuck | Read the reason in the warning, then check the smarthost settings of the cluster. |

**Incoming mail not checked** is only a notice: the Mail application did not give its addresses
or its relay rules. Check that it runs, then reload the page.

**Some values cannot be read** means that a service runs but does not give its data. If Sympa
has just started, reload the page. Otherwise, check the logs.

Then read the logs of the module:

```sh
journalctl _UID=$(id -u sympa1)
```

Inside the pod, each service writes to the journal with its name as identifier, for example
`postfix-app` or `sympa-app`.

A message sent to a list does not reach the subscribers. Check each step of the path, in this
order. The Status page checks the first two.

1. The addresses exist. The Lists page shows no red **Missing** tag and no **Sympa addresses are
   missing** banner. If the Mail application rejects the message, the sender gets a bounce for an
   unknown user.
2. The relay rule exists. The relay rules of the Mail application show a `recipient` rule for
   `sympa1.invalid`. Saving Settings again creates it.

   ```sh
   api-cli run module/mail1/list-relay-rules
   ```

3. The message reached the module:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=postfix-app
   ```

4. Outgoing mail is not stuck in the module queue. A full queue usually means the cluster
   smarthost is missing or refuses the login. The Status page gives the number of messages
   waiting, the stuck ones and the reason. For the detail of each message:

   ```sh
   runagent -m sympa1 podman exec postfix-app postqueue -p
   ```

5. Sympa processed the message:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=sympa-app
   ```

A message held for moderation, or refused because the sender is not a subscriber of a private
list, is normal Sympa behavior. Check the list settings in the Sympa web interface.

A bounce sent to `sympa1-request` or `sympa1-owner` is dropped, with a line
`sympa-deliver: bounce from <...> dropped` in the `postfix-app` log. A listmaster address that
bounces would otherwise loop forever. Check the listmaster addresses.

The module accepts messages up to 100 MB. The Mail application may have a lower limit.

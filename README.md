# ns8-sympa

**English** · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

[Sympa](https://www.sympa.community/) mailing list manager for
[NethServer 8](https://github.com/NethServer/ns8-core).
Create discussion lists, newsletters and working groups on a mail domain of the cluster. Members
subscribe by mail or on the web, owners manage their lists in the Sympa web interface, and users
of an NS8 user domain log in with their own account.

```mermaid
flowchart LR
    S[Sender] -- "mylist@example.org" --> M["NS8 Mail<br/>antispam, addresses"]
    M -- "relay rule<br/>mylist@sympa1.invalid" --> P
    subgraph Pod["sympa pod"]
        P["Postfix"] --> Y["Sympa<br/>lists, archives"]
        W["web interface<br/>/sympa"] --- Y
    end
    Y -- "copies to subscribers" --> P
    P -- "cluster smarthost" --> R[Subscribers]
    B[Browser] -- "https://host/sympa" --> W
```

The module runs Sympa from the EPEL package, with PostgreSQL. It does
not receive mail from the Internet by itself. The NS8 Mail application receives the list mail
and forwards it to the module. Sympa sends mail through the cluster smarthost.

One instance serves the lists of one mail domain, like `mylist@example.org`. For lists on another
domain, install another instance. Two instances cannot share a domain.

## Documentation

- [Admin guide](docs/admin-guide.md): for the NS8 administrator. Requirements, settings, mail
  addresses, lists, login, backup and restore, uninstall, troubleshooting.
- [User guide](docs/user-guide.md): for list owners and subscribers. Subscribe, post, moderate,
  manage a list on the web, mail commands.
- [Architecture](docs/architecture.md): mail flow, containers, data, events and actions.
- [Sympa manual](https://www.sympa.community/manual/): the manual of the Sympa project.

## Quick start

The cluster needs a Mail application and the cluster smarthost.

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

The output of the command returns the instance name, for example `sympa1`. Then fill in the
Settings page: host name, list domain, listmasters and mail server. Open the Lists page: create
the Sympa addresses with its banner, then create a list.

The web interface answers on `https://<host>/sympa`.

## Known limits

- One mail domain per instance. Once the first list exists, the list domain and the mail server
  cannot change.
- The mail addresses live in the Mail application. Only the Lists page of the module creates and
  removes them, with the token of the logged-in administrator.
- Removing the module does not remove its addresses. Remove them from Settings first.
- Without the cluster smarthost, outgoing mail stays in the queue.
- Saving the settings restarts the pod: mail waits in the Mail application queue for a moment.
- Let's Encrypt is turned off after a restore or a move. Turn it on again in Settings.

## Testing

The unit tests of the Python code and of the UI rules (Node test runner) run in containers, so
only podman is needed. They leave no file in the source tree. The CI runs the same script before it
builds the image.

```sh
tests/unit/run.sh
```

Pass a Python version, `3.11` or `3.13`, or `ui` for the Node test, to run one only.

The Robot Framework tests in [tests/](tests/) install an OpenLDAP user domain and a Mail
application, then configure Sympa, create a list and subscribe to it by mail. They check list
delivery to a mailbox, a bounce that must not loop, an undeclared address that is rejected, LDAP
login on the web interface, the `smarthost-changed` and `user-domain-changed` events,
reconfiguration and invalid input. The test changes the cluster smarthost and restores it at the
end.

In the `update` scenario, the suite installs the release of the stephdl forge,
`https://forge.de-labrusse.fr/ns8/updates/`, adds it to the cluster, and updates to the image
under test. The CI runs `install` and `update`.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/sympa:latest
```

`test-module.sh` passes no scenario: it runs `install`. To run `update`, or to reuse a Mail
application with `MAIL_MODULE`, add `-v SCENARIO:update` or `-v MAIL_MODULE:mail1` to the `robot`
command of the script.

## Translations

The UI is translated into English, French, Italian, German, Spanish, Portuguese, Brazilian
Portuguese and Basque, in `ui/public/i18n/<lang>/translation.json`. This README and the pages
of `docs/` are translated into French, Spanish, Italian and German, in `README.<lang>.md` and
`docs/<lang>/`.

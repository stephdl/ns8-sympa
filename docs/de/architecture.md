# Architektur

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · **Deutsch**

Wie ns8-sympa intern funktioniert. Die tägliche Nutzung des Moduls beschreibt das
[Administratorhandbuch](admin-guide.md).

## E-Mail-Fluss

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

Der Postfix des Moduls nimmt E-Mails nur für die Eingangsdomain an, er kann also nicht als
offenes Relay verwendet werden. Ohne Smarthost warten ausgehende E-Mails in seiner Warteschlange
mit `4.3.2 smarthost is not configured`. Er versendet E-Mails nie direkt.

Jede Instanz hat eine Eingangsdomain, `<module_id>.invalid`, gespeichert in `INBOUND_DOMAIN`. Die
Top-Level-Domain `.invalid` wird nie aufgelöst, diese E-Mails können den Cluster also nicht
versehentlich verlassen. Die Sympa-Adressen übernehmen ihr Präfix daraus, sie überstehen daher
eine Wiederherstellung und ein Verschieben.

### Relay-Regel

Bei jeder Konfiguration erstellt das Modul auf der gewählten Mail-Anwendung eine Relay-Regel vom
Typ `recipient`: `<INBOUND_DOMAIN>` geht an den Postfix des Moduls, veröffentlicht auf der
VPN-Adresse des Knotens und dem zweiten vom Core vergebenen TCP-Port. Existiert die Regel
bereits, zum Beispiel nach einer Wiederherstellung oder einem Verschieben, aktualisiert das Modul
sie mit `alter-relay-rule`. Wird der Mailserver geändert, wird die Regel vom bisherigen entfernt.
Wird die Instanz entfernt, wird die Regel nur entfernt, wenn sie noch auf diese Instanz zeigt. Die
Rolle `mailadm` ändert die Relay-Regeln und liest die Adressen, sie kann sie nicht erstellen oder
entfernen.

### Zustellung an Sympa

Postfix übergibt jede Nachricht an `sympa-deliver`, das `<local>@<INBOUND_DOMAIN>` auf die
Listendomain abbildet:

| Lokaler Teil | Geht an |
| --- | --- |
| `sympa1-bounce`, `sympa1-abuse-feedback-report` | Bounce-Warteschlange |
| `sympa1`, `sympa1-listmaster` | Sympa-Warteschlange |
| `sympa1-request`, `sympa1-owner` | Listmaster, Unzustellbarkeitsmeldungen verworfen |
| `<list>-owner` | Bounce-Warteschlange der Liste |
| alles andere | Sympa-Warteschlange |

Eine an `sympa1-request` oder `sympa1-owner` gesendete Unzustellbarkeitsmeldung wird verworfen:
Eine Listmaster-Adresse, die Nachrichten zurückweist, würde eine Endlosschleife erzeugen.
VERP-Bounce-Adressen wie `sympa1-bounce+...@example.org` funktionieren mit der einen
Bounce-Adresse: Die Mail-Anwendung behält beim Weiterleiten die Erweiterung `+` bei.

## Web

```mermaid
flowchart LR
    B[Browser] -- "https://host/sympa" --> T["Traefik :443"]
    T -- "127.0.0.1:TCP_PORT" --> N["wwsympa-app<br/>nginx :8080"]
    N -- "FastCGI 127.0.0.1:9000" --> W["wwsympa.fcgi<br/>3 workers"]
    W -- "accountprovider = 10.0.2.2" --> L["LDAP proxy of the node"]
```

Traefik leitet HTTP immer auf HTTPS um, da die Cookies von wwsympa nur über HTTPS sicher sind.
Die Anmeldung versucht zuerst LDAP, mit `uid` bei OpenLDAP oder `sAMAccountName` bei Active
Directory, oder dem Attribut `mail`, dann die Sympa-Konten.

## Container

Der rootless Pod `sympa` verwendet slirp4netns mit `allow_host_loopback`. Der Loopback des Knotens
ist im Pod `10.0.2.2`: Der Name `accountprovider` zeigt darauf, und ein Smarthost auf `127.0.0.1`
des Knotens wird ebenfalls dort erreicht.

| Dienst | Image | Rolle |
| --- | --- | --- |
| `postgresql-app.service` | `docker.io/postgres`, 18 | Datenbank `sympa` |
| `sympa-app.service` | `ghcr.io/stephdl/sympa-app` | `sympa_msg`, `bulk`, `bounced`, `archived`, `task_manager` |
| `postfix-app.service` | `ghcr.io/stephdl/sympa-app` | eingehendes SMTP von der Mail-Anwendung, Weiterleitung an den Smarthost |
| `wwsympa-app.service` | `ghcr.io/stephdl/sympa-app` | nginx und das FastCGI-Backend wwsympa |

`sympa-app` wird in diesem Repository aus Rocky Linux mit den EPEL-Paketen `sympa` und
`sympa-nginx` gebaut. Renovate folgt der EPEL-Version. Die drei Sympa-Container erzeugen bei jedem
Start ihre Konfiguration aus Umgebungsvariablen. Der Container `sympa-app` erstellt oder
aktualisiert beim Start das Datenbankschema. Beendet sich ein Sympa-Daemon, stoppt der Container,
und systemd startet ihn neu.

`sympa.service` erstellt den Pod und führt vorher `bin/sympa-config` aus. `sympa-config` schreibt:

- `state/sympa.env`: Domain, Listmaster, Web-URL, Eingangsdomain, Robot-Präfix, Sprache,
- `state/secrets/ldap.env`: Verbindung zur Benutzerdomain, Modus 0600,
- `state/secrets/smarthost.env`: Smarthost-Einstellungen, Modus 0600.

Kann die Benutzerdomain oder der Smarthost nicht gelesen werden, behält es die bisherige Datei,
der Pod startet also trotzdem. `create-module` erzeugt das Datenbankpasswort und das
Cookie-Secret von Sympa in `state/secrets/`. In der Modulumgebung wird kein Secret gespeichert.

Sympa läuft mit `dmarc_protection.mode dmarc_reject`, und Postfix akzeptiert Nachrichten bis
100 MB.

### Volumes

| Volume | Enthält | Backup |
| --- | --- | --- |
| `sympa-etc` | `/etc/sympa`, erzeugte Konfiguration und Listenvorlagen | ja |
| `sympa-data` | `/var/lib/sympa`, Listenkonfigurationen und Webarchive, kann auf einer zusätzlichen Festplatte liegen | ja |
| `sympa-spool` | `/var/spool/sympa` | ja |
| `postfix-queue` | die Postfix-Warteschlange des Moduls | nein |
| `postgres-data` | die Datenbank | über einen Dump |

## Backup und Wiederherstellung

```mermaid
flowchart LR
    DB[("postgres-data")] -- "module-dump-state<br/>pg_dump" --> F["state/sympa.pg_dump"]
    F --> R[("Restic backup")]
    V["sympa-etc, sympa-data,<br/>sympa-spool"] --> R
    S["secrets: postgres.env,<br/>sympa.env"] --> R
    R -- "restore-module" --> T["temporary PostgreSQL,<br/>no network, pg_restore"]
    T --> C["configure-module<br/>Let's Encrypt off"]
```

`restore-module` kopiert die Einstellungen zurück und behält die Eingangsdomain. Verwendet eine
andere Instanz sie, nimmt es `<module_id>.invalid` oder `<module_id>-<uuid>.invalid`. Es lädt den
Dump in einen temporären PostgreSQL-Container ohne Netzwerk. Dann führt es `configure-module` aus,
oder startet den Pod ohne Route und Relay-Regel, wenn die Konfiguration in diesem Cluster nicht
funktionieren kann.

`clone-module` ohne `replace` gibt der Kopie ihre eigene Eingangsdomain und startet sie neu, ohne
Route und Relay-Regel. Mit `replace`, also beim Verschieben, übernimmt es die Eingangsdomain der
Quelle und führt `configure-module` aus.

## Ereignisse und Aktualisierung

- `smarthost-changed`: startet den Pod neu, damit Postfix die neuen Einstellungen liest.
- `user-domain-changed`: startet den Pod neu, wenn sich die konfigurierte Benutzerdomain geändert
  hat.
- `update-module.d/20restart`: startet den Pod mit den neuen Images neu. Sympa aktualisiert sein
  Schema beim Start.

## Aktionen

| Aktion | Wirkung |
| --- | --- |
| `create-module` | Datenbankpasswort und Cookie-Secret |
| `configure-module` | prüft die Eingaben, setzt die Umgebung und die Route, startet den Pod neu, wartet auf die SMTP-Begrüßung, setzt die Relay-Regel |
| `get-configuration` | Einstellungen, Mailserver, Benutzerdomains, Smarthost-Zustand, verwendete Domains, Anzahl der Listen |
| `get-health` | nur lesend: Host, Route, Smarthost, Mailserver, Benutzerdomain, Antwort des Webs, Anzahl der Listen und Abonnements, E-Mail-Warteschlange. Keine Adresse, kein Listenname |
| `get-mail-link` | nur lesend: Zustand der Relay-Regel und Anzahl der fehlenden E-Mail-Adressen. Keine Adresse, kein Listenname |
| `list-lists` | Listen, Listentypen, Sympa-Adressen und Listensuffixe |
| `create-list`, `destroy-list` | eine Liste aus einer Vorlage erstellen, eine Liste endgültig löschen |
| `clone-module`, `restore-module` | kopieren und wiederherstellen |
| `destroy-module` | entfernt die Relay-Regel, lässt die Adressen bestehen |

# Administratorhandbuch

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · **Deutsch**

Dieses Handbuch ist für den NS8-Administrator, der das Modul betreibt. Listeneigentümer und
Abonnenten haben ihr eigenes [Benutzerhandbuch](user-guide.md). Wie das Modul intern
funktioniert, beschreibt die [Architektur](architecture.md).

Die Beispiele verwenden die Instanz `sympa1`, den Mailserver `mail1` und die Listendomain
`example.org`.

## Voraussetzungen

- Eine Instanz der Mail-Anwendung im Cluster. Sie kann auf einem anderen Knoten laufen.
- Der Smarthost des Clusters, festgelegt unter Einstellungen > E-Mail Benachrichtigungen des Clusters. Ohne ihn
  bleiben ausgehende E-Mails in der Warteschlange des Moduls.
- Optional: eine Benutzerdomain, OpenLDAP oder Active Directory, für die Web-Anmeldung.

## Installation

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `sympa1`. Das Volume
`sympa-data` kann bei der Installation auf eine zusätzliche Festplatte gelegt werden. Es enthält
die Listenkonfigurationen und die Webarchive.

## Seiten des Moduls

**Status** zeigt den Zustand von Sympa, führt die fehlgeschlagenen oder gestoppten Dienste auf
und zeigt die Images und die Volumes. Der Abschnitt **Zustand von Sympa** erscheint nach der
ersten Konfiguration. Er zeigt eine Warnung für jedes gefundene Problem und dann drei Karten:
**Mailinglisten**, mit der Anzahl der Listen und Abonnements, **Eingehende E-Mails**, das bereit
ist oder angibt, was fehlt, und **Ausgehende E-Mails**, das bereit ist, keinen Smarthost hat oder
die Anzahl der wartenden Nachrichten angibt.

**Einstellungen** hat vier Abschnitte: **Webzugriff**, mit dem Hostnamen und Let's Encrypt,
**Listen-E-Mail**, mit dem Mailserver und der Listendomain, **Administratoren und Anmeldung**,
mit den Listmastern und der Benutzerdomain, und **Allgemein**, mit der Sprache. Jede Warnung
erscheint neben ihrem Feld. Eine Schaltfläche **Einstellungen speichern** speichert die vier
Abschnitte. Unter dem Formular entfernt der Abschnitt **Vor dem Entfernen der Instanz** die
E-Mail-Adressen.

**Listen** zeigt die Listen, erstellt und löscht sie und verwaltet ihre E-Mail-Adressen.

## Einstellungen

Die Seite Einstellungen hat vier Abschnitte und eine Schaltfläche **Einstellungen speichern**.
Füllen Sie sie aus, oder führen Sie `configure-module` aus:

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

Lesen Sie die Einstellungen mit `api-cli run module/sympa1/get-configuration` aus. Das Feld
`mail_servers` liefert die UUID jeder Mail-Anwendung.

### Felder

`host`, `list_domain`, `listmasters` und `mail_server` sind erforderlich.

- `host`: Hostname der Weboberfläche, mit mindestens einem Punkt. Sympa antwortet unter
  `https://<host>/sympa`. HTTP wird immer auf HTTPS umgeleitet.
- `lets_encrypt`: ein Let's-Encrypt-Zertifikat für `host` anfordern. Wird der Wert weggelassen,
  bleibt der aktuelle erhalten.
- `list_domain`: Mail-Domain der Listen, etwa `mylist@example.org`. Sie muss eine Domain der
  Mail-Anwendung sein. Es kann eine Domain sein, die bereits Postfächer enthält. Sie darf nicht
  die interne LDAP-Domain des Mailservers oder eine ihrer Subdomains sein. Sie darf nicht von
  einer anderen Sympa-Instanz verwendet werden: Sympa betreibt einen Robot pro Domain. Die Seite
  Einstellungen markiert die bereits verwendeten Domains.
- `listmasters`: E-Mail-Adressen der Sympa-Administratoren, mindestens eine.
- `mail_server`: UUID der Instanz der Mail-Anwendung.
- `user_domain`: Benutzerdomain für die Web-Anmeldung. Leer deaktiviert die LDAP-Anmeldung.
  Sympa-Konten funktionieren weiterhin.
- `default_lang`: Standardsprache von Sympa, etwa `en-US` oder `fr`. Wird der Wert weggelassen,
  bleibt der aktuelle erhalten, standardmäßig `en-US`.

Das Speichern der Einstellungen startet den Pod neu. Für einige Sekunden behält die
Mail-Anwendung die Listen-E-Mails in ihrer Warteschlange und versucht es erneut.

### Validierungsfehler

| Fehler | Bedeutung |
| --- | --- |
| `host_format`, `host_pattern` | `host` ist kein vollständiger Hostname, er hat zum Beispiel keinen Punkt |
| `domain_already_used_in_traefik` | eine andere Anwendung verwendet `host` |
| `newcert_acme_error` | Let's Encrypt kann kein Zertifikat für `host` ausstellen |
| `mail_server_not_found` | keine Mail-Anwendung mit dieser UUID |
| `list_domain_not_in_mail_server` | die Mail-Anwendung hat keine solche Domain |
| `list_domain_is_mail_internal_domain` | die Domain ist die interne LDAP-Domain des Mailservers oder liegt darunter |
| `list_domain_used_by_another_instance` | eine andere Sympa-Instanz bedient diese Domain |
| `list_domain_locked`, `mail_server_locked` | die Instanz hat Listen |
| `user_domain_not_found` | die Benutzerdomain existiert nicht |

Sobald die Instanz Listen hat, können die Listendomain und der Mailserver nicht mehr geändert
werden. Sympa speichert die Listen und ihre Abonnenten unter der Listendomain: Mit einer anderen
Domain würden sie verschwinden. Um eine andere Domain zu bedienen, installieren Sie eine weitere
Instanz.

## E-Mail-Adressen

```mermaid
flowchart LR
    A["mylist@example.org<br/>address in the Mail application"] -- "forwards to" --> B["mylist@sympa1.invalid"]
    B -- "relay rule sympa1.invalid" --> C["Postfix of sympa1"]
    C --> D["Sympa<br/>mylist@example.org"]
```

Die Mail-Anwendung lehnt eine Nachricht an eine unbekannte Adresse während der SMTP-Sitzung ab.
Daher muss jede Sympa-Adresse in der Mail-Anwendung existieren. Jede ist eine Adresse der
Listendomain mit einem externen Ziel: derselbe Name in der Eingangsdomain der Instanz, zum
Beispiel `mylist@sympa1.invalid`. Die Relay-Regel der Instanz leitet die E-Mail dann an das Modul
weiter.

Eine Instanz benötigt 6 Adressen für Sympa selbst, plus 5 pro Liste. Bei 3 Listen sind das 21
Adressen. Die Sympa-Adressen beginnen mit dem Namen der Instanz, sie kollidieren also nie mit
einem Benutzer:

| Adresse | Zweck |
| --- | --- |
| `sympa1@example.org` | E-Mail-Befehle, etwa `subscribe` oder `help` |
| `sympa1-request@example.org` | geht an die Listmaster |
| `sympa1-owner@example.org` | geht an die Listmaster |
| `sympa1-listmaster@example.org` | geht an die Listmaster |
| `sympa1-bounce@example.org` | Unzustellbarkeitsmeldungen, mit VERP |
| `sympa1-abuse-feedback-report@example.org` | Missbrauchsmeldungen, wie Unzustellbarkeitsmeldungen behandelt |

Jede Liste, zum Beispiel `mylist`, hat 5 Adressen:

| Adresse | Zweck |
| --- | --- |
| `mylist@example.org` | Nachrichten an die Liste |
| `mylist-request@example.org` | die Listeneigentümer |
| `mylist-editor@example.org` | die Listenmoderatoren |
| `mylist-unsubscribe@example.org` | Abbestellen per E-Mail |
| `mylist-owner@example.org` | Unzustellbarkeitsmeldungen der Liste |

### Die Seite Listen verwaltet sie

Das Modul kann die Adressen der Mail-Anwendung lesen, aber nicht erstellen oder entfernen: Seine
Rolle `mailadm` erlaubt das nicht. Die Seite Listen tut es mit dem Token des angemeldeten
Administrators, der das Recht benötigt, `add-address` und `remove-address` auf dem Mailserver
auszuführen.

- Fehlen die Sympa-Adressen, zeigt sie ein Banner mit einer Schaltfläche
  **Sympa-Adressen erstellen** an. Tun Sie das einmal, nach dem ersten Speichern der
  Einstellungen.
- Beim Erstellen einer Liste werden zuerst ihre 5 Adressen erstellt, oder keine, wenn eine
  abgelehnt wird. Die Seite prüft, dass kein Benutzer, keine Gruppe und keine andere Adresse
  denselben Namen hat. Kann Sympa die Liste dann nicht erstellen, werden die Adressen wieder
  entfernt.
- Beim Löschen einer Liste werden ihre Adressen entfernt.
- Fehlen die Adressen einer Liste, zeigt die Liste ein rotes Etikett **Fehlen** und eine
  Schaltfläche **Adressen erstellen**. Verwenden Sie sie zum Beispiel, nachdem jemand sie in der
  Mail-Anwendung entfernt hat.
- Adressen, die an die Instanz weiterleiten, aber zu keiner Liste passen, werden mit einer
  Schaltfläche **Ungenutzte Adressen entfernen** angezeigt. Das geschieht, wenn eine Liste in der
  Sympa-Weboberfläche geschlossen wird.
- Werden der Mailserver oder die Listendomain in den Einstellungen geändert, verschiebt die Seite
  die Sympa-Adressen nach dem Speichern. Das ist nur vor der ersten Liste möglich. Schlägt das
  Verschieben fehl, zeigt der Abschnitt **Listen-E-Mail** die Meldung
  **E-Mail-Adressen nicht verschoben**. Erstellen Sie die fehlenden Adressen auf der Seite
  Listen. Die alten Adressen bleiben in der Mail-Anwendung: Entfernen Sie sie dort.
  **Vor dem Entfernen der Instanz** findet sie ebenfalls, sofern sich der Mailserver nicht
  geändert hat.

Die Seite entfernt nur die Adressen, die an diese Instanz weiterleiten.

Außerhalb der Seite Listen geschieht nichts automatisch. Mit `api-cli` aufgerufene `create-list`
und `destroy-list` fassen die Adressen nicht an. Eine in der Sympa-Weboberfläche erstellte oder
geschlossene Liste erhält keine Adressen oder behält sie: Verwenden Sie die Schaltflächen der
Seite Listen.

## Listen

Die Seite Listen zeigt die Listen der Instanz mit ihrem Betreff, ihrem Status, der Anzahl der
Abonnenten und dem Zustand ihrer E-Mail-Adressen.

**Liste erstellen** fragt nach:

- dem Namen: Kleinbuchstaben, Ziffern, Punkt, Bindestrich und Unterstrich, bis zu 50 Zeichen. Die
  Namen der Sympa-Adressen und Namen, die auf ein Listensuffix wie `-owner` enden, werden
  abgelehnt.
- dem Betreff.
- dem Typ, einer Sympa-Listenvorlage. Siehe [Benutzerhandbuch](user-guide.md#listentypen).
- den Eigentümern, mindestens eine Adresse.
- einer optionalen Beschreibung.

**Liste löschen** löscht die Liste, ihre Abonnenten und ihre Archive endgültig. Die Seite
verlangt die Eingabe des Listennamens.

```sh
api-cli run module/sympa1/list-lists
api-cli run module/sympa1/create-list --data '{"name": "mylist", "subject": "My list", "type": "discussion_list", "owners": ["owner@example.org"]}'
api-cli run module/sympa1/destroy-list --data '{"name": "mylist"}'
```

Abonnenten, Moderation, Archive und die anderen Listeneinstellungen werden in der
Sympa-Weboberfläche von den Eigentümern oder den Listmastern verwaltet.

## Weboberfläche und Anmeldung

Mit einer Benutzerdomain melden sich die Benutzer mit ihrem Benutzernamen oder ihrer
E-Mail-Adresse und ihrem Domain-Passwort an. Sympa identifiziert sie über das LDAP-Attribut
`mail`: Ein Benutzer ohne `mail` kann sich nicht anmelden. Ausgeblendete Benutzer der
Benutzerdomain werden ausgelassen. Andere Personen, zum Beispiel externe Abonnenten, verwenden
ein Sympa-Konto mit Passwort.

### Erste Anmeldung eines Listmasters

Ein Listmaster ist eine Adresse der Einstellung `listmasters`. Sympa gibt demjenigen die
Administratorrechte, der sich mit dieser Adresse anmeldet.

- Mit einer Benutzerdomain muss die Listmaster-Adresse das Attribut `mail` eines
  Domain-Benutzers sein. Melden Sie sich mit diesem Benutzernamen und Passwort an.
- Ohne Benutzerdomain, oder bei einer Adresse außerhalb davon, klicken Sie auf der Anmeldeseite
  auf **Erste Anmeldung?** oder **Passwort vergessen?** und geben Sie die Adresse ein. Sympa
  sendet per E-Mail einen Link zum Festlegen des Passworts, der Smarthost muss also zuerst
  funktionieren.

Existiert die Benutzerdomain nicht, startet das Modul mit ausgeschalteter LDAP-Anmeldung und
protokolliert eine Warnung. Kann die Benutzerdomain oder der Smarthost nicht gelesen werden, zum
Beispiel beim Booten, startet der Pod mit den bisherigen Einstellungen.

## Backup, Wiederherstellung, Klonen und Verschieben

Das Backup enthält einen Dump der Datenbank, das Datenbankpasswort, das Cookie-Secret von Sympa
und die Volumes `sympa-etc`, `sympa-data` und `sympa-spool`.

**Wiederherstellen.** Die Datenbank kommt zurück, dann wird `configure-module` mit den
gespeicherten Einstellungen ausgeführt. Die Eingangsdomain bleibt erhalten, die Adressen in der
Mail-Anwendung bleiben also gültig. Die Relay-Regel wird an Ort und Stelle mit der neuen Adresse
und dem neuen Port des Knotens aktualisiert. Let's Encrypt wird ausgeschaltet: Schalten Sie es in
den Einstellungen wieder ein. Eine im Cluster fehlende Benutzerdomain wird mit einer Warnung
verworfen. Verwendet bereits eine andere Instanz des Clusters die Eingangsdomain, erhält die
wiederhergestellte Instanz mit einer Warnung eine neue, und ihre Adressen müssen auf der Seite
Listen erneut erstellt werden.

Die wiederhergestellte Instanz startet mit einer Warnung ohne Web-Route und ohne Relay-Regel,
wenn:

- der Hostname von einer anderen Anwendung verwendet wird,
- der Mailserver des Backups im Cluster nicht existiert oder die Listendomain nicht hat,
- bereits eine andere Sympa-Instanz die Listendomain verwendet.

Vervollständigen Sie die Konfiguration in den Einstellungen.

**Klonen.** Die Kopie erhält ihre eigene Eingangsdomain und ihren eigenen Port, keine Web-Route
und keine Relay-Regel. Die Quelle funktioniert weiter.

**Verschieben.** Die neue Instanz übernimmt die Web-Route, die Eingangsdomain und die Relay-Regel
der Quelle. Let's Encrypt wird ausgeschaltet, weil der neue Knoten möglicherweise noch nicht auf
den Ports 80 und 443 antwortet.

Eine Kopie, die durch ein Klonen oder eine Wiederherstellung neben der ursprünglichen Instanz
entstanden ist, behält den Hostnamen und die Listendomain des Originals. Sie funktioniert erst,
wenn das Original weg ist:

1. Öffnen Sie in der ursprünglichen Instanz die Einstellungen. Klicken Sie unten auf der Seite,
   nach der Speichern-Leiste, auf **Alle E-Mail-Adressen entfernen**.
2. Entfernen Sie die ursprüngliche Instanz.
3. Öffnen Sie in der Kopie die Einstellungen und speichern Sie.
4. Öffnen Sie in der Kopie die Seite Listen und erstellen Sie die fehlenden Adressen.

## Deinstallation

> **Warnung**
> Das Entfernen des Moduls entfernt seine Adressen nicht aus der Mail-Anwendung. Entfernen Sie
> sie zuerst, sonst müssen Sie sie von Hand entfernen.

1. Öffnen Sie die Einstellungen der Instanz. Suchen Sie unten auf der Seite, nach der
   Speichern-Leiste, den Abschnitt **Vor dem Entfernen der Instanz** und klicken Sie auf
   **Alle E-Mail-Adressen entfernen**.
2. Entfernen Sie das Modul:

```sh
remove-module --no-preserve sympa1
```

Die Relay-Regel wird aus der Mail-Anwendung entfernt, sofern sie noch auf diese Instanz zeigt.

Ist das Modul bereits entfernt, öffnen Sie die Mail-Anwendung, Seite Adressen, und löschen Sie
jede Adresse der Listendomain, deren Ziel auf `@sympa1.invalid` endet: die 6 Sympa-Adressen und
die 5 Adressen jeder Liste.

## Fehlerbehebung

Beginnen Sie mit der Seite Status. Ihr Abschnitt **Zustand von Sympa** warnt vor diesen
Problemen:

| Warnung | Was zu tun ist |
|---|---|
| Die Weboberfläche ist nicht veröffentlicht | Die Instanz wurde neben der ursprünglichen geklont oder wiederhergestellt. Entfernen Sie die ursprüngliche Instanz und speichern Sie dann die Einstellungen. |
| Die Weboberfläche antwortet nicht | Prüfen Sie die Protokolle und starten Sie dann die Anwendung neu. |
| Der Mailserver existiert nicht mehr | Stellen Sie die Mail-Anwendung wieder her, oder wählen Sie einen anderen Mailserver, wenn die Instanz keine Liste hat. |
| Smarthost nicht konfiguriert | Konfigurieren Sie den Smarthost des Clusters. |
| Listen-E-Mails erreichen Sympa nicht | Die Relay-Regel der Instanz fehlt, ist deaktiviert oder zeigt woandershin. Öffnen Sie die Einstellungen und speichern Sie. |
| E-Mail-Adressen fehlen | Öffnen Sie die Seite Listen und erstellen Sie die fehlenden Adressen. |
| Die Benutzerdomain existiert nicht mehr | Stellen Sie die Benutzerdomain wieder her, oder wählen Sie in den Einstellungen eine andere. |
| Ausgehende E-Mails hängen fest | Lesen Sie den Grund in der Warnung und prüfen Sie dann die Smarthost-Einstellungen des Clusters. |

**Eingehende E-Mails nicht geprüft** ist nur ein Hinweis: Die Mail-Anwendung hat ihre Adressen oder
ihre Relay-Regeln nicht geliefert. Prüfen Sie, ob sie läuft, und laden Sie dann die Seite neu.

**Einige Werte können nicht gelesen werden** bedeutet, dass ein Dienst läuft, aber seine Daten
nicht liefert. Wurde Sympa gerade erst gestartet, laden Sie die Seite neu. Prüfen Sie
andernfalls die Protokolle.

Lesen Sie dann die Logs des Moduls:

```sh
journalctl _UID=$(id -u sympa1)
```

Im Pod schreibt jeder Dienst mit seinem Namen als Kennung in das Journal, zum Beispiel
`postfix-app` oder `sympa-app`.

Eine an eine Liste gesendete Nachricht erreicht die Abonnenten nicht. Prüfen Sie jeden Schritt
des Wegs in dieser Reihenfolge. Die Seite Status prüft die ersten beiden.

1. Die Adressen existieren. Die Seite Listen zeigt kein rotes Etikett **Fehlen** und kein Banner
   **Sympa-Adressen fehlen**. Lehnt die Mail-Anwendung die Nachricht ab, erhält der Absender eine
   Unzustellbarkeitsmeldung wegen eines unbekannten Benutzers.
2. Die Relay-Regel existiert. Die Relay-Regeln der Mail-Anwendung zeigen eine Regel `recipient`
   für `sympa1.invalid`. Ein erneutes Speichern der Einstellungen erstellt sie.

   ```sh
   api-cli run module/mail1/list-relay-rules
   ```

3. Die Nachricht hat das Modul erreicht:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=postfix-app
   ```

4. Ausgehende E-Mails hängen nicht in der Warteschlange des Moduls fest. Eine volle
   Warteschlange bedeutet meist, dass der Smarthost des Clusters fehlt oder die Anmeldung
   ablehnt. Die Seite Status gibt die Anzahl der wartenden Nachrichten, der festhängenden und den
   Grund an. Für die Details jeder Nachricht:

   ```sh
   runagent -m sympa1 podman exec postfix-app postqueue -p
   ```

5. Sympa hat die Nachricht verarbeitet:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=sympa-app
   ```

Eine zur Moderation zurückgehaltene Nachricht, oder eine abgelehnte, weil der Absender kein
Abonnent einer privaten Liste ist, ist normales Verhalten von Sympa. Prüfen Sie die
Listeneinstellungen in der Sympa-Weboberfläche.

Eine an `sympa1-request` oder `sympa1-owner` gesendete Unzustellbarkeitsmeldung wird verworfen,
mit einer Zeile `sympa-deliver: bounce from <...> dropped` im Log von `postfix-app`. Eine
Listmaster-Adresse, die Nachrichten zurückweist, würde sonst eine Endlosschleife erzeugen. Prüfen
Sie die Listmaster-Adressen.

Das Modul akzeptiert Nachrichten bis 100 MB. Die Mail-Anwendung hat möglicherweise eine
niedrigere Grenze.

# ns8-sympa

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · [Italiano](README.it.md) · **Deutsch**

Der Mailinglistenmanager [Sympa](https://www.sympa.community/) für
[NethServer 8](https://github.com/NethServer/ns8-core).
Erstellen Sie Diskussionslisten, Newsletter und Arbeitsgruppen auf einer Mail-Domain des
Clusters. Mitglieder abonnieren per E-Mail oder im Web, Eigentümer verwalten ihre Listen in der
Sympa-Weboberfläche, und Benutzer einer NS8-Benutzerdomain melden sich mit ihrem eigenen Konto
an.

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

Das Modul führt Sympa aus dem EPEL-Paket aus, mit PostgreSQL. Es empfängt selbst keine E-Mails
aus dem Internet. Die NS8-Mail-Anwendung empfängt die Listen-E-Mails und leitet sie an das Modul
weiter. Sympa versendet E-Mails über den Smarthost des Clusters.

Eine Instanz bedient die Listen einer Mail-Domain, etwa `mylist@example.org`. Für Listen auf
einer anderen Domain installieren Sie eine weitere Instanz. Zwei Instanzen können sich keine
Domain teilen.

## Dokumentation

- [Administratorhandbuch](docs/de/admin-guide.md): für den NS8-Administrator. Voraussetzungen,
  Einstellungen, E-Mail-Adressen, Listen, Anmeldung, Backup und Wiederherstellung,
  Deinstallation, Fehlerbehebung.
- [Benutzerhandbuch](docs/de/user-guide.md): für Listeneigentümer und Abonnenten. Abonnieren,
  senden, moderieren, eine Liste im Web verwalten, E-Mail-Befehle.
- [Architektur](docs/de/architecture.md): E-Mail-Fluss, Container, Daten, Ereignisse und Aktionen.
- [Sympa-Handbuch](https://www.sympa.community/manual/): das Handbuch des Sympa-Projekts.

## Schnellstart

Der Cluster benötigt eine Mail-Anwendung und den Smarthost des Clusters.

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

Die Ausgabe des Befehls liefert den Namen der Instanz, zum Beispiel `sympa1`. Füllen Sie dann
die Seite Einstellungen aus: Hostname, Listendomain, Listmaster und Mailserver. Öffnen Sie die
Seite Listen: Erstellen Sie über ihr Banner die Sympa-Adressen und dann eine Liste.

Die Weboberfläche ist unter `https://<host>/sympa` erreichbar.

## Bekannte Einschränkungen

- Eine Mail-Domain pro Instanz. Sobald die erste Liste existiert, können die Listendomain und
  der Mailserver nicht mehr geändert werden.
- Die E-Mail-Adressen liegen in der Mail-Anwendung. Nur die Seite Listen des Moduls erstellt und
  entfernt sie, mit dem Token des angemeldeten Administrators.
- Das Entfernen des Moduls entfernt seine Adressen nicht. Entfernen Sie sie zuerst in den
  Einstellungen.
- Ohne den Smarthost des Clusters bleiben ausgehende E-Mails in der Warteschlange.
- Das Speichern der Einstellungen startet den Pod neu: E-Mails warten kurz in der Warteschlange
  der Mail-Anwendung.
- Let's Encrypt wird nach einer Wiederherstellung oder einem Verschieben ausgeschaltet. Schalten
  Sie es in den Einstellungen wieder ein.

## Tests

Die Unit-Tests des Python-Codes und der UI-Regeln (Node-Test-Runner) laufen in Containern, daher
ist nur podman erforderlich. Sie hinterlassen keine Datei im Quellbaum. Die CI führt dasselbe
Skript aus, bevor sie das Image baut.

```sh
tests/unit/run.sh
```

Übergeben Sie eine Python-Version, `3.11` oder `3.13`, oder `ui` für den Node-Test, um nur einen
davon auszuführen.

Die Robot-Framework-Tests in [tests/](tests/) installieren eine OpenLDAP-Benutzerdomain und eine
Mail-Anwendung, konfigurieren dann Sympa, erstellen eine Liste und abonnieren sie per E-Mail.
Sie prüfen die Listenzustellung in ein Postfach, eine Unzustellbarkeitsmeldung, die keine
Schleife bilden darf, eine nicht angelegte Adresse, die abgelehnt wird, die LDAP-Anmeldung an
der Weboberfläche, die Ereignisse `smarthost-changed` und `user-domain-changed`, die
Neukonfiguration und ungültige Eingaben. Der Test ändert den Smarthost des Clusters und stellt
ihn am Ende wieder her.

Im Szenario `update` installiert die Suite das Release der stephdl-Forge,
`https://forge.de-labrusse.fr/ns8/updates/`, fügt sie dem Cluster hinzu und aktualisiert auf das
zu testende Image. Die CI führt `install` und `update` aus.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/sympa:latest
```

`test-module.sh` übergibt kein Szenario: Es führt `install` aus. Um `update` auszuführen oder
eine Mail-Anwendung mit `MAIL_MODULE` wiederzuverwenden, fügen Sie `-v SCENARIO:update` oder
`-v MAIL_MODULE:mail1` zum `robot`-Befehl des Skripts hinzu.

## Übersetzungen

Die Benutzeroberfläche ist ins Englische, Französische, Italienische, Deutsche, Spanische,
Portugiesische, brasilianische Portugiesisch und Baskische übersetzt, in
`ui/public/i18n/<lang>/translation.json`. Diese README und die Seiten in `docs/` sind ins
Französische, Spanische, Italienische und Deutsche übersetzt, in `README.<lang>.md` und
`docs/<lang>/`.

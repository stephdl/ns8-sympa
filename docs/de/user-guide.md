# Benutzerhandbuch

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · **Deutsch**

Dieses Handbuch ist für die Personen, die die Mailinglisten nutzen: die Abonnenten sowie die
Eigentümer und Moderatoren, die eine Liste betreiben. Ihr Administrator gibt Ihnen die Adresse
der Weboberfläche, etwa `https://sympa.example.org/sympa`, und die Adresse für E-Mail-Befehle,
etwa `sympa1@example.org`.

Die Beispiele verwenden die Liste `mylist@example.org`.

## Rollen

```mermaid
flowchart LR
    SUB["Subscriber<br/>receives and posts"]
    MOD["Moderator<br/>accepts or rejects posts"]
    OWN["Owner<br/>manages members and settings"]
    LM["Listmaster<br/>creates lists, all rights"]
    SUB --- MOD --- OWN --- LM
```

Ein **Abonnent** erhält die Nachrichten der Liste und kann je nach Liste auch senden. Ein
**Moderator** akzeptiert oder verwirft die Nachrichten, die zur Moderation zurückgehalten
werden. Ein **Eigentümer** verwaltet die Mitglieder und die Einstellungen der Liste. Ein
**Listmaster** betreibt den gesamten Sympa-Server.

## An der Weboberfläche anmelden

Öffnen Sie die Adresse, die Ihnen Ihr Administrator genannt hat, und dann **Anmelden**.

Wenn Sie ein Konto in der Unternehmensdomain haben, melden Sie sich mit Ihrem Benutzernamen oder
Ihrer E-Mail-Adresse und Ihrem gewohnten Passwort an. Sympa erkennt Sie an der E-Mail-Adresse
Ihres Kontos.

Wenn Sie kein Firmenkonto haben, klicken Sie auf **Erste Anmeldung?** und geben Sie Ihre
E-Mail-Adresse ein. Sympa sendet Ihnen einen Link, um ein Passwort zu wählen. Verwenden Sie
später auf dieselbe Weise **Passwort vergessen?**.

## Abonnieren und abbestellen

Öffnen Sie im Web die Liste und dann **Abonnieren** oder **Abbestellen**. **Meine Listen** zeigt
die Listen, die Sie abonniert haben.

Per E-Mail senden Sie eine Nachricht an `sympa1@example.org`. Der Betreff kann leer sein.
Schreiben Sie den Befehl in den Nachrichtentext:

```text
SUBSCRIBE mylist John Smith
```

```text
UNSUBSCRIBE mylist
```

Sie können auch eine beliebige Nachricht an `mylist-unsubscribe@example.org` senden, um die
Liste zu verlassen.

Sympa antwortet möglicherweise mit einer Bitte um Bestätigung. Antworten Sie darauf oder folgen
Sie dem Link darin, um abzuschließen. Bei manchen Listen muss der Eigentümer Ihre Anfrage erst
genehmigen.

## An eine Liste senden

Senden Sie Ihre Nachricht an `mylist@example.org`. Je nach Liste:

- geht sie sofort an alle Abonnenten,
- wartet sie auf einen Moderator, und Sympa teilt Ihnen das mit,
- wird sie abgelehnt, zum Beispiel wenn nur Abonnenten senden dürfen und Sie keiner sind, oder
  wenn Sie von einer anderen Adresse schreiben als der, mit der Sie abonniert haben.

Wenn Ihre Mail-Domain die Empfänger auffordert, Nachrichten abzulehnen, die sie nicht selbst
versendet hat, also bei einer DMARC-Richtlinie `p=reject`, versendet Sympa Ihre Nachricht mit
der Liste als Absender und Ihrem Namen darin. Das ist normal: Andernfalls würden die Empfänger
sie ablehnen.

## E-Mail-Befehle

Senden Sie sie an `sympa1@example.org`, einen pro Zeile im Nachrichtentext. Dies sind die
Sympa-Befehle:

| Befehl | Wirkung |
| --- | --- |
| `HELP` | sendet die Liste der Befehle |
| `LISTS` | listet die Mailinglisten des Servers auf |
| `INFO mylist` | beschreibt eine Liste |
| `WHICH` | listet Ihre Abonnements auf |
| `SUBSCRIBE mylist First Last` | abonniert die Liste für Sie |
| `UNSUBSCRIBE mylist` | bestellt die Liste für Sie ab |
| `UNSUBSCRIBE * your@address` | bestellt alle Listen für Sie ab |
| `SET mylist DIGEST` | eine Sammelnachricht statt jeder Nachricht |
| `SET mylist NOMAIL` | stoppt die Nachrichten, Sie bleiben Abonnent |
| `SET mylist MAIL` | wieder jede Nachricht |
| `REVIEW mylist` | listet die Abonnenten auf, wenn die Liste es erlaubt |
| `LAST mylist` | sendet die letzte Nachricht der Liste |
| `INDEX mylist` | listet die Archivdateien auf |
| `GET mylist <file>` | sendet eine Archivdatei |

Eigentümer und Moderatoren haben außerdem:

| Befehl | Wirkung |
| --- | --- |
| `ADD mylist user@example.com First Last` | fügt einen Abonnenten hinzu |
| `DEL mylist user@example.com` | entfernt einen Abonnenten |
| `MODINDEX mylist` | listet die Nachrichten auf, die auf Moderation warten |
| `DISTRIBUTE mylist <key>` | akzeptiert eine zurückgehaltene Nachricht |
| `REJECT mylist <key>` | verwirft eine zurückgehaltene Nachricht |

## Eine Liste moderieren

```mermaid
sequenceDiagram
    participant S as Sender
    participant Y as Sympa
    participant M as Moderator
    participant L as Subscribers
    S->>Y: message to mylist@
    Y->>M: message held, with its key
    alt accepted
        M->>Y: DISTRIBUTE, or Distribute on the web
        Y->>L: message
    else rejected
        M->>Y: REJECT, or Reject on the web
        Y->>S: rejection notice
    end
```

Wenn eine Nachricht moderiert werden muss, sendet Sympa sie an die Moderatoren. Akzeptieren oder
verwerfen Sie sie über die Links dieser E-Mail, indem Sie mit dem darin genannten Befehl
`DISTRIBUTE` oder `REJECT` antworten, oder im Web im Menü **Moderieren** der Liste.

## Eine Liste im Web verwalten

Eigentümer öffnen die Liste und dann **Administration**. Von dort verwalten sie die
Abonnenten, fügen sie einzeln oder gesammelt hinzu oder entfernen sie, bearbeiten die
Listeneinstellungen, die Nachrichtenvorlagen und die Archive.

Die Listmaster erstellen die Listen auf der Seite Listen des NS8-Moduls. Eine nur in der
Sympa-Weboberfläche erstellte Liste hat keine E-Mail-Adresse und empfängt keine E-Mails: Fragen
Sie Ihren NS8-Administrator.

## Listentypen

Eine Liste beginnt mit einem Typ, der bei der Erstellung gewählt wird. Der Eigentümer kann jede
Einstellung später ändern. Dies sind die Sympa-Typen:

| Typ | Kurz gesagt |
| --- | --- |
| Diskussionsliste | öffentliche Archive, nur Abonnenten senden |
| Newsletter | öffentlich und moderiert, Adressen der Abonnenten verborgen |
| HTML-Newsletter | wie Newsletter, als HTML versendet |
| Hotline | jeder darf senden, private Archive, kontrolliertes Abonnement |
| Private Arbeitsgruppe | nur Abonnenten senden, private Archive, kontrolliertes Abonnement |
| Vertraulich | nur der Eigentümer fügt Mitglieder hinzu, private Archive, Liste nur für Mitglieder sichtbar |
| Öffentliches Webforum | Lesen per E-Mail oder in den Webarchiven |

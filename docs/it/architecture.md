# Architettura

[English](../architecture.md) · [Français](../fr/architecture.md) · [Español](../es/architecture.md) · **Italiano** · [Deutsch](../de/architecture.md)

Come funziona internamente ns8-sympa. Per l'uso quotidiano del modulo, vedere la
[guida per l'amministratore](admin-guide.md).

## Flusso della posta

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

Il Postfix del modulo accetta posta solo per il dominio in entrata, quindi non può essere usato
come open relay. Senza uno smarthost, la posta in uscita attende nella sua coda con
`4.3.2 smarthost is not configured`. Non invia mai posta direttamente.

Ogni istanza ha un dominio in entrata, `<module_id>.invalid`, salvato in `INBOUND_DOMAIN`. Il
dominio di primo livello `.invalid` non si risolve mai, quindi questa posta non può uscire dal
cluster per errore. Gli indirizzi di Sympa prendono il prefisso da esso, quindi sopravvivono a
un ripristino e a uno spostamento.

### Regola di inoltro

A ogni configurazione, il modulo crea una regola di inoltro `recipient` sull'applicazione Mail
selezionata: `<INBOUND_DOMAIN>` va al Postfix del modulo, pubblicato sull'indirizzo VPN del nodo
e sulla seconda porta TCP assegnata dal core. Quando la regola esiste già, per esempio dopo un
ripristino o uno spostamento, il modulo la aggiorna con `alter-relay-rule`. Quando il server di
posta cambia, la regola viene rimossa da quello precedente. Quando l'istanza viene rimossa, la
regola viene rimossa solo se punta ancora a questa istanza. Il ruolo `mailadm` modifica le
regole di inoltro e legge gli indirizzi, ma non può crearli né rimuoverli.

### Consegna a Sympa

Postfix passa ogni messaggio a `sympa-deliver`, che associa `<local>@<INBOUND_DOMAIN>` al
dominio delle liste:

| Parte locale | Va a |
| --- | --- |
| `sympa1-bounce`, `sympa1-abuse-feedback-report` | coda dei rimbalzi |
| `sympa1`, `sympa1-listmaster` | coda di Sympa |
| `sympa1-request`, `sympa1-owner` | listmaster, rimbalzi scartati |
| `<list>-owner` | coda dei rimbalzi della lista |
| tutto il resto | coda di Sympa |

Un rimbalzo inviato a `sympa1-request` o `sympa1-owner` viene scartato: un indirizzo di
listmaster che genera rimbalzi andrebbe in ciclo all'infinito. Gli indirizzi di rimbalzo VERP
come `sympa1-bounce+...@example.org` funzionano con il singolo indirizzo di rimbalzo:
l'applicazione Mail mantiene l'estensione `+` quando inoltra.

## Web

```mermaid
flowchart LR
    B[Browser] -- "https://host/sympa" --> T["Traefik :443"]
    T -- "127.0.0.1:TCP_PORT" --> N["wwsympa-app<br/>nginx :8080"]
    N -- "FastCGI 127.0.0.1:9000" --> W["wwsympa.fcgi<br/>3 workers"]
    W -- "accountprovider = 10.0.2.2" --> L["LDAP proxy of the node"]
```

Traefik reindirizza sempre HTTP verso HTTPS, perché i cookie di wwsympa sono sicuri solo su
HTTPS. L'accesso prova prima LDAP, con `uid` in OpenLDAP o `sAMAccountName` in Active
Directory, oppure con l'attributo `mail`, poi gli account Sympa.

## Container

Il pod rootless `sympa` usa slirp4netns con `allow_host_loopback`. Il loopback del nodo è
`10.0.2.2` dentro il pod: il nome `accountprovider` punta ad esso, e anche uno smarthost su
`127.0.0.1` del nodo viene raggiunto lì.

| Servizio | Immagine | Ruolo |
| --- | --- | --- |
| `postgresql-app.service` | `docker.io/postgres`, 18 | database `sympa` |
| `sympa-app.service` | `ghcr.io/stephdl/sympa-app` | `sympa_msg`, `bulk`, `bounced`, `archived`, `task_manager` |
| `postfix-app.service` | `ghcr.io/stephdl/sympa-app` | SMTP in entrata dall'applicazione Mail, inoltro allo smarthost |
| `wwsympa-app.service` | `ghcr.io/stephdl/sympa-app` | nginx e il backend FastCGI wwsympa |

`sympa-app` è costruita in questo repository a partire da Rocky Linux con i pacchetti EPEL
`sympa` e `sympa-nginx`. Renovate segue la versione EPEL. I tre container Sympa generano la
propria configurazione dalle variabili d'ambiente a ogni avvio. Il container `sympa-app` crea o
aggiorna lo schema del database quando si avvia. Se un demone di Sympa termina, il container si
ferma e systemd lo riavvia.

`sympa.service` crea il pod ed esegue prima `bin/sympa-config`. `sympa-config` scrive:

- `state/sympa.env`: dominio, listmaster, URL web, dominio in entrata, prefisso del robot,
  lingua,
- `state/secrets/ldap.env`: connessione al dominio utente, permessi 0600,
- `state/secrets/smarthost.env`: impostazioni dello smarthost, permessi 0600.

Quando il dominio utente o lo smarthost non possono essere letti, mantiene il file precedente,
così il pod si avvia comunque. `create-module` genera la password del database e il segreto dei
cookie di Sympa in `state/secrets/`. Nessun segreto è memorizzato nell'ambiente del modulo.

Sympa viene eseguito con `dmarc_protection.mode dmarc_reject` e Postfix accetta messaggi fino a
100 MB.

### Volumi

| Volume | Contiene | Backup |
| --- | --- | --- |
| `sympa-etc` | `/etc/sympa`, configurazione generata e modelli di lista | sì |
| `sympa-data` | `/var/lib/sympa`, configurazioni delle liste e archivi web, può stare su un disco aggiuntivo | sì |
| `sympa-spool` | `/var/spool/sympa` | sì |
| `postfix-queue` | la coda Postfix del modulo | no |
| `postgres-data` | il database | tramite un dump |

## Backup e ripristino

```mermaid
flowchart LR
    DB[("postgres-data")] -- "module-dump-state<br/>pg_dump" --> F["state/sympa.pg_dump"]
    F --> R[("Restic backup")]
    V["sympa-etc, sympa-data,<br/>sympa-spool"] --> R
    S["secrets: postgres.env,<br/>sympa.env"] --> R
    R -- "restore-module" --> T["temporary PostgreSQL,<br/>no network, pg_restore"]
    T --> C["configure-module<br/>Let's Encrypt off"]
```

`restore-module` ricopia le impostazioni e mantiene il dominio in entrata. Se un'altra istanza
lo usa, prende `<module_id>.invalid`, oppure `<module_id>-<uuid>.invalid`. Carica il dump in un
container PostgreSQL temporaneo senza rete. Poi esegue `configure-module`, oppure avvia il pod
senza rotta e regola di inoltro quando la configurazione non può funzionare su questo cluster.

`clone-module` senza `replace` assegna alla copia un proprio dominio in entrata e la riavvia,
senza rotta e regola di inoltro. Con `replace`, uno spostamento, riprende il dominio in entrata
dell'origine ed esegue `configure-module`.

## Eventi e aggiornamento

- `smarthost-changed`: riavvia il pod, così Postfix legge le nuove impostazioni.
- `user-domain-changed`: riavvia il pod quando il dominio utente configurato è cambiato.
- `update-module.d/20restart`: riavvia il pod sulle nuove immagini. Sympa aggiorna il proprio
  schema all'avvio.

## Azioni

| Azione | Effetto |
| --- | --- |
| `create-module` | password del database e segreto dei cookie |
| `configure-module` | valida, imposta l'ambiente e la rotta, riavvia il pod, attende il saluto SMTP, imposta la regola di inoltro |
| `get-configuration` | impostazioni, server di posta, domini utente, stato dello smarthost, domini in uso, numero di liste |
| `get-health` | sola lettura: host, rotta, smarthost, server di posta, dominio utente, risposta web, conteggi di liste e iscrizioni, coda della posta. Nessun indirizzo, nessun nome di lista |
| `get-mail-link` | sola lettura: stato della regola di inoltro e numero di indirizzi di posta mancanti. Nessun indirizzo, nessun nome di lista |
| `list-lists` | liste, tipi di lista, indirizzi di Sympa e suffissi di lista |
| `create-list`, `destroy-list` | crea una lista da un modello, elimina definitivamente una lista |
| `clone-module`, `restore-module` | copia e ripristino |
| `destroy-module` | rimuove la regola di inoltro, lascia gli indirizzi |

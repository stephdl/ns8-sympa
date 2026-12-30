# ns8-sympa

[English](README.md) · [Français](README.fr.md) · [Español](README.es.md) · **Italiano** · [Deutsch](README.de.md)

[Sympa](https://www.sympa.community/), gestore di mailing list per
[NethServer 8](https://github.com/NethServer/ns8-core).
Permette di creare liste di discussione, newsletter e gruppi di lavoro su un dominio di posta
del cluster. I membri si iscrivono via email o dal web, i proprietari gestiscono le loro liste
nell'interfaccia web di Sympa, e gli utenti di un dominio utente NS8 accedono con il proprio
account.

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

Il modulo esegue Sympa dal pacchetto EPEL, con PostgreSQL. Non riceve da solo la posta da
Internet. L'applicazione NS8 Mail riceve la posta delle liste e la inoltra al modulo. Sympa
invia la posta tramite lo smarthost del cluster.

Un'istanza serve le liste di un solo dominio di posta, come `mylist@example.org`. Per liste su
un altro dominio, installare un'altra istanza. Due istanze non possono condividere un dominio.

## Documentazione

- [Guida per l'amministratore](docs/it/admin-guide.md): per l'amministratore NS8. Requisiti,
  impostazioni, indirizzi di posta, liste, accesso, backup e ripristino, disinstallazione,
  risoluzione dei problemi.
- [Guida utente](docs/it/user-guide.md): per proprietari e iscritti delle liste. Iscriversi,
  inviare messaggi, moderare, gestire una lista dal web, comandi via email.
- [Architettura](docs/it/architecture.md): flusso della posta, container, dati, eventi e azioni.
- [Manuale di Sympa](https://www.sympa.community/manual/): il manuale del progetto Sympa.

## Avvio rapido

Il cluster deve avere un'applicazione Mail e lo smarthost del cluster.

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `sympa1`. Compilare poi la
pagina Impostazioni: nome host, dominio delle liste, listmaster e server di posta. Aprire la
pagina Liste: creare gli indirizzi di Sympa con il relativo banner, poi creare una lista.

L'interfaccia web risponde su `https://<host>/sympa`.

## Limiti noti

- Un dominio di posta per istanza. Una volta che esiste la prima lista, il dominio delle liste
  e il server di posta non possono cambiare.
- Gli indirizzi di posta risiedono nell'applicazione Mail. Solo la pagina Liste del modulo li
  crea e li rimuove, con il token dell'amministratore che ha effettuato l'accesso.
- La rimozione del modulo non rimuove i suoi indirizzi. Rimuoverli prima dalle Impostazioni.
- Senza lo smarthost del cluster, la posta in uscita resta in coda.
- Il salvataggio delle impostazioni riavvia il pod: la posta attende per un momento nella coda
  dell'applicazione Mail.
- Let's Encrypt viene disattivato dopo un ripristino o uno spostamento. Riattivarlo nelle
  Impostazioni.

## Test

I test unitari del codice Python e delle regole dell'interfaccia (Node test runner) vengono
eseguiti in container, quindi serve solo podman. Non lasciano file nell'albero dei sorgenti. La
CI esegue lo stesso script prima di costruire l'immagine.

```sh
tests/unit/run.sh
```

Passare una versione di Python, `3.11` o `3.13`, oppure `ui` per il test con Node, per
eseguirne uno solo.

I test Robot Framework in [tests/](tests/) installano un dominio utente OpenLDAP e
un'applicazione Mail, poi configurano Sympa, creano una lista e vi si iscrivono via email.
Verificano la consegna della lista a una casella, un rimbalzo che non deve entrare in ciclo, un
indirizzo non dichiarato che viene rifiutato, l'accesso LDAP sull'interfaccia web, gli eventi
`smarthost-changed` e `user-domain-changed`, la riconfigurazione e gli input non validi. Il
test modifica lo smarthost del cluster e lo ripristina alla fine.

Nello scenario `update`, la suite installa la release del forge stephdl,
`https://forge.de-labrusse.fr/ns8/updates/`, lo aggiunge al cluster e aggiorna all'immagine
sotto test. La CI esegue `install` e `update`.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/sympa:latest
```

`test-module.sh` non passa alcuno scenario: esegue `install`. Per eseguire `update`, o per
riutilizzare un'applicazione Mail con `MAIL_MODULE`, aggiungere `-v SCENARIO:update` o
`-v MAIL_MODULE:mail1` al comando `robot` dello script.

## Traduzioni

L'interfaccia è tradotta in inglese, francese, italiano, tedesco, spagnolo, portoghese,
portoghese brasiliano e basco, in `ui/public/i18n/<lang>/translation.json`. Questo README e le
pagine di `docs/` sono tradotti in francese, spagnolo, italiano e tedesco, in
`README.<lang>.md` e `docs/<lang>/`.

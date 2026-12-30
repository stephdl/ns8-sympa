# Guida per l'amministratore

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · [Español](../es/admin-guide.md) · **Italiano** · [Deutsch](../de/admin-guide.md)

Questa guida è per l'amministratore NS8 che gestisce il modulo. I proprietari delle liste e gli
iscritti hanno la propria [guida utente](user-guide.md). Il funzionamento interno del modulo è
descritto nell'[architettura](architecture.md).

Gli esempi usano l'istanza `sympa1`, il server di posta `mail1` e il dominio delle liste
`example.org`.

## Requisiti

- Un'istanza dell'applicazione Mail nel cluster. Può trovarsi su un altro nodo.
- Lo smarthost del cluster, impostato in Impostazioni > Notifiche email del cluster. Senza, la
  posta in uscita resta nella coda del modulo.
- Facoltativo: un dominio utente, OpenLDAP o Active Directory, per l'accesso web.

## Installazione

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

L'output del comando restituisce il nome dell'istanza, per esempio `sympa1`. Il volume
`sympa-data` può essere collocato su un disco aggiuntivo al momento dell'installazione.
Contiene le configurazioni delle liste e gli archivi web.

## Pagine del modulo

**Stato** mostra lo stato di salute di Sympa, elenca i servizi in errore o fermi e mostra le
immagini e i volumi. La sezione **Stato di salute di Sympa** compare dopo la prima
configurazione. Mostra un avviso per ogni problema trovato, poi tre riquadri: **Liste di
distribuzione**, con il numero di liste e di iscrizioni, **Posta in arrivo**, che è pronta o
indica cosa manca, e **Posta in uscita**, che è pronta, non ha smarthost, oppure indica il
numero di messaggi in attesa.

**Impostazioni** ha quattro sezioni: **Accesso web**, con il nome host e Let's Encrypt, **Posta
delle liste**, con il server di posta e il dominio delle liste, **Amministratori e accesso**,
con i listmaster e il dominio utente, e **Generale**, con la lingua. Ogni avviso compare accanto
al proprio campo. Un solo pulsante **Salva impostazioni** salva le quattro sezioni. Sotto il
modulo, la sezione **Prima di rimuovere l'istanza** rimuove gli indirizzi di posta.

**Liste** mostra le liste, le crea e le distrugge, e gestisce i loro indirizzi di posta.

## Impostazioni

La pagina Impostazioni ha quattro sezioni e un solo pulsante **Salva impostazioni**.
Compilarla, oppure eseguire `configure-module`:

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

Leggere le impostazioni con `api-cli run module/sympa1/get-configuration`. Il suo campo
`mail_servers` fornisce lo UUID di ogni applicazione Mail.

### Campi

`host`, `list_domain`, `listmasters` e `mail_server` sono obbligatori.

- `host`: nome host dell'interfaccia web, con almeno un punto. Sympa risponde su
  `https://<host>/sympa`. HTTP viene sempre reindirizzato a HTTPS.
- `lets_encrypt`: richiede un certificato Let's Encrypt per `host`. Se omesso, resta il valore
  attuale.
- `list_domain`: dominio di posta delle liste, come `mylist@example.org`. Deve essere un dominio
  dell'applicazione Mail. Può essere un dominio che contiene già caselle di posta. Non può
  essere il dominio LDAP interno del server di posta né un suo sottodominio. Non può essere
  usato da un'altra istanza Sympa: Sympa esegue un robot per dominio. La pagina Impostazioni
  segnala i domini già in uso.
- `listmasters`: indirizzi email degli amministratori di Sympa, almeno uno.
- `mail_server`: UUID dell'istanza dell'applicazione Mail.
- `user_domain`: dominio utente per l'accesso web. Vuoto disattiva l'accesso LDAP. Gli account
  Sympa continuano a funzionare.
- `default_lang`: lingua predefinita di Sympa, come `en-US` o `fr`. Se omesso, resta il valore
  attuale, `en-US` per impostazione predefinita.

Il salvataggio delle impostazioni riavvia il pod. Per qualche secondo, l'applicazione Mail
tiene la posta delle liste nella propria coda e riprova.

### Errori di validazione

| Errore | Significato |
| --- | --- |
| `host_format`, `host_pattern` | `host` non è un nome host completo, per esempio non ha un punto |
| `domain_already_used_in_traefik` | un'altra applicazione usa `host` |
| `newcert_acme_error` | Let's Encrypt non può fornire un certificato per `host` |
| `mail_server_not_found` | nessuna applicazione Mail con questo UUID |
| `list_domain_not_in_mail_server` | l'applicazione Mail non ha tale dominio |
| `list_domain_is_mail_internal_domain` | il dominio è il dominio LDAP interno del server di posta, o ne è un sottodominio |
| `list_domain_used_by_another_instance` | un'altra istanza Sympa serve questo dominio |
| `list_domain_locked`, `mail_server_locked` | l'istanza ha delle liste |
| `user_domain_not_found` | il dominio utente non esiste |

Una volta che l'istanza ha delle liste, il dominio delle liste e il server di posta non possono
cambiare. Sympa memorizza le liste e i loro iscritti sotto il dominio delle liste: con un altro
dominio scomparirebbero. Per servire un altro dominio, installare un'altra istanza.

## Indirizzi di posta

```mermaid
flowchart LR
    A["mylist@example.org<br/>address in the Mail application"] -- "forwards to" --> B["mylist@sympa1.invalid"]
    B -- "relay rule sympa1.invalid" --> C["Postfix of sympa1"]
    C --> D["Sympa<br/>mylist@example.org"]
```

L'applicazione Mail rifiuta un messaggio a un indirizzo sconosciuto durante la sessione SMTP.
Quindi ogni indirizzo Sympa deve esistere nell'applicazione Mail. Ognuno è un indirizzo del
dominio delle liste con una destinazione esterna: lo stesso nome nel dominio in entrata
dell'istanza, per esempio `mylist@sympa1.invalid`. La regola di inoltro dell'istanza porta poi
la posta al modulo.

Un'istanza richiede 6 indirizzi per Sympa stesso, più 5 per lista. Con 3 liste, sono 21
indirizzi. Gli indirizzi di Sympa iniziano con il nome dell'istanza, quindi non entrano mai in
conflitto con un utente:

| Indirizzo | Scopo |
| --- | --- |
| `sympa1@example.org` | comandi via email, come `subscribe` o `help` |
| `sympa1-request@example.org` | va ai listmaster |
| `sympa1-owner@example.org` | va ai listmaster |
| `sympa1-listmaster@example.org` | va ai listmaster |
| `sympa1-bounce@example.org` | rimbalzi, con VERP |
| `sympa1-abuse-feedback-report@example.org` | segnalazioni di abuso, gestite come rimbalzi |

Ogni lista, per esempio `mylist`, ha 5 indirizzi:

| Indirizzo | Scopo |
| --- | --- |
| `mylist@example.org` | messaggi alla lista |
| `mylist-request@example.org` | i proprietari della lista |
| `mylist-editor@example.org` | i moderatori della lista |
| `mylist-unsubscribe@example.org` | disiscrizione via email |
| `mylist-owner@example.org` | rimbalzi della lista |

### La pagina Liste li gestisce

Il modulo può leggere gli indirizzi dell'applicazione Mail, ma non può crearli né rimuoverli:
il suo ruolo `mailadm` non lo consente. La pagina Liste lo fa con il token dell'amministratore
che ha effettuato l'accesso, il quale deve avere il diritto di eseguire `add-address` e
`remove-address` sul server di posta.

- Quando mancano gli indirizzi di Sympa, un banner li mostra con un pulsante **Crea indirizzi di
  Sympa**. Farlo una volta, dopo il primo salvataggio delle Impostazioni.
- La creazione di una lista crea prima i suoi 5 indirizzi, o nessuno se uno viene rifiutato. La
  pagina controlla che nessun utente, gruppo o altro indirizzo abbia lo stesso nome. Se poi
  Sympa non riesce a creare la lista, gli indirizzi vengono rimossi di nuovo.
- La distruzione di una lista rimuove i suoi indirizzi.
- Quando mancano gli indirizzi di una lista, la lista mostra un'etichetta rossa **Mancanti** e
  un pulsante **Crea indirizzi**. Usarlo, per esempio, dopo che qualcuno li ha rimossi
  nell'applicazione Mail.
- Gli indirizzi che inoltrano all'istanza ma non corrispondono ad alcuna lista sono mostrati con
  un pulsante **Rimuovi indirizzi inutilizzati**. Succede quando una lista viene chiusa
  nell'interfaccia web di Sympa.
- Quando il server di posta o il dominio delle liste cambia nelle Impostazioni, la pagina sposta
  gli indirizzi di Sympa dopo il salvataggio. Questo è possibile solo prima della prima lista.
  Se lo spostamento fallisce, la sezione **Posta delle liste** mostra **Indirizzi email non
  spostati**. Creare gli indirizzi mancanti dalla pagina Liste. I vecchi indirizzi restano
  nell'applicazione Mail: rimuoverli lì. Anche **Prima di rimuovere l'istanza** li trova, a meno
  che il server di posta sia cambiato.

La pagina rimuove solo gli indirizzi che inoltrano a questa istanza.

Nulla è automatico al di fuori della pagina Liste. `create-list` e `destroy-list` chiamate con
`api-cli` non toccano gli indirizzi. Una lista creata o chiusa nell'interfaccia web di Sympa non
ottiene indirizzi, oppure li conserva: usare i pulsanti della pagina Liste.

## Liste

La pagina Liste mostra le liste dell'istanza con oggetto, stato, numero di iscritti e stato dei
loro indirizzi di posta.

**Crea lista** richiede:

- il nome: lettere minuscole, cifre, punto, trattino e trattino basso, fino a 50 caratteri. I
  nomi degli indirizzi di Sympa e i nomi che terminano con un suffisso di lista, come `-owner`,
  vengono rifiutati.
- l'oggetto.
- il tipo, un modello di lista di Sympa. Vedere la [guida utente](user-guide.md#tipi-di-lista).
- i proprietari, almeno un indirizzo.
- una descrizione facoltativa.

**Distruggi lista** elimina definitivamente la lista, i suoi iscritti e i suoi archivi. La
pagina chiede di digitare il nome della lista.

```sh
api-cli run module/sympa1/list-lists
api-cli run module/sympa1/create-list --data '{"name": "mylist", "subject": "My list", "type": "discussion_list", "owners": ["owner@example.org"]}'
api-cli run module/sympa1/destroy-list --data '{"name": "mylist"}'
```

Iscritti, moderazione, archivi e le altre impostazioni delle liste si gestiscono
nell'interfaccia web di Sympa, a cura dei proprietari o dei listmaster.

## Interfaccia web e accesso

Con un dominio utente, gli utenti accedono con il proprio nome utente o indirizzo email e la
password del dominio. Sympa li identifica tramite l'attributo LDAP `mail`: un utente senza
`mail` non può accedere. Gli utenti nascosti del dominio utente sono esclusi. Le altre persone,
per esempio iscritti esterni, usano un account Sympa con password.

### Primo accesso di un listmaster

Un listmaster è un indirizzo dell'impostazione `listmasters`. Sympa concede i diritti di
amministratore a chiunque acceda con quell'indirizzo.

- Con un dominio utente, l'indirizzo del listmaster deve essere l'attributo `mail` di un utente
  del dominio. Accedere con il nome utente e la password di quell'utente.
- Senza un dominio utente, o per un indirizzo esterno ad esso, fare clic su **Primo accesso?**
  o **Password dimenticata?** nella pagina di accesso e inserire l'indirizzo. Sympa invia un
  link via email per impostare la password, quindi prima lo smarthost deve funzionare.

Quando il dominio utente non esiste, il modulo si avvia con l'accesso LDAP disattivato e
registra un avviso nel log. Quando il dominio utente o lo smarthost non possono essere letti,
per esempio all'avvio del sistema, il pod si avvia con le impostazioni precedenti.

## Backup, ripristino, clonazione e spostamento

Il backup contiene un dump del database, la password del database, il segreto dei cookie di
Sympa e i volumi `sympa-etc`, `sympa-data` e `sympa-spool`.

**Ripristino.** Il database viene recuperato, poi `configure-module` viene eseguito con le
impostazioni salvate. Il dominio in entrata viene mantenuto, quindi gli indirizzi
nell'applicazione Mail restano validi. La regola di inoltro viene aggiornata sul posto con il
nuovo indirizzo e la nuova porta del nodo. Let's Encrypt viene disattivato: riattivarlo nelle
Impostazioni. Un dominio utente mancante nel cluster viene scartato con un avviso. Se un'altra
istanza del cluster usa già il dominio in entrata, l'istanza ripristinata ne prende uno nuovo
con un avviso, e i suoi indirizzi devono essere creati di nuovo dalla pagina Liste.

L'istanza ripristinata si avvia senza rotta web e senza regola di inoltro, con un avviso,
quando:

- il nome host è usato da un'altra applicazione,
- il server di posta del backup non esiste nel cluster, o non ha il dominio delle liste,
- un'altra istanza Sympa usa già il dominio delle liste.

Completare la configurazione nelle Impostazioni.

**Clonazione.** La copia ottiene un proprio dominio in entrata e una propria porta, nessuna
rotta web e nessuna regola di inoltro. L'origine continua a funzionare.

**Spostamento.** La nuova istanza rileva la rotta web, il dominio in entrata e la regola di
inoltro dell'origine. Let's Encrypt viene disattivato, perché il nuovo nodo potrebbe non
rispondere ancora sulle porte 80 e 443.

Una copia, creata da una clonazione o da un ripristino accanto all'istanza originale, mantiene
il nome host e il dominio delle liste dell'originale. Funziona solo quando l'originale non
esiste più:

1. Nell'istanza originale, aprire Impostazioni. In fondo alla pagina, dopo la barra Salva,
   fare clic su **Rimuovi tutti gli indirizzi email**.
2. Rimuovere l'istanza originale.
3. Nella copia, aprire Impostazioni e salvare.
4. Nella copia, aprire la pagina Liste e creare gli indirizzi mancanti.

## Disinstallazione

> **Attenzione**
> La rimozione del modulo non rimuove i suoi indirizzi dall'applicazione Mail. Rimuoverli
> prima, altrimenti occorre rimuoverli a mano.

1. Aprire le Impostazioni dell'istanza. In fondo alla pagina, dopo la barra Salva, trovare la
   sezione **Prima di rimuovere l'istanza** e fare clic su **Rimuovi tutti gli indirizzi
   email**.
2. Rimuovere il modulo:

```sh
remove-module --no-preserve sympa1
```

La regola di inoltro viene rimossa dall'applicazione Mail, se punta ancora a questa istanza.

Se il modulo è già stato rimosso, aprire l'applicazione Mail, pagina Indirizzi, ed eliminare
ogni indirizzo del dominio delle liste la cui destinazione termina con `@sympa1.invalid`: i 6
indirizzi di Sympa e i 5 indirizzi di ogni lista.

## Risoluzione dei problemi

Iniziare dalla pagina Stato. La sua sezione **Stato di salute di Sympa** segnala questi
problemi:

| Avviso | Cosa fare |
|---|---|
| L'interfaccia web non è pubblicata | L'istanza è stata clonata o ripristinata accanto a quella originale. Rimuovere l'istanza originale, poi salvare le Impostazioni. |
| L'interfaccia web non risponde | Controllare i log, poi riavviare l'applicazione. |
| Il server di posta non esiste più | Ripristinare l'applicazione Mail, oppure scegliere un altro server di posta se l'istanza non ha liste. |
| Smarthost non configurato | Configurare lo smarthost del cluster. |
| La posta delle liste non arriva a Sympa | La regola di inoltro dell'istanza manca, è disattivata o punta altrove. Aprire Impostazioni e salvare. |
| Mancano indirizzi email | Aprire la pagina Liste e creare gli indirizzi mancanti. |
| Il dominio utente non esiste più | Ripristinare il dominio utente, oppure sceglierne un altro nelle Impostazioni. |
| La posta in uscita è bloccata | Leggere il motivo nell'avviso, poi controllare le impostazioni dello smarthost del cluster. |

**Posta in arrivo non controllata** è una notifica informativa: l'applicazione Mail non ha fornito i
propri indirizzi o le regole di inoltro. Controllare che sia in esecuzione, poi ricaricare la
pagina.

**Impossibile leggere alcuni valori** significa che un servizio è in esecuzione ma non fornisce
i suoi dati. Se Sympa è appena stato avviato, ricaricare la pagina. Altrimenti controllare i
log.

Leggere poi i log del modulo:

```sh
journalctl _UID=$(id -u sympa1)
```

All'interno del pod, ogni servizio scrive nel journal con il proprio nome come identificatore,
per esempio `postfix-app` o `sympa-app`.

Un messaggio inviato a una lista non arriva agli iscritti. Controllare ogni passo del percorso,
in questo ordine. La pagina Stato controlla i primi due.

1. Gli indirizzi esistono. La pagina Liste non mostra alcuna etichetta rossa **Mancanti** né il
   banner **Mancano indirizzi di Sympa**. Se l'applicazione Mail rifiuta il messaggio, il
   mittente riceve un rimbalzo per utente sconosciuto.
2. La regola di inoltro esiste. Le regole di inoltro dell'applicazione Mail mostrano una regola
   `recipient` per `sympa1.invalid`. La regola viene creata salvando di nuovo le Impostazioni.

   ```sh
   api-cli run module/mail1/list-relay-rules
   ```

3. Il messaggio è arrivato al modulo:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=postfix-app
   ```

4. La posta in uscita non è bloccata nella coda del modulo. Una coda piena di solito significa
   che lo smarthost del cluster manca o rifiuta l'accesso. La pagina Stato indica il numero di
   messaggi in attesa, quelli bloccati e il motivo. Per il dettaglio di ogni messaggio:

   ```sh
   runagent -m sympa1 podman exec postfix-app postqueue -p
   ```

5. Sympa ha elaborato il messaggio:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=sympa-app
   ```

Un messaggio trattenuto per la moderazione, o rifiutato perché il mittente non è iscritto a una
lista privata, è un normale comportamento di Sympa. Controllare le impostazioni della lista
nell'interfaccia web di Sympa.

Un rimbalzo inviato a `sympa1-request` o `sympa1-owner` viene scartato, con una riga
`sympa-deliver: bounce from <...> dropped` nel log di `postfix-app`. Un indirizzo di listmaster
che genera rimbalzi andrebbe altrimenti in ciclo all'infinito. Controllare gli indirizzi dei
listmaster.

Il modulo accetta messaggi fino a 100 MB. L'applicazione Mail può avere un limite inferiore.

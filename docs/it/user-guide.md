# Guida utente

[English](../user-guide.md) · [Français](../fr/user-guide.md) · [Español](../es/user-guide.md) · **Italiano** · [Deutsch](../de/user-guide.md)

Questa guida è per chi usa le mailing list: gli iscritti, e i proprietari e moderatori che
gestiscono una lista. L'amministratore fornisce l'indirizzo dell'interfaccia web, come
`https://sympa.example.org/sympa`, e l'indirizzo per i comandi via email, come
`sympa1@example.org`.

Gli esempi usano la lista `mylist@example.org`.

## Ruoli

```mermaid
flowchart LR
    SUB["Subscriber<br/>receives and posts"]
    MOD["Moderator<br/>accepts or rejects posts"]
    OWN["Owner<br/>manages members and settings"]
    LM["Listmaster<br/>creates lists, all rights"]
    SUB --- MOD --- OWN --- LM
```

Un **iscritto** riceve i messaggi della lista e, a seconda della lista, può inviarne. Un
**moderatore** accetta o rifiuta i messaggi trattenuti per la moderazione. Un **proprietario**
gestisce i membri e le impostazioni della lista. Un **listmaster** amministra l'intero server
Sympa.

## Accedere all'interfaccia web

Aprire l'indirizzo fornito dall'amministratore, poi **Accedi**.

Chi ha un account nel dominio aziendale accede con il proprio nome utente o indirizzo email e
la password abituale. Sympa riconosce l'utente dall'indirizzo email del suo account.

Chi non ha un account aziendale fa clic su **Primo accesso?** e inserisce il proprio indirizzo
email. Sympa invia un link per scegliere una password. In seguito usare allo stesso modo
**Password dimenticata?**.

## Iscriversi e disiscriversi

Dal web, aprire la lista, poi **Iscriviti** o **Disiscriviti**. **Le mie liste** mostra le
liste a cui si è iscritti.

Via email, inviare un messaggio a `sympa1@example.org`. L'oggetto può essere vuoto. Scrivere il
comando nel corpo:

```text
SUBSCRIBE mylist John Smith
```

```text
UNSUBSCRIBE mylist
```

Si può anche inviare un messaggio qualsiasi a `mylist-unsubscribe@example.org` per lasciare la
lista.

Sympa può rispondere con una richiesta di conferma. Rispondere, o seguire il link, per
terminare. In alcune liste il proprietario deve prima approvare la richiesta.

## Inviare un messaggio a una lista

Inviare il messaggio a `mylist@example.org`. A seconda della lista:

- arriva subito a tutti gli iscritti,
- attende un moderatore, e Sympa lo comunica,
- viene rifiutato, per esempio quando solo gli iscritti possono inviare e non lo si è, oppure
  quando si scrive da un indirizzo diverso da quello con cui ci si è iscritti.

Quando il dominio di posta chiede ai destinatari di rifiutare i messaggi che non ha inviato
direttamente, una policy DMARC `p=reject`, Sympa invia il messaggio con la lista come mittente
e il nome dell'autore al suo interno. È normale: altrimenti i destinatari lo rifiuterebbero.

## Comandi via email

Inviarli a `sympa1@example.org`, uno per riga nel corpo del messaggio. Questi sono i comandi di
Sympa:

| Comando | Effetto |
| --- | --- |
| `HELP` | invia l'elenco dei comandi |
| `LISTS` | elenca le mailing list del server |
| `INFO mylist` | descrive una lista |
| `WHICH` | elenca le proprie iscrizioni |
| `SUBSCRIBE mylist First Last` | iscrive |
| `UNSUBSCRIBE mylist` | disiscrive |
| `UNSUBSCRIBE * your@address` | disiscrive da tutte le liste |
| `SET mylist DIGEST` | un riepilogo invece di ogni messaggio |
| `SET mylist NOMAIL` | interrompe i messaggi, si resta iscritti |
| `SET mylist MAIL` | di nuovo tutti i messaggi |
| `REVIEW mylist` | elenca gli iscritti, se la lista lo consente |
| `LAST mylist` | invia l'ultimo messaggio della lista |
| `INDEX mylist` | elenca i file dell'archivio |
| `GET mylist <file>` | invia un file dell'archivio |

Proprietari e moderatori hanno inoltre:

| Comando | Effetto |
| --- | --- |
| `ADD mylist user@example.com First Last` | aggiunge un iscritto |
| `DEL mylist user@example.com` | rimuove un iscritto |
| `MODINDEX mylist` | elenca i messaggi in attesa di moderazione |
| `DISTRIBUTE mylist <key>` | accetta un messaggio trattenuto |
| `REJECT mylist <key>` | rifiuta un messaggio trattenuto |

## Moderare una lista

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

Quando un messaggio richiede moderazione, Sympa lo invia via email ai moderatori. Accettarlo o
rifiutarlo con i link di quell'email, rispondendo con il comando `DISTRIBUTE` o `REJECT`
indicato, oppure dal web nel menu **Modera** della lista.

## Gestire una lista dal web

I proprietari aprono la lista, poi **Amministra**. Da lì gestiscono gli iscritti, li
aggiungono o rimuovono uno a uno o in blocco, modificano le impostazioni della lista, i modelli
dei messaggi e gli archivi.

I listmaster creano le liste dalla pagina Liste del modulo NS8. Una lista creata solo
nell'interfaccia web di Sympa non ha un indirizzo di posta e non riceve posta: rivolgersi
all'amministratore NS8.

## Tipi di lista

Una lista nasce da un tipo scelto al momento della creazione. Il proprietario può modificare in
seguito ogni impostazione. Questi sono i tipi di Sympa:

| Tipo | In breve |
| --- | --- |
| Lista di discussione | archivi pubblici, inviano solo gli iscritti |
| Newsletter | pubblica e moderata, indirizzi degli iscritti nascosti |
| Newsletter HTML | come Newsletter, inviata in HTML |
| Hotline | tutti possono inviare, archivi privati, iscrizione controllata |
| Gruppo di lavoro privato | inviano solo gli iscritti, archivi privati, iscrizione controllata |
| Riservata | solo il proprietario aggiunge membri, archivi privati, lista visibile solo ai membri |
| Forum web pubblico | si legge via email o negli archivi web |

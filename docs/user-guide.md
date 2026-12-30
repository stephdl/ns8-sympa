# User guide

**English** · [Français](fr/user-guide.md) · [Español](es/user-guide.md) · [Italiano](it/user-guide.md) · [Deutsch](de/user-guide.md)

This guide is for the people who use the mailing lists: the subscribers, and the owners and
moderators who run a list. Your administrator gives you the address of the web interface, like
`https://sympa.example.org/sympa`, and the address for mail commands, like
`sympa1@example.org`.

The examples use the list `mylist@example.org`.

## Roles

```mermaid
flowchart LR
    SUB["Subscriber<br/>receives and posts"]
    MOD["Moderator<br/>accepts or rejects posts"]
    OWN["Owner<br/>manages members and settings"]
    LM["Listmaster<br/>creates lists, all rights"]
    SUB --- MOD --- OWN --- LM
```

A **subscriber** receives the messages of the list and, depending on the list, can post. A
**moderator** accepts or rejects the messages held for moderation. An **owner** manages the
members and the settings of the list. A **listmaster** runs the whole Sympa server.

## Log in to the web interface

Open the address your administrator gave you, then **Login**.

If you have an account in the company domain, log in with your user name or your email address,
and your usual password. Sympa knows you by the email address of your account.

If you have no company account, click **First login?** and enter your email address. Sympa sends
you a link to choose a password. Use **Lost password?** the same way later.

## Subscribe and unsubscribe

On the web, open the list, then **Subscribe** or **Unsubscribe**. **My lists** shows the lists
you are subscribed to.

By mail, send a message to `sympa1@example.org`. The subject can be empty. Write the command in
the body:

```text
SUBSCRIBE mylist John Smith
```

```text
UNSUBSCRIBE mylist
```

You can also send any message to `mylist-unsubscribe@example.org` to leave the list.

Sympa may answer with a confirmation request. Reply to it, or follow its link, to finish. On some
lists the owner must approve your request first.

## Post to a list

Send your message to `mylist@example.org`. Depending on the list:

- it goes to every subscriber at once,
- it waits for a moderator, and Sympa tells you so,
- it is refused, for example when only subscribers may post and you are not one, or when you
  write from another address than the one you subscribed with.

When your mail domain asks receivers to refuse messages it did not send itself, a DMARC
`p=reject` policy, Sympa sends your message with the list as sender and your name in it. This is
normal: the receivers would refuse it otherwise.

## Mail commands

Send them to `sympa1@example.org`, one per line in the body of the message. These are the Sympa
commands:

| Command | Does |
| --- | --- |
| `HELP` | sends the list of commands |
| `LISTS` | lists the mailing lists of the server |
| `INFO mylist` | describes a list |
| `WHICH` | lists your subscriptions |
| `SUBSCRIBE mylist First Last` | subscribes you |
| `UNSUBSCRIBE mylist` | unsubscribes you |
| `UNSUBSCRIBE * your@address` | unsubscribes you from every list |
| `SET mylist DIGEST` | one digest instead of every message |
| `SET mylist NOMAIL` | stops the messages, you stay subscribed |
| `SET mylist MAIL` | back to every message |
| `REVIEW mylist` | lists the subscribers, if the list allows it |
| `LAST mylist` | sends the last message of the list |
| `INDEX mylist` | lists the archive files |
| `GET mylist <file>` | sends an archive file |

Owners and moderators also have:

| Command | Does |
| --- | --- |
| `ADD mylist user@example.com First Last` | adds a subscriber |
| `DEL mylist user@example.com` | removes a subscriber |
| `MODINDEX mylist` | lists the messages waiting for moderation |
| `DISTRIBUTE mylist <key>` | accepts a held message |
| `REJECT mylist <key>` | rejects a held message |

## Moderate a list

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

When a message needs moderation, Sympa mails it to the moderators. Accept or reject it with the
links of that mail, by replying with the `DISTRIBUTE` or `REJECT` command it gives, or on the web
in the **Moderate** menu of the list.

## Manage a list on the web

Owners open the list, then **Admin**. From there they manage the subscribers, add or remove
them one by one or in bulk, edit the list settings, the message templates and the archives.

The listmasters create the lists from the Lists page of the NS8 module. A list created only in
the Sympa web interface has no mail address and receives no mail: ask your NS8 administrator.

## List types

A list starts from a type chosen at creation. The owner can change each setting later. These are
the Sympa types:

| Type | In short |
| --- | --- |
| Discussion list | public archives, only subscribers post |
| Newsletter | public and moderated, subscriber addresses hidden |
| HTML newsletter | like Newsletter, sent as HTML |
| Hotline | everyone may post, private archives, controlled subscription |
| Private working group | only subscribers post, private archives, controlled subscription |
| Confidential | only the owner adds members, private archives, list visible to members only |
| Public web forum | read by mail or in the web archives |

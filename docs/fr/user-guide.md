# Guide de l'utilisateur

[English](../user-guide.md) · **Français** · [Español](../es/user-guide.md) · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Ce guide s'adresse aux personnes qui utilisent les listes de diffusion : les abonnés, ainsi que
les propriétaires et les modérateurs qui animent une liste. Votre administrateur vous donne
l'adresse de l'interface web, du type `https://sympa.example.org/sympa`, et l'adresse pour les
commandes par email, du type `sympa1@example.org`.

Les exemples utilisent la liste `mylist@example.org`.

## Rôles

```mermaid
flowchart LR
    SUB["Subscriber<br/>receives and posts"]
    MOD["Moderator<br/>accepts or rejects posts"]
    OWN["Owner<br/>manages members and settings"]
    LM["Listmaster<br/>creates lists, all rights"]
    SUB --- MOD --- OWN --- LM
```

Un **abonné** reçoit les messages de la liste et, selon la liste, peut en envoyer. Un
**modérateur** accepte ou rejette les messages retenus pour modération. Un **propriétaire** gère
les membres et la configuration de la liste. Un **listmaster** administre tout le serveur Sympa.

## Se connecter à l'interface web

Ouvrez l'adresse que votre administrateur vous a donnée, puis **Connexion**.

Si vous avez un compte dans le domaine de l'entreprise, connectez-vous avec votre nom
d'utilisateur ou votre adresse email, et votre mot de passe habituel. Sympa vous reconnaît par
l'adresse email de votre compte.

Si vous n'avez pas de compte d'entreprise, cliquez sur **Première connexion ?** et saisissez
votre adresse email. Sympa vous envoie un lien pour choisir un mot de passe. Utilisez
**Mot de passe perdu ?** de la même façon par la suite.

## S'abonner et se désabonner

Sur le web, ouvrez la liste, puis **S'abonner** ou **Se désabonner**. **Mes listes** affiche les
listes auxquelles vous êtes abonné.

Par email, envoyez un message à `sympa1@example.org`. L'objet peut être vide. Écrivez la
commande dans le corps du message :

```text
SUBSCRIBE mylist John Smith
```

```text
UNSUBSCRIBE mylist
```

Vous pouvez aussi envoyer n'importe quel message à `mylist-unsubscribe@example.org` pour quitter
la liste.

Sympa peut répondre par une demande de confirmation. Répondez-y, ou suivez son lien, pour
terminer. Sur certaines listes, le propriétaire doit d'abord approuver votre demande.

## Envoyer un message à une liste

Envoyez votre message à `mylist@example.org`. Selon la liste :

- il part aussitôt vers tous les abonnés,
- il attend un modérateur, et Sympa vous le signale,
- il est refusé, par exemple quand seuls les abonnés peuvent écrire et que vous ne l'êtes pas,
  ou quand vous écrivez depuis une autre adresse que celle avec laquelle vous vous êtes abonné.

Quand votre domaine de messagerie demande aux destinataires de refuser les messages qu'il n'a
pas envoyés lui-même, une politique DMARC `p=reject`, Sympa envoie votre message avec la liste
comme expéditeur, en y faisant figurer votre nom. C'est normal : sinon, les destinataires le
refuseraient.

## Commandes par email

Envoyez-les à `sympa1@example.org`, une par ligne dans le corps du message. Voici les commandes
de Sympa :

| Commande | Effet |
| --- | --- |
| `HELP` | envoie la liste des commandes |
| `LISTS` | énumère les listes de diffusion du serveur |
| `INFO mylist` | décrit une liste |
| `WHICH` | énumère vos abonnements |
| `SUBSCRIBE mylist First Last` | vous abonne |
| `UNSUBSCRIBE mylist` | vous désabonne |
| `UNSUBSCRIBE * your@address` | vous désabonne de toutes les listes |
| `SET mylist DIGEST` | un condensé au lieu de chaque message |
| `SET mylist NOMAIL` | arrête les messages, vous restez abonné |
| `SET mylist MAIL` | de nouveau tous les messages |
| `REVIEW mylist` | énumère les abonnés, si la liste le permet |
| `LAST mylist` | envoie le dernier message de la liste |
| `INDEX mylist` | énumère les fichiers d'archives |
| `GET mylist <file>` | envoie un fichier d'archive |

Les propriétaires et les modérateurs ont aussi :

| Commande | Effet |
| --- | --- |
| `ADD mylist user@example.com First Last` | ajoute un abonné |
| `DEL mylist user@example.com` | retire un abonné |
| `MODINDEX mylist` | énumère les messages en attente de modération |
| `DISTRIBUTE mylist <key>` | accepte un message retenu |
| `REJECT mylist <key>` | rejette un message retenu |

## Modérer une liste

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

Quand un message demande une modération, Sympa l'envoie aux modérateurs. Acceptez-le ou
rejetez-le avec les liens de cet email, en répondant avec la commande `DISTRIBUTE` ou `REJECT`
qu'il indique, ou sur le web dans le menu **Modérer** de la liste.

## Gérer une liste sur le web

Les propriétaires ouvrent la liste, puis **Admin**. De là, ils gèrent les abonnés, les ajoutent
ou les retirent un par un ou en masse, modifient la configuration de la liste, les modèles de
messages et les archives.

Les listmasters créent les listes depuis la page Listes du module NS8. Une liste créée seulement
dans l'interface web de Sympa n'a pas d'adresse email et ne reçoit aucun courrier : demandez à
votre administrateur NS8.

## Types de listes

Une liste part d'un type choisi à sa création. Le propriétaire peut ensuite modifier chaque
réglage. Voici les types de Sympa :

| Type | En bref |
| --- | --- |
| Liste de discussion | archives publiques, seuls les abonnés écrivent |
| Lettre d'information | publique et modérée, adresses des abonnés masquées |
| Lettre d'information HTML | comme la Lettre d'information, envoyée en HTML |
| Hotline | tout le monde peut écrire, archives privées, abonnement contrôlé |
| Groupe de travail privé | seuls les abonnés écrivent, archives privées, abonnement contrôlé |
| Confidentielle | seul le propriétaire ajoute des membres, archives privées, liste visible des seuls membres |
| Forum web public | lecture par email ou dans les archives web |

# Architecture

[English](../architecture.md) · **Français** · [Español](../es/architecture.md) · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Le fonctionnement interne de ns8-sympa. Pour l'usage quotidien du module, voir le
[guide de l'administrateur](admin-guide.md).

## Parcours du courrier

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

Le Postfix du module n'accepte du courrier que pour le domaine entrant, il ne peut donc pas
servir de relais ouvert. Sans smarthost, le courrier sortant attend dans sa file avec
`4.3.2 smarthost is not configured`. Il n'envoie jamais de courrier directement.

Chaque instance a un domaine entrant, `<module_id>.invalid`, enregistré dans `INBOUND_DOMAIN`.
Le domaine de premier niveau `.invalid` ne se résout jamais, ce courrier ne peut donc pas sortir
du cluster par erreur. Les adresses de Sympa tirent leur préfixe de ce domaine, elles survivent
ainsi à une restauration et à un déplacement.

### Règle de relais

À chaque configuration, le module crée une règle de relais `recipient` sur l'application Mail
choisie : `<INBOUND_DOMAIN>` va au Postfix du module, publié sur l'adresse VPN du nœud et le
second port TCP donné par le cœur. Quand la règle existe déjà, par exemple après une
restauration ou un déplacement, le module la met à jour avec `alter-relay-rule`. Quand le serveur
de messagerie change, la règle est retirée du précédent. Quand l'instance est supprimée, la règle
n'est retirée que si elle pointe encore vers cette instance. Le rôle `mailadm` modifie les règles
de relais et lit les adresses, il ne peut ni les créer ni les retirer.

### Remise à Sympa

Postfix transmet chaque message à `sympa-deliver`, qui fait correspondre
`<local>@<INBOUND_DOMAIN>` au domaine des listes :

| Partie locale | Destination |
| --- | --- |
| `sympa1-bounce`, `sympa1-abuse-feedback-report` | file des rebonds |
| `sympa1`, `sympa1-listmaster` | file de Sympa |
| `sympa1-request`, `sympa1-owner` | listmaster, les rebonds sont abandonnés |
| `<list>-owner` | file des rebonds de la liste |
| tout le reste | file de Sympa |

Un rebond envoyé à `sympa1-request` ou `sympa1-owner` est abandonné : une adresse de listmaster en
rebond bouclerait sans fin. Les adresses de rebond VERP comme `sympa1-bounce+...@example.org`
fonctionnent avec l'unique adresse de rebond : l'application Mail conserve l'extension `+` quand
elle transfère.

## Web

```mermaid
flowchart LR
    B[Browser] -- "https://host/sympa" --> T["Traefik :443"]
    T -- "127.0.0.1:TCP_PORT" --> N["wwsympa-app<br/>nginx :8080"]
    N -- "FastCGI 127.0.0.1:9000" --> W["wwsympa.fcgi<br/>3 workers"]
    W -- "accountprovider = 10.0.2.2" --> L["LDAP proxy of the node"]
```

Traefik redirige toujours HTTP vers HTTPS, car les cookies de wwsympa ne sont sécurisés qu'avec
HTTPS. La connexion essaie d'abord LDAP, avec `uid` sur OpenLDAP ou `sAMAccountName` sur Active
Directory, ou l'attribut `mail`, puis les comptes Sympa.

## Conteneurs

Le pod rootless `sympa` utilise slirp4netns avec `allow_host_loopback`. La boucle locale du nœud
est `10.0.2.2` dans le pod : le nom `accountprovider` pointe vers elle, et un smarthost sur
`127.0.0.1` du nœud est lui aussi joint à cette adresse.

| Service | Image | Rôle |
| --- | --- | --- |
| `postgresql-app.service` | `docker.io/postgres`, 18 | base de données `sympa` |
| `sympa-app.service` | `ghcr.io/stephdl/sympa-app` | `sympa_msg`, `bulk`, `bounced`, `archived`, `task_manager` |
| `postfix-app.service` | `ghcr.io/stephdl/sympa-app` | SMTP entrant depuis l'application Mail, relais vers le smarthost |
| `wwsympa-app.service` | `ghcr.io/stephdl/sympa-app` | nginx et le serveur FastCGI wwsympa |

`sympa-app` est construite dans ce dépôt à partir de Rocky Linux avec les paquets EPEL `sympa` et
`sympa-nginx`. Renovate suit la version EPEL. Les trois conteneurs Sympa génèrent leur
configuration à partir de variables d'environnement à chaque démarrage. Le conteneur `sympa-app`
crée ou met à niveau le schéma de la base de données à son démarrage. Si un démon Sympa
s'arrête, le conteneur s'arrête et systemd le redémarre.

`sympa.service` crée le pod et exécute `bin/sympa-config` auparavant. `sympa-config` écrit :

- `state/sympa.env` : domaine, listmasters, URL web, domaine entrant, préfixe du robot, langue,
- `state/secrets/ldap.env` : connexion au domaine utilisateur, mode 0600,
- `state/secrets/smarthost.env` : réglages du smarthost, mode 0600.

Quand le domaine utilisateur ou le smarthost ne peut pas être lu, il conserve le fichier
précédent, le pod démarre donc quand même. `create-module` génère le mot de passe de la base de
données et le secret des cookies de Sympa dans `state/secrets/`. Aucun secret n'est enregistré
dans l'environnement du module.

Sympa fonctionne avec `dmarc_protection.mode dmarc_reject` et Postfix accepte les messages
jusqu'à 100 Mo.

### Volumes

| Volume | Contenu | Sauvegarde |
| --- | --- | --- |
| `sympa-etc` | `/etc/sympa`, configuration générée et modèles de listes | oui |
| `sympa-data` | `/var/lib/sympa`, configurations des listes et archives web, peut être placé sur un disque supplémentaire | oui |
| `sympa-spool` | `/var/spool/sympa` | oui |
| `postfix-queue` | la file d'attente du Postfix du module | non |
| `postgres-data` | la base de données | par un export |

## Sauvegarde et restauration

```mermaid
flowchart LR
    DB[("postgres-data")] -- "module-dump-state<br/>pg_dump" --> F["state/sympa.pg_dump"]
    F --> R[("Restic backup")]
    V["sympa-etc, sympa-data,<br/>sympa-spool"] --> R
    S["secrets: postgres.env,<br/>sympa.env"] --> R
    R -- "restore-module" --> T["temporary PostgreSQL,<br/>no network, pg_restore"]
    T --> C["configure-module<br/>Let's Encrypt off"]
```

`restore-module` recopie les paramètres et conserve le domaine entrant. Si une autre instance
l'utilise, il prend `<module_id>.invalid`, ou `<module_id>-<uuid>.invalid`. Il charge l'export
dans un conteneur PostgreSQL temporaire sans réseau. Ensuite, il exécute `configure-module`, ou
démarre le pod sans route ni règle de relais quand la configuration ne peut pas fonctionner sur
ce cluster.

`clone-module` sans `replace` donne à la copie son propre domaine entrant et la redémarre, sans
route ni règle de relais. Avec `replace`, un déplacement, il reprend le domaine entrant de la
source et exécute `configure-module`.

## Événements et mise à jour

- `smarthost-changed` : redémarre le pod, pour que Postfix lise les nouveaux réglages.
- `user-domain-changed` : redémarre le pod quand le domaine utilisateur configuré a changé.
- `update-module.d/20restart` : redémarre le pod sur les nouvelles images. Sympa met à niveau son
  schéma au démarrage.

## Actions

| Action | Effet |
| --- | --- |
| `create-module` | mot de passe de la base de données et secret des cookies |
| `configure-module` | valide, définit l'environnement et la route, redémarre le pod, attend la bannière SMTP, définit la règle de relais |
| `get-configuration` | paramètres, serveurs de messagerie, domaines utilisateur, état du smarthost, domaines utilisés, nombre de listes |
| `get-health` | lecture seule : hôte, route, smarthost, serveur de messagerie, domaine utilisateur, réponse web, nombres de listes et d'abonnements, file d'attente du courrier. Aucune adresse, aucun nom de liste |
| `get-mail-link` | lecture seule : état de la règle de relais et nombre d'adresses email manquantes. Aucune adresse, aucun nom de liste |
| `list-lists` | listes, types de listes, adresses de Sympa et suffixes de liste |
| `create-list`, `destroy-list` | créer une liste à partir d'un modèle, purger une liste |
| `clone-module`, `restore-module` | copier et restaurer |
| `destroy-module` | retire la règle de relais, laisse les adresses |

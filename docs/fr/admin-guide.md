# Guide de l'administrateur

[English](../admin-guide.md) · **Français** · [Español](../es/admin-guide.md) · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Ce guide s'adresse à l'administrateur NS8 qui exploite le module. Les propriétaires de listes et
les abonnés ont leur propre [guide de l'utilisateur](user-guide.md). Le fonctionnement interne du
module est décrit dans l'[architecture](architecture.md).

Les exemples utilisent l'instance `sympa1`, le serveur de messagerie `mail1` et le domaine des
listes `example.org`.

## Prérequis

- Une instance de l'application Mail dans le cluster. Elle peut fonctionner sur un autre nœud.
- Le smarthost du cluster, défini dans Settings (Paramètres) > Email notifications (notifications
  par email) du cluster. Sans lui, le courrier sortant reste dans la file d'attente du module.
- Facultatif : un domaine utilisateur, OpenLDAP ou Active Directory, pour la connexion web.

## Installation

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

La commande renvoie le nom de l'instance, par exemple `sympa1`. Le volume `sympa-data` peut être
placé sur un disque supplémentaire à l'installation. Il contient les configurations des listes et
les archives web.

## Pages du module

**État** affiche la santé de Sympa, énumère les services en échec ou arrêtés, et affiche les
images et les volumes. La section **Santé de Sympa** apparaît après la première configuration.
Elle affiche un avertissement pour chaque problème détecté, puis trois cartes :
**Listes de diffusion**, avec le nombre de listes et d'abonnements, **Courrier entrant**, qui est
prêt ou indique ce qui manque, et **Courrier sortant**, qui est prêt, n'a pas de smarthost, ou
donne le nombre de messages en attente.

**Paramètres** comporte quatre sections : **Accès web**, avec le nom d'hôte et Let's Encrypt,
**Courrier des listes**, avec le serveur de messagerie et le domaine des listes,
**Administrateurs et connexion**, avec les listmasters et le domaine utilisateur, et
**Général**, avec la langue. Chaque avertissement s'affiche à côté de son champ. Un seul bouton
**Enregistrer les paramètres** enregistre les quatre sections. Sous le formulaire, la section
**Avant de supprimer l'instance** retire les adresses email.

**Listes** affiche les listes, les crée et les détruit, et gère leurs adresses email.

## Paramètres

La page Paramètres comporte quatre sections et un seul bouton **Enregistrer les paramètres**.
Remplissez-la, ou exécutez `configure-module` :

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

Lisez les paramètres avec `api-cli run module/sympa1/get-configuration`. Son champ
`mail_servers` donne l'UUID de chaque application Mail.

### Champs

`host`, `list_domain`, `listmasters` et `mail_server` sont obligatoires.

- `host` : nom d'hôte de l'interface web, avec au moins un point. Sympa répond sur
  `https://<host>/sympa`. HTTP est toujours redirigé vers HTTPS.
- `lets_encrypt` : demander un certificat Let's Encrypt pour `host`. Si le champ est omis, la
  valeur actuelle reste.
- `list_domain` : domaine de messagerie des listes, comme `mylist@example.org`. Ce doit être un
  domaine de l'application Mail. Il peut s'agir d'un domaine qui contient déjà des boîtes aux
  lettres. Il ne peut pas être le domaine LDAP interne du serveur de messagerie ni l'un de ses
  sous-domaines. Il ne peut pas être utilisé par une autre instance Sympa : Sympa exécute un
  robot par domaine. La page Paramètres signale les domaines déjà utilisés.
- `listmasters` : adresses email des administrateurs Sympa, au moins une.
- `mail_server` : UUID de l'instance de l'application Mail.
- `user_domain` : domaine utilisateur pour la connexion web. Une valeur vide désactive la
  connexion LDAP. Les comptes Sympa continuent de fonctionner.
- `default_lang` : langue par défaut de Sympa, comme `en-US` ou `fr`. Si le champ est omis, la
  valeur actuelle reste, `en-US` par défaut.

L'enregistrement des paramètres redémarre le pod. Pendant quelques secondes, l'application Mail
conserve le courrier des listes dans sa file d'attente et réessaie.

### Erreurs de validation

| Erreur | Signification |
| --- | --- |
| `host_format`, `host_pattern` | `host` n'est pas un nom d'hôte complet, par exemple il n'a pas de point |
| `domain_already_used_in_traefik` | une autre application utilise `host` |
| `newcert_acme_error` | Let's Encrypt ne peut pas délivrer de certificat pour `host` |
| `mail_server_not_found` | aucune application Mail avec cet UUID |
| `list_domain_not_in_mail_server` | l'application Mail n'a pas ce domaine |
| `list_domain_is_mail_internal_domain` | le domaine est le domaine LDAP interne du serveur de messagerie, ou l'un de ses sous-domaines |
| `list_domain_used_by_another_instance` | une autre instance Sympa gère ce domaine |
| `list_domain_locked`, `mail_server_locked` | l'instance a des listes |
| `user_domain_not_found` | le domaine utilisateur n'existe pas |

Dès que l'instance a des listes, le domaine des listes et le serveur de messagerie ne peuvent
plus changer. Sympa enregistre les listes et leurs abonnés sous le domaine des listes : avec un
autre domaine, ils disparaîtraient. Pour gérer un autre domaine, installez une autre instance.

## Adresses email

```mermaid
flowchart LR
    A["mylist@example.org<br/>address in the Mail application"] -- "forwards to" --> B["mylist@sympa1.invalid"]
    B -- "relay rule sympa1.invalid" --> C["Postfix of sympa1"]
    C --> D["Sympa<br/>mylist@example.org"]
```

L'application Mail rejette pendant la session SMTP un message destiné à une adresse inconnue.
Chaque adresse Sympa doit donc exister dans l'application Mail. Chacune est une adresse du
domaine des listes avec une destination externe : le même nom sur le domaine entrant de
l'instance, par exemple `mylist@sympa1.invalid`. La règle de relais de l'instance achemine
ensuite le courrier jusqu'au module.

Une instance a besoin de 6 adresses pour Sympa lui-même, plus 5 par liste. Avec 3 listes, cela
fait 21 adresses. Les adresses de Sympa commencent par le nom de l'instance, elles n'entrent donc
jamais en conflit avec un utilisateur :

| Adresse | Rôle |
| --- | --- |
| `sympa1@example.org` | commandes par email, comme `subscribe` ou `help` |
| `sympa1-request@example.org` | va aux listmasters |
| `sympa1-owner@example.org` | va aux listmasters |
| `sympa1-listmaster@example.org` | va aux listmasters |
| `sympa1-bounce@example.org` | rebonds, avec VERP |
| `sympa1-abuse-feedback-report@example.org` | signalements d'abus, traités comme des rebonds |

Chaque liste, par exemple `mylist`, a 5 adresses :

| Adresse | Rôle |
| --- | --- |
| `mylist@example.org` | envoi à la liste |
| `mylist-request@example.org` | les propriétaires de la liste |
| `mylist-editor@example.org` | les modérateurs de la liste |
| `mylist-unsubscribe@example.org` | désabonnement par email |
| `mylist-owner@example.org` | rebonds de la liste |

### La page Listes les gère

Le module peut lire les adresses de l'application Mail, mais il ne peut ni les créer ni les
retirer : son rôle `mailadm` ne le permet pas. La page Listes le fait avec le jeton de
l'administrateur connecté, qui doit avoir le droit d'exécuter `add-address` et `remove-address`
sur le serveur de messagerie.

- Quand les adresses de Sympa manquent, un bandeau les affiche avec un bouton
  **Créer les adresses de Sympa**. Faites-le une fois, après le premier enregistrement des
  Paramètres.
- La création d'une liste crée d'abord ses 5 adresses, ou aucune si l'une d'elles est refusée.
  La page vérifie qu'aucun utilisateur, groupe ou autre adresse ne porte le même nom. Si Sympa
  échoue ensuite à créer la liste, les adresses sont retirées.
- La destruction d'une liste retire ses adresses.
- Quand les adresses d'une liste manquent, la liste affiche une étiquette rouge **Manquantes** et
  un bouton **Créer les adresses**. Utilisez-le, par exemple, après que quelqu'un les a retirées
  dans l'application Mail.
- Les adresses qui transfèrent vers l'instance mais ne correspondent à aucune liste sont
  affichées avec un bouton **Retirer les adresses inutilisées**. Cela arrive quand une liste est
  fermée dans l'interface web de Sympa.
- Quand le serveur de messagerie ou le domaine des listes change dans les Paramètres, la page
  déplace les adresses de Sympa après l'enregistrement. Ce n'est possible qu'avant la première
  liste. Si le déplacement échoue, la section **Courrier des listes** affiche
  **Adresses email non déplacées**. Créez les adresses manquantes depuis la page Listes. Les
  anciennes adresses restent dans l'application Mail : retirez-les là. La section
  **Avant de supprimer l'instance** les trouve aussi, sauf si le serveur de messagerie a changé.

La page ne retire que les adresses qui transfèrent vers cette instance.

Rien n'est automatique en dehors de la page Listes. `create-list` et `destroy-list` appelées avec
`api-cli` ne touchent pas aux adresses. Une liste créée ou fermée dans l'interface web de Sympa
ne reçoit aucune adresse, ou les conserve : utilisez les boutons de la page Listes.

## Listes

La page Listes affiche les listes de l'instance avec leur sujet, leur état, leur nombre d'abonnés
et l'état de leurs adresses email.

**Créer une liste** demande :

- le nom : lettres minuscules, chiffres, point, tiret et tiret bas, 50 caractères au maximum.
  Les noms des adresses de Sympa et les noms qui se terminent par un suffixe de liste, comme
  `-owner`, sont refusés.
- le sujet.
- le type, un modèle de liste Sympa. Voir le [guide de l'utilisateur](user-guide.md#types-de-listes).
- les propriétaires, au moins une adresse.
- une description facultative.

**Détruire la liste** purge la liste, ses abonnés et ses archives. La page demande de saisir le
nom de la liste.

```sh
api-cli run module/sympa1/list-lists
api-cli run module/sympa1/create-list --data '{"name": "mylist", "subject": "My list", "type": "discussion_list", "owners": ["owner@example.org"]}'
api-cli run module/sympa1/destroy-list --data '{"name": "mylist"}'
```

Les abonnés, la modération, les archives et les autres réglages d'une liste sont gérés dans
l'interface web de Sympa, par les propriétaires ou les listmasters.

## Interface web et connexion

Avec un domaine utilisateur, les utilisateurs se connectent avec leur nom d'utilisateur ou leur
adresse email, et leur mot de passe du domaine. Sympa les identifie par l'attribut LDAP `mail` :
un utilisateur sans `mail` ne peut pas se connecter. Les utilisateurs masqués du domaine
utilisateur sont écartés. Les autres personnes, par exemple les abonnés externes, utilisent un
compte Sympa avec un mot de passe.

### Première connexion d'un listmaster

Un listmaster est une adresse du paramètre `listmasters`. Sympa donne les droits
d'administration à quiconque se connecte avec cette adresse.

- Avec un domaine utilisateur, l'adresse du listmaster doit être l'attribut `mail` d'un
  utilisateur du domaine. Connectez-vous avec le nom d'utilisateur et le mot de passe de cet
  utilisateur.
- Sans domaine utilisateur, ou pour une adresse extérieure à celui-ci, cliquez sur
  **Première connexion ?** ou **Mot de passe perdu ?** sur la page de connexion et saisissez
  l'adresse. Sympa envoie par email un lien pour définir le mot de passe, le smarthost doit donc
  fonctionner d'abord.

Quand le domaine utilisateur n'existe pas, le module démarre avec la connexion LDAP désactivée et
journalise un avertissement. Quand le domaine utilisateur ou le smarthost ne peut pas être lu,
par exemple au démarrage de la machine, le pod démarre avec les réglages précédents.

## Sauvegarde, restauration, clonage et déplacement

La sauvegarde contient un export de la base de données, le mot de passe de la base, le secret des
cookies de Sympa et les volumes `sympa-etc`, `sympa-data` et `sympa-spool`.

**Restauration.** La base de données revient, puis `configure-module` s'exécute avec les
paramètres enregistrés. Le domaine entrant est conservé, les adresses de l'application Mail
restent donc valides. La règle de relais est mise à jour sur place avec la nouvelle adresse et le
nouveau port du nœud. Let's Encrypt est désactivé : réactivez-le dans les Paramètres. Un domaine
utilisateur absent du cluster est retiré des paramètres, avec un avertissement. Si une autre instance du
cluster utilise déjà le domaine entrant, l'instance restaurée en prend un nouveau avec un
avertissement, et ses adresses doivent être créées à nouveau depuis la page Listes.

L'instance restaurée démarre sans route web et sans règle de relais, avec un avertissement,
quand :

- le nom d'hôte est utilisé par une autre application,
- le serveur de messagerie de la sauvegarde n'existe pas sur le cluster, ou n'a pas le domaine
  des listes,
- une autre instance Sympa utilise déjà le domaine des listes.

Terminez la configuration dans les Paramètres.

**Clonage.** La copie reçoit son propre domaine entrant et son propre port, sans route web ni
règle de relais. La source continue de fonctionner.

**Déplacement.** La nouvelle instance reprend la route web, le domaine entrant et la règle de
relais de la source. Let's Encrypt est désactivé, car le nouveau nœud ne répond peut-être pas
encore sur les ports 80 et 443.

Une copie, faite par un clonage ou par une restauration à côté de l'instance d'origine, conserve
le nom d'hôte et le domaine des listes de l'original. Elle ne fonctionne qu'une fois l'original
disparu :

1. Dans l'instance d'origine, ouvrez les Paramètres. En bas de la page, après la barre
   d'enregistrement, cliquez sur **Retirer toutes les adresses email**.
2. Supprimez l'instance d'origine.
3. Dans la copie, ouvrez les Paramètres et enregistrez.
4. Dans la copie, ouvrez la page Listes et créez les adresses manquantes.

## Désinstallation

> **Avertissement**
> La suppression du module ne retire pas ses adresses de l'application Mail. Retirez-les
> d'abord, sinon vous devrez les retirer à la main.

1. Ouvrez les Paramètres de l'instance. En bas de la page, après la barre d'enregistrement,
   trouvez la section **Avant de supprimer l'instance** et cliquez sur
   **Retirer toutes les adresses email**.
2. Supprimez le module :

```sh
remove-module --no-preserve sympa1
```

La règle de relais est retirée de l'application Mail, si elle pointe encore vers cette instance.

Si le module est déjà supprimé, ouvrez l'application Mail, page Addresses (Adresses), et
supprimez chaque adresse du domaine des listes dont la destination se termine par
`@sympa1.invalid` : les 6 adresses de Sympa et les 5 adresses de chaque liste.

## Dépannage

Commencez par la page État. Sa section **Santé de Sympa** signale ces problèmes :

| Avertissement | Que faire |
|---|---|
| L'interface web n'est pas publiée | L'instance a été clonée ou restaurée à côté de l'originale. Supprimez l'instance originale, puis enregistrez les Paramètres. |
| L'interface web ne répond pas | Consultez les journaux, puis redémarrez l'application. |
| Le serveur de messagerie n'existe plus | Restaurez l'application Mail, ou choisissez un autre serveur de messagerie si l'instance n'a aucune liste. |
| Smarthost non configuré | Configurez le smarthost du cluster. |
| Le courrier des listes n'arrive pas à Sympa | La règle de relais de l'instance est absente, désactivée ou pointe ailleurs. Ouvrez les Paramètres et enregistrez. |
| Des adresses email manquent | Ouvrez la page Listes et créez les adresses manquantes. |
| Le domaine utilisateur n'existe plus | Restaurez le domaine utilisateur, ou choisissez-en un autre dans les Paramètres. |
| Le courrier sortant est bloqué | Lisez la raison dans l'avertissement, puis vérifiez les réglages du smarthost du cluster. |

**Courrier entrant non vérifié** n'est qu'un avis : l'application Mail n'a pas fourni ses
adresses ou ses règles de relais. Vérifiez qu'elle fonctionne, puis rechargez la page.

**Certaines valeurs ne peuvent pas être lues** signifie qu'un service fonctionne mais ne fournit
pas ses données. Si Sympa vient de démarrer, rechargez la page. Sinon, consultez les journaux.

Lisez ensuite les journaux du module :

```sh
journalctl _UID=$(id -u sympa1)
```

Dans le pod, chaque service écrit dans le journal avec son nom comme identifiant, par exemple
`postfix-app` ou `sympa-app`.

Un message envoyé à une liste n'arrive pas aux abonnés. Vérifiez chaque étape du parcours, dans
cet ordre. La page État vérifie les deux premières.

1. Les adresses existent. La page Listes n'affiche aucune étiquette rouge **Manquantes** ni aucun
   bandeau **Des adresses de Sympa manquent**. Si l'application Mail rejette le message,
   l'expéditeur reçoit un rebond pour utilisateur inconnu.
2. La règle de relais existe. Les règles de relais de l'application Mail montrent une règle
   `recipient` pour `sympa1.invalid`. Un nouvel enregistrement des Paramètres la crée.

   ```sh
   api-cli run module/mail1/list-relay-rules
   ```

3. Le message a atteint le module :

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=postfix-app
   ```

4. Le courrier sortant n'est pas bloqué dans la file du module. Une file pleine signifie
   généralement que le smarthost du cluster est absent ou refuse l'authentification. La page État
   donne le nombre de messages en attente, ceux qui sont bloqués et la raison. Pour le détail de
   chaque message :

   ```sh
   runagent -m sympa1 podman exec postfix-app postqueue -p
   ```

5. Sympa a traité le message :

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=sympa-app
   ```

Un message retenu pour modération, ou refusé parce que l'expéditeur n'est pas abonné à une liste
privée, est un comportement normal de Sympa. Vérifiez la configuration de la liste dans
l'interface web de Sympa.

Un rebond envoyé à `sympa1-request` ou `sympa1-owner` est abandonné, avec une ligne
`sympa-deliver: bounce from <...> dropped` dans le journal `postfix-app`. Sinon, une adresse de
listmaster en rebond bouclerait sans fin. Vérifiez les adresses des listmasters.

Le module accepte les messages jusqu'à 100 Mo. L'application Mail peut avoir une limite plus
basse.

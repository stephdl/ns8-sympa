# ns8-sympa

[English](README.md) · **Français** · [Español](README.es.md) · [Italiano](README.it.md) · [Deutsch](README.de.md)

Le gestionnaire de listes de diffusion [Sympa](https://www.sympa.community/) pour
[NethServer 8](https://github.com/NethServer/ns8-core).
Créez des listes de discussion, des lettres d'information et des groupes de travail sur un
domaine de messagerie du cluster. Les membres s'abonnent par email ou sur le web, les
propriétaires gèrent leurs listes dans l'interface web de Sympa, et les utilisateurs d'un
domaine utilisateur NS8 se connectent avec leur propre compte.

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

Le module exécute Sympa à partir du paquet EPEL, avec PostgreSQL. Il
ne reçoit pas lui-même le courrier venant d'Internet. L'application Mail de NS8 reçoit le
courrier des listes et le transmet au module. Sympa envoie le courrier via le smarthost du
cluster.

Une instance gère les listes d'un domaine de messagerie, comme `mylist@example.org`. Pour des
listes sur un autre domaine, installez une autre instance. Deux instances ne peuvent pas
partager un domaine.

## Documentation

- [Guide de l'administrateur](docs/fr/admin-guide.md) : pour l'administrateur NS8. Prérequis,
  paramètres, adresses email, listes, connexion, sauvegarde et restauration, désinstallation,
  dépannage.
- [Guide de l'utilisateur](docs/fr/user-guide.md) : pour les propriétaires de listes et les
  abonnés. S'abonner, envoyer un message, modérer, gérer une liste sur le web, commandes par
  email.
- [Architecture](docs/fr/architecture.md) : parcours du courrier, conteneurs, données, événements
  et actions.
- [Manuel de Sympa](https://www.sympa.community/manual/) (en anglais) : le manuel du projet
  Sympa.

## Démarrage rapide

Le cluster a besoin d'une application Mail et du smarthost du cluster.

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

La commande renvoie le nom de l'instance, par exemple `sympa1`. Remplissez ensuite la page
Paramètres : nom d'hôte, domaine des listes, listmasters et serveur de messagerie. Ouvrez la
page Listes : créez les adresses de Sympa avec son bandeau, puis créez une liste.

L'interface web répond sur `https://<host>/sympa`.

## Limites connues

- Un seul domaine de messagerie par instance. Dès que la première liste existe, le domaine des
  listes et le serveur de messagerie ne peuvent plus changer.
- Les adresses email se trouvent dans l'application Mail. Seule la page Listes du module les
  crée et les retire, avec le jeton de l'administrateur connecté.
- La suppression du module ne retire pas ses adresses. Retirez-les d'abord depuis les
  Paramètres.
- Sans le smarthost du cluster, le courrier sortant reste en file d'attente.
- L'enregistrement des paramètres redémarre le pod : le courrier attend un moment dans la file
  de l'application Mail.
- Let's Encrypt est désactivé après une restauration ou un déplacement. Réactivez-le dans les
  Paramètres.

## Tests

Les tests unitaires du code Python et des règles de l'interface (lanceur de tests de Node)
s'exécutent dans des conteneurs, seul podman est donc nécessaire. Ils ne laissent aucun fichier
dans l'arborescence des sources. L'intégration continue exécute le même script avant de
construire l'image.

```sh
tests/unit/run.sh
```

Passez une version de Python, `3.11` ou `3.13`, ou `ui` pour le test Node, afin d'en exécuter un
seul.

Les tests Robot Framework de [tests/](tests/) installent un domaine utilisateur OpenLDAP et une
application Mail, puis configurent Sympa, créent une liste et s'y abonnent par email. Ils
vérifient la distribution d'une liste vers une boîte aux lettres, un rebond qui ne doit pas
boucler, une adresse non déclarée qui est rejetée, la connexion LDAP sur l'interface web, les
événements `smarthost-changed` et `user-domain-changed`, la reconfiguration et les saisies non
valides. Le test modifie le smarthost du cluster et le restaure à la fin.

Dans le scénario `update`, la suite installe la version publiée de la forge stephdl,
`https://forge.de-labrusse.fr/ns8/updates/`, l'ajoute au cluster, puis met à jour vers l'image
testée. L'intégration continue exécute `install` et `update`.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/sympa:latest
```

`test-module.sh` ne passe aucun scénario : il exécute `install`. Pour exécuter `update`, ou pour
réutiliser une application Mail avec `MAIL_MODULE`, ajoutez `-v SCENARIO:update` ou
`-v MAIL_MODULE:mail1` à la commande `robot` du script.

## Traductions

L'interface est traduite en anglais, français, italien, allemand, espagnol, portugais,
portugais du Brésil et basque, dans `ui/public/i18n/<lang>/translation.json`. Ce README et les
pages de `docs/` sont traduits en français, espagnol, italien et allemand, dans
`README.<lang>.md` et `docs/<lang>/`.

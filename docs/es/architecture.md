# Arquitectura

[English](../architecture.md) · [Français](../fr/architecture.md) · **Español** · [Italiano](../it/architecture.md) · [Deutsch](../de/architecture.md)

Cómo funciona ns8-sympa por dentro. Para el uso diario del módulo, vea la
[guía de administración](admin-guide.md).

## Flujo del correo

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

El Postfix del módulo acepta correo solo para el dominio de entrada, así que no se puede usar
como relé abierto. Sin smarthost, el correo saliente espera en su cola con
`4.3.2 smarthost is not configured`. Nunca envía correo directamente.

Cada instancia tiene un dominio de entrada, `<module_id>.invalid`, guardado en `INBOUND_DOMAIN`.
El dominio de nivel superior `.invalid` nunca se resuelve, así que este correo no puede salir del
clúster por error. Las direcciones de Sympa toman de él su prefijo, así que sobreviven a una
restauración y a un traslado.

### Regla de reenvío

En cada configuración, el módulo crea una regla de reenvío `recipient` en la aplicación Mail
elegida: `<INBOUND_DOMAIN>` va al Postfix del módulo, publicado en la dirección VPN del nodo y en
el segundo puerto TCP asignado por el núcleo. Cuando la regla ya existe, por ejemplo después de
una restauración o un traslado, el módulo la actualiza con `alter-relay-rule`. Cuando cambia el
servidor de correo, la regla se quita del anterior. Cuando se elimina la instancia, la regla se
quita solo si todavía apunta a esta instancia. El rol `mailadm` cambia las reglas de reenvío y
lee las direcciones. No puede crearlas ni quitarlas.

### Entrega a Sympa

Postfix pasa cada mensaje a `sympa-deliver`, que convierte `<local>@<INBOUND_DOMAIN>` al dominio
de las listas:

| Parte local | Va a |
| --- | --- |
| `sympa1-bounce`, `sympa1-abuse-feedback-report` | cola de rebotes |
| `sympa1`, `sympa1-listmaster` | cola de Sympa |
| `sympa1-request`, `sympa1-owner` | listmaster, rebotes descartados |
| `<list>-owner` | cola de rebotes de la lista |
| cualquier otra | cola de Sympa |

Un rebote enviado a `sympa1-request` o `sympa1-owner` se descarta: una dirección de listmaster
que rebota provocaría un bucle sin fin. Las direcciones de rebote VERP como
`sympa1-bounce+...@example.org` funcionan con la única dirección de rebote: la aplicación Mail
conserva la extensión `+` al reenviar.

## Web

```mermaid
flowchart LR
    B[Browser] -- "https://host/sympa" --> T["Traefik :443"]
    T -- "127.0.0.1:TCP_PORT" --> N["wwsympa-app<br/>nginx :8080"]
    N -- "FastCGI 127.0.0.1:9000" --> W["wwsympa.fcgi<br/>3 workers"]
    W -- "accountprovider = 10.0.2.2" --> L["LDAP proxy of the node"]
```

Traefik siempre redirige HTTP a HTTPS, porque las cookies de wwsympa solo son seguras sobre
HTTPS. El inicio de sesión prueba primero LDAP, con `uid` en OpenLDAP o `sAMAccountName` en
Active Directory, o con el atributo `mail`, y después las cuentas de Sympa.

## Contenedores

El pod rootless `sympa` usa slirp4netns con `allow_host_loopback`. El loopback del nodo es
`10.0.2.2` dentro del pod: el nombre `accountprovider` apunta a él, y también se llega por ahí a
un smarthost en `127.0.0.1` del nodo.

| Servicio | Imagen | Función |
| --- | --- | --- |
| `postgresql-app.service` | `docker.io/postgres`, 18 | base de datos `sympa` |
| `sympa-app.service` | `ghcr.io/stephdl/sympa-app` | `sympa_msg`, `bulk`, `bounced`, `archived`, `task_manager` |
| `postfix-app.service` | `ghcr.io/stephdl/sympa-app` | SMTP entrante desde la aplicación Mail, reenvío al smarthost |
| `wwsympa-app.service` | `ghcr.io/stephdl/sympa-app` | nginx y el backend FastCGI wwsympa |

`sympa-app` se construye en este repositorio a partir de Rocky Linux con los paquetes `sympa` y
`sympa-nginx` de EPEL. Renovate sigue la versión de EPEL. Los tres contenedores de Sympa generan
su configuración a partir de variables de entorno en cada arranque. El contenedor `sympa-app`
crea o actualiza el esquema de la base de datos al arrancar. Si un demonio de Sympa termina, el
contenedor se detiene y systemd lo reinicia.

`sympa.service` crea el pod y antes ejecuta `bin/sympa-config`. `sympa-config` escribe:

- `state/sympa.env`: dominio, listmasters, URL web, dominio de entrada, prefijo del robot,
  idioma,
- `state/secrets/ldap.env`: conexión al dominio de usuarios, modo 0600,
- `state/secrets/smarthost.env`: configuración del smarthost, modo 0600.

Cuando no se puede leer el dominio de usuarios o el smarthost, conserva el archivo anterior, así
que el pod arranca igualmente. `create-module` genera la contraseña de la base de datos y el
secreto de las cookies de Sympa en `state/secrets/`. Ningún secreto se guarda en el entorno del
módulo.

Sympa se ejecuta con `dmarc_protection.mode dmarc_reject` y Postfix acepta mensajes de hasta
100 MB.

### Volúmenes

| Volumen | Contiene | Copia de seguridad |
| --- | --- | --- |
| `sympa-etc` | `/etc/sympa`, configuración generada y plantillas de listas | sí |
| `sympa-data` | `/var/lib/sympa`, configuraciones de las listas y archivos web, puede ir en un disco adicional | sí |
| `sympa-spool` | `/var/spool/sympa` | sí |
| `postfix-queue` | la cola del Postfix del módulo | no |
| `postgres-data` | la base de datos | mediante un volcado |

## Copia de seguridad y restauración

```mermaid
flowchart LR
    DB[("postgres-data")] -- "module-dump-state<br/>pg_dump" --> F["state/sympa.pg_dump"]
    F --> R[("Restic backup")]
    V["sympa-etc, sympa-data,<br/>sympa-spool"] --> R
    S["secrets: postgres.env,<br/>sympa.env"] --> R
    R -- "restore-module" --> T["temporary PostgreSQL,<br/>no network, pg_restore"]
    T --> C["configure-module<br/>Let's Encrypt off"]
```

`restore-module` copia la configuración y conserva el dominio de entrada. Si otra instancia lo
usa, la instancia restaurada toma `<module_id>.invalid`, o `<module_id>-<uuid>.invalid`. Carga el volcado en un
contenedor PostgreSQL temporal sin red. Después ejecuta `configure-module`, o arranca el pod sin
ruta ni regla de reenvío cuando la configuración no puede funcionar en este clúster.

`clone-module` sin `replace` da a la copia su propio dominio de entrada y la reinicia, sin ruta
ni regla de reenvío. Con `replace`, un traslado, recupera el dominio de entrada del origen y
ejecuta `configure-module`.

## Eventos y actualización

- `smarthost-changed`: reinicia el pod, para que Postfix lea la nueva configuración.
- `user-domain-changed`: reinicia el pod cuando cambia el dominio de usuarios configurado.
- `update-module.d/20restart`: reinicia el pod con las nuevas imágenes. Sympa actualiza su
  esquema al arrancar.

## Acciones

| Acción | Qué hace |
| --- | --- |
| `create-module` | contraseña de la base de datos y secreto de las cookies |
| `configure-module` | valida, define el entorno y la ruta, reinicia el pod, espera el saludo SMTP, define la regla de reenvío |
| `get-configuration` | configuración, servidores de correo, dominios de usuarios, estado del smarthost, dominios en uso, número de listas |
| `get-health` | solo lectura: host, ruta, smarthost, servidor de correo, dominio de usuarios, respuesta web, recuentos de listas y suscripciones, cola de correo. Ninguna dirección, ningún nombre de lista |
| `get-mail-link` | solo lectura: estado de la regla de reenvío y número de direcciones de correo que faltan. Ninguna dirección, ningún nombre de lista |
| `list-lists` | listas, tipos de lista, direcciones de Sympa y sufijos de lista |
| `create-list`, `destroy-list` | crear una lista a partir de una plantilla, purgar una lista |
| `clone-module`, `restore-module` | copiar y restaurar |
| `destroy-module` | quita la regla de reenvío, deja las direcciones |

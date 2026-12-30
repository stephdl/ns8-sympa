# Guía de administración

[English](../admin-guide.md) · [Français](../fr/admin-guide.md) · **Español** · [Italiano](../it/admin-guide.md) · [Deutsch](../de/admin-guide.md)

Esta guía es para el administrador de NS8 que gestiona el módulo. Los propietarios de listas y
los suscriptores tienen su propia [guía de usuario](user-guide.md). El funcionamiento interno del
módulo se explica en [arquitectura](architecture.md).

Los ejemplos usan la instancia `sympa1`, el servidor de correo `mail1` y el dominio de las listas
`example.org`.

## Requisitos

- Una instancia de la aplicación Mail en el clúster. Puede ejecutarse en otro nodo.
- El smarthost del clúster, definido en Configuración > Notificaciones de correo electrónico
  del clúster. Sin él, el correo saliente se queda en la cola del módulo.
- Opcional: un dominio de usuarios, OpenLDAP o Active Directory, para el inicio de sesión web.

## Instalación

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `sympa1`. El volumen
`sympa-data` puede ir en un disco adicional durante la instalación. Contiene las configuraciones
de las listas y los archivos web.

## Páginas del módulo

**Estado** muestra la salud de Sympa, enumera los servicios con fallos o detenidos y muestra las
imágenes y los volúmenes. La sección **Estado de salud de Sympa** aparece después de la primera
configuración. Muestra un aviso por cada problema encontrado y después tres tarjetas:
**Listas de correo**, con el número de listas y suscripciones, **Correo entrante**, que está
listo o indica qué falta, y **Correo saliente**, que está listo, no tiene smarthost o indica el
número de mensajes en espera.

**Configuración** tiene cuatro secciones: **Acceso web**, con el nombre de host y Let's Encrypt,
**Correo de las listas**, con el servidor de correo y el dominio de las listas,
**Administradores e inicio de sesión**, con los listmasters y el dominio de usuarios, y
**General**, con el idioma. Cada aviso se muestra junto a su campo. Un solo botón
**Guardar ajustes** guarda las cuatro secciones. Debajo del formulario, la sección
**Antes de quitar la instancia** quita las direcciones de correo.

**Listas** muestra las listas, las crea y las destruye, y gestiona sus direcciones de correo.

## Configuración

La página Configuración tiene cuatro secciones y un botón **Guardar ajustes**. Rellénela, o
ejecute `configure-module`:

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

Lea la configuración con `api-cli run module/sympa1/get-configuration`. Su campo `mail_servers`
da el UUID de cada aplicación Mail.

### Campos

`host`, `list_domain`, `listmasters` y `mail_server` son obligatorios.

- `host`: nombre de host de la interfaz web, con al menos un punto. Sympa responde en
  `https://<host>/sympa`. HTTP siempre se redirige a HTTPS.
- `lets_encrypt`: solicitar un certificado Let's Encrypt para `host`. Si se omite, se mantiene el
  valor actual.
- `list_domain`: dominio de correo de las listas, como `mylist@example.org`. Debe ser un dominio
  de la aplicación Mail. Puede ser un dominio que ya tenga buzones. No puede ser el dominio LDAP
  interno del servidor de correo ni uno de sus subdominios. No lo puede usar otra instancia de
  Sympa: Sympa usa un robot por dominio. La página Configuración marca los dominios ya usados.
- `listmasters`: direcciones de correo de los administradores de Sympa, al menos una.
- `mail_server`: UUID de la instancia de la aplicación Mail.
- `user_domain`: dominio de usuarios para el inicio de sesión web. Vacío desactiva el inicio de
  sesión LDAP. Las cuentas de Sympa siguen funcionando.
- `default_lang`: idioma predeterminado de Sympa, como `en-US` o `fr`. Si se omite, se mantiene
  el valor actual, `en-US` por defecto.

Guardar la configuración reinicia el pod. Durante unos segundos, la aplicación Mail mantiene el
correo de las listas en su cola y reintenta.

### Errores de validación

| Error | Significado |
| --- | --- |
| `host_format`, `host_pattern` | `host` no es un nombre de host completo, por ejemplo no tiene punto |
| `domain_already_used_in_traefik` | otra aplicación usa `host` |
| `newcert_acme_error` | Let's Encrypt no puede dar un certificado para `host` |
| `mail_server_not_found` | no hay ninguna aplicación Mail con este UUID |
| `list_domain_not_in_mail_server` | la aplicación Mail no tiene ese dominio |
| `list_domain_is_mail_internal_domain` | el dominio es el dominio LDAP interno del servidor de correo, o está dentro de él |
| `list_domain_used_by_another_instance` | otra instancia de Sympa sirve este dominio |
| `list_domain_locked`, `mail_server_locked` | la instancia tiene listas |
| `user_domain_not_found` | el dominio de usuarios no existe |

Cuando la instancia tiene listas, el dominio de las listas y el servidor de correo no pueden
cambiar. Sympa guarda las listas y sus suscriptores bajo el dominio de las listas: con otro
dominio desaparecerían. Para servir otro dominio, instale otra instancia.

## Direcciones de correo

```mermaid
flowchart LR
    A["mylist@example.org<br/>address in the Mail application"] -- "forwards to" --> B["mylist@sympa1.invalid"]
    B -- "relay rule sympa1.invalid" --> C["Postfix of sympa1"]
    C --> D["Sympa<br/>mylist@example.org"]
```

La aplicación Mail rechaza durante la sesión SMTP un mensaje dirigido a una dirección
desconocida. Por eso cada dirección de Sympa debe existir en la aplicación Mail. Cada una es una
dirección del dominio de las listas con un destino externo: el mismo nombre en el dominio de
entrada de la instancia, por ejemplo `mylist@sympa1.invalid`. La regla de reenvío de la
instancia lleva entonces el correo al módulo.

Una instancia necesita 6 direcciones para el propio Sympa, más 5 por lista. Con 3 listas, son 21
direcciones. Las direcciones de Sympa empiezan por el nombre de la instancia, así que nunca
chocan con un usuario:

| Dirección | Función |
| --- | --- |
| `sympa1@example.org` | comandos por correo, como `subscribe` o `help` |
| `sympa1-request@example.org` | va a los listmasters |
| `sympa1-owner@example.org` | va a los listmasters |
| `sympa1-listmaster@example.org` | va a los listmasters |
| `sympa1-bounce@example.org` | rebotes, con VERP |
| `sympa1-abuse-feedback-report@example.org` | denuncias de abuso, tratadas como rebotes |

Cada lista, por ejemplo `mylist`, tiene 5 direcciones:

| Dirección | Función |
| --- | --- |
| `mylist@example.org` | envíos a la lista |
| `mylist-request@example.org` | los propietarios de la lista |
| `mylist-editor@example.org` | los moderadores de la lista |
| `mylist-unsubscribe@example.org` | baja por correo |
| `mylist-owner@example.org` | rebotes de la lista |

### La página Listas las gestiona

El módulo puede leer las direcciones de la aplicación Mail, pero no puede crearlas ni quitarlas:
su rol `mailadm` no lo permite. La página Listas lo hace con el token del administrador que ha
iniciado sesión, que necesita permiso para ejecutar `add-address` y `remove-address` en el
servidor de correo.

- Cuando faltan las direcciones de Sympa, un banner las muestra con un botón
  **Crear direcciones de Sympa**. Haga esto una vez, después de guardar por primera vez la
  Configuración.
- Crear una lista crea primero sus 5 direcciones, o ninguna si se rechaza una. La página
  comprueba que ningún usuario, grupo u otra dirección tenga el mismo nombre. Si después Sympa no
  consigue crear la lista, las direcciones se quitan otra vez.
- Destruir una lista quita sus direcciones.
- Cuando faltan las direcciones de una lista, la lista muestra una etiqueta roja **Faltan** y un
  botón **Crear direcciones**. Úselo, por ejemplo, después de que alguien las haya quitado en la
  aplicación Mail.
- Las direcciones que reenvían a la instancia pero no corresponden a ninguna lista se muestran
  con un botón **Quitar direcciones sin uso**. Esto ocurre cuando una lista se cierra en la
  interfaz web de Sympa.
- Cuando el servidor de correo o el dominio de las listas cambian en Configuración, la página
  mueve las direcciones de Sympa después de guardar. Esto solo es posible antes de la primera
  lista. Si el traslado falla, la sección **Correo de las listas** muestra
  **Direcciones de correo no movidas**. Cree las direcciones que faltan desde la página Listas.
  Las direcciones antiguas permanecen en la aplicación Mail: quítelas allí.
  **Antes de quitar la instancia** también las encuentra, salvo que haya cambiado el servidor de
  correo.

La página quita solo las direcciones que reenvían a esta instancia.

Fuera de la página Listas nada es automático. `create-list` y `destroy-list` ejecutados con
`api-cli` no tocan las direcciones. Una lista creada o cerrada en la interfaz web de Sympa no
obtiene direcciones, o las conserva: use los botones de la página Listas.

## Listas

La página Listas muestra las listas de la instancia con su asunto, estado, número de
suscriptores y el estado de sus direcciones de correo.

**Crear lista** pide:

- el nombre: letras minúsculas, dígitos, punto, guion y guion bajo, hasta 50 caracteres. Se
  rechazan los nombres de las direcciones de Sympa y los nombres que terminan con un sufijo de
  lista, como `-owner`.
- el asunto.
- el tipo, una plantilla de lista de Sympa. Vea la [guía de usuario](user-guide.md#tipos-de-lista).
- los propietarios, al menos una dirección.
- una descripción opcional.

**Destruir lista** purga la lista, sus suscriptores y sus archivos. La página pide escribir el
nombre de la lista.

```sh
api-cli run module/sympa1/list-lists
api-cli run module/sympa1/create-list --data '{"name": "mylist", "subject": "My list", "type": "discussion_list", "owners": ["owner@example.org"]}'
api-cli run module/sympa1/destroy-list --data '{"name": "mylist"}'
```

Los suscriptores, la moderación, los archivos y los demás ajustes de la lista se gestionan en la
interfaz web de Sympa, por los propietarios o los listmasters.

## Interfaz web e inicio de sesión

Con un dominio de usuarios, los usuarios inician sesión con su nombre de usuario o su dirección
de correo y su contraseña del dominio. Sympa los identifica por el atributo LDAP `mail`: un
usuario sin `mail` no puede iniciar sesión. Los usuarios ocultos del dominio de usuarios quedan
excluidos. Las demás personas, por ejemplo los suscriptores externos, usan una cuenta de Sympa
con contraseña.

### Primer inicio de sesión de un listmaster

Un listmaster es una dirección del ajuste `listmasters`. Sympa da los permisos de administrador a
quien inicie sesión con esa dirección.

- Con un dominio de usuarios, la dirección del listmaster debe ser el atributo `mail` de un
  usuario del dominio. Inicie sesión con el nombre de usuario y la contraseña de ese usuario.
- Sin dominio de usuarios, o para una dirección fuera de él, haga clic en **¿Primer acceso?** o
  **¿Has perdido la contraseña?** en la página de inicio de sesión e introduzca la dirección.
  Sympa envía un enlace por correo para definir la contraseña, así que antes debe funcionar el
  smarthost.

Cuando el dominio de usuarios no existe, el módulo arranca con el inicio de sesión LDAP
desactivado y registra un aviso. Cuando no se puede leer el dominio de usuarios o el smarthost,
por ejemplo durante el arranque del sistema, el pod arranca con la configuración anterior.

## Copia de seguridad, restauración, clonación y traslado

La copia de seguridad contiene un volcado de la base de datos, la contraseña de la base de datos,
el secreto de las cookies de Sympa y los volúmenes `sympa-etc`, `sympa-data` y `sympa-spool`.

**Restauración.** Vuelve la base de datos y después se ejecuta `configure-module` con la
configuración guardada. Se conserva el dominio de entrada, así que las direcciones de la
aplicación Mail siguen siendo válidas. La regla de reenvío existente se actualiza con la
nueva dirección y el nuevo puerto del nodo. Let's Encrypt se desactiva: actívelo otra vez en
Configuración. Un dominio de usuarios que falta en el clúster se descarta con un aviso. Si otra
instancia del clúster ya usa el dominio de entrada, la instancia restaurada toma uno nuevo con un
aviso, y sus direcciones deben crearse otra vez desde la página Listas.

La instancia restaurada arranca sin ruta web y sin regla de reenvío, con un aviso, cuando:

- otra aplicación usa el nombre de host,
- el servidor de correo de la copia no existe en el clúster, o le falta el dominio de las listas,
- otra instancia de Sympa ya usa el dominio de las listas.

Termine de configurar la instancia en la página Configuración.

**Clonación.** La copia recibe su propio dominio de entrada y puerto, sin ruta web ni regla de
reenvío. El origen sigue funcionando.

**Traslado.** La nueva instancia asume la ruta web, el dominio de entrada y la regla de reenvío
del origen. Let's Encrypt se desactiva, porque el nuevo nodo puede no responder todavía en los
puertos 80 y 443.

Una copia, hecha mediante una clonación o una restauración junto a la instancia original,
conserva el nombre de host y el dominio de las listas del original. Solo funciona cuando el
original ha desaparecido:

1. En la instancia original, abra Configuración. Al final de la página, después de la barra de
   guardado, haga clic en **Quitar todas las direcciones**.
2. Elimine la instancia original.
3. En la copia, abra Configuración y guarde.
4. En la copia, abra la página Listas y cree las direcciones que faltan.

## Desinstalación

> **Aviso**
> Eliminar el módulo no quita sus direcciones de la aplicación Mail. Quítelas antes, o tendrá que
> quitarlas a mano.

1. Abra la Configuración de la instancia. Al final de la página, después de la barra de
   guardado, busque la sección **Antes de quitar la instancia** y haga clic en
   **Quitar todas las direcciones**.
2. Elimine el módulo:

```sh
remove-module --no-preserve sympa1
```

La regla de reenvío se quita de la aplicación Mail, si todavía apunta a esta instancia.

Si el módulo ya está eliminado, abra la aplicación Mail, página de direcciones, y borre cada
dirección del dominio de las listas cuyo destino termine en `@sympa1.invalid`: las 6 direcciones
de Sympa y las 5 direcciones de cada lista.

## Solución de problemas

Empiece por la página Estado. Su sección **Estado de salud de Sympa** avisa de estos problemas:

| Aviso | Qué hacer |
|---|---|
| La interfaz web no está publicada | La instancia se clonó o restauró junto a la original. Elimine la instancia original y después guarde la Configuración. |
| La interfaz web no responde | Revise los registros y después reinicie la aplicación. |
| El servidor de correo ya no existe | Restaure la aplicación Mail, o elija otro servidor de correo si la instancia no tiene ninguna lista. |
| Smarthost no configurado | Configure el smarthost del clúster. |
| El correo de las listas no llega a Sympa | La regla de reenvío de la instancia falta, está desactivada o apunta a otro sitio. Abra Configuración y guarde. |
| Faltan direcciones de correo | Abra la página Listas y cree las direcciones que faltan. |
| El dominio de usuarios ya no existe | Restaure el dominio de usuarios, o elija otro en Configuración. |
| El correo saliente está atascado | Lea el motivo en el aviso y después compruebe la configuración del smarthost del clúster. |

**Correo entrante no comprobado** es un mensaje informativo: la aplicación Mail no ha dado sus
direcciones o sus reglas de reenvío. Compruebe que está en ejecución y recargue la página.

**No se pueden leer algunos valores** significa que un servicio está en ejecución pero no da sus
datos. Si Sympa acaba de arrancar, recargue la página. De lo contrario, revise los registros.

Después lea los registros del módulo:

```sh
journalctl _UID=$(id -u sympa1)
```

Dentro del pod, cada servicio escribe en el journal con su nombre como identificador, por ejemplo
`postfix-app` o `sympa-app`.

Un mensaje enviado a una lista no llega a los suscriptores. Compruebe cada paso del recorrido, en
este orden. La página Estado comprueba los dos primeros.

1. Las direcciones existen. La página Listas no muestra ninguna etiqueta roja **Faltan** ni
   ningún banner **Faltan direcciones de Sympa**. Si la aplicación Mail rechaza el mensaje, el
   remitente recibe un rebote por usuario desconocido.
2. La regla de reenvío existe. Las reglas de reenvío de la aplicación Mail muestran una regla
   `recipient` para `sympa1.invalid`. Guardar de nuevo la Configuración la crea.

   ```sh
   api-cli run module/mail1/list-relay-rules
   ```

3. El mensaje llegó al módulo:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=postfix-app
   ```

4. El correo saliente no está atascado en la cola del módulo. Una cola llena suele significar que
   falta el smarthost del clúster o que este rechaza el inicio de sesión. La página Estado da el
   número de mensajes en espera, los atascados y el motivo. Para ver el detalle de cada mensaje:

   ```sh
   runagent -m sympa1 podman exec postfix-app postqueue -p
   ```

5. Sympa procesó el mensaje:

   ```sh
   journalctl _UID=$(id -u sympa1) SYSLOG_IDENTIFIER=sympa-app
   ```

Un mensaje retenido para moderación, o rechazado porque el remitente no es suscriptor de una
lista privada, es un comportamiento normal de Sympa. Compruebe los ajustes de la lista en la
interfaz web de Sympa.

Un rebote enviado a `sympa1-request` o `sympa1-owner` se descarta, con una línea
`sympa-deliver: bounce from <...> dropped` en el registro de `postfix-app`. De lo contrario, una
dirección de listmaster que rebota provocaría un bucle sin fin. Compruebe las direcciones de los
listmasters.

El módulo acepta mensajes de hasta 100 MB. La aplicación Mail puede tener un límite menor.

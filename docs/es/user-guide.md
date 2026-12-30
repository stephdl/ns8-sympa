# Guía de usuario

[English](../user-guide.md) · [Français](../fr/user-guide.md) · **Español** · [Italiano](../it/user-guide.md) · [Deutsch](../de/user-guide.md)

Esta guía es para las personas que usan las listas de correo: los suscriptores, y los
propietarios y moderadores que gestionan una lista. Su administrador le da la dirección de la
interfaz web, como `https://sympa.example.org/sympa`, y la dirección para los comandos por
correo, como `sympa1@example.org`.

Los ejemplos usan la lista `mylist@example.org`.

## Roles

```mermaid
flowchart LR
    SUB["Subscriber<br/>receives and posts"]
    MOD["Moderator<br/>accepts or rejects posts"]
    OWN["Owner<br/>manages members and settings"]
    LM["Listmaster<br/>creates lists, all rights"]
    SUB --- MOD --- OWN --- LM
```

Un **suscriptor** recibe los mensajes de la lista y, según la lista, puede enviar mensajes. Un
**moderador** acepta o rechaza los mensajes retenidos para moderación. Un **propietario**
gestiona los miembros y los ajustes de la lista. Un **listmaster** administra todo el servidor
Sympa.

## Iniciar sesión en la interfaz web

Abra la dirección que le dio su administrador y después **Acceder**.

Si tiene una cuenta en el dominio de la empresa, inicie sesión con su nombre de usuario o su
dirección de correo y su contraseña habitual. Sympa le conoce por la dirección de correo de su
cuenta.

Si no tiene cuenta de la empresa, haga clic en **¿Primer acceso?** e introduzca su dirección de
correo. Sympa le envía un enlace para elegir una contraseña. Más adelante use
**¿Has perdido la contraseña?** de la misma forma.

## Suscribirse y darse de baja

En la web, abra la lista y después **Suscribir** o **Dar de baja**. **Mis listas** muestra las
listas a las que está suscrito.

Por correo, envíe un mensaje a `sympa1@example.org`. El asunto puede estar vacío. Escriba el
comando en el cuerpo:

```text
SUBSCRIBE mylist John Smith
```

```text
UNSUBSCRIBE mylist
```

También puede enviar cualquier mensaje a `mylist-unsubscribe@example.org` para salir de la
lista.

Sympa puede responder con una petición de confirmación. Respóndala, o siga su enlace, para
terminar. En algunas listas el propietario debe aprobar antes su petición.

## Enviar un mensaje a una lista

Envíe su mensaje a `mylist@example.org`. Según la lista:

- llega enseguida a todos los suscriptores,
- espera a un moderador, y Sympa se lo dice,
- se rechaza, por ejemplo cuando solo los suscriptores pueden enviar y usted no lo es, o cuando
  escribe desde una dirección distinta de la que usó para suscribirse.

Cuando su dominio de correo pide a los receptores que rechacen los mensajes que no ha enviado él
mismo, una política DMARC `p=reject`, Sympa envía su mensaje con la lista como remitente y su
nombre en él. Es normal: de otro modo los receptores lo rechazarían.

## Comandos por correo

Envíelos a `sympa1@example.org`, uno por línea en el cuerpo del mensaje. Estos son los comandos
de Sympa:

| Comando | Qué hace |
| --- | --- |
| `HELP` | envía la lista de comandos |
| `LISTS` | enumera las listas de correo del servidor |
| `INFO mylist` | describe una lista |
| `WHICH` | enumera sus suscripciones |
| `SUBSCRIBE mylist First Last` | le suscribe |
| `UNSUBSCRIBE mylist` | le da de baja |
| `UNSUBSCRIBE * your@address` | le da de baja de todas las listas |
| `SET mylist DIGEST` | un resumen en lugar de cada mensaje |
| `SET mylist NOMAIL` | detiene los mensajes, usted sigue suscrito |
| `SET mylist MAIL` | vuelve a recibir cada mensaje |
| `REVIEW mylist` | enumera los suscriptores, si la lista lo permite |
| `LAST mylist` | envía el último mensaje de la lista |
| `INDEX mylist` | enumera los archivos del historial |
| `GET mylist <file>` | envía un archivo del historial |

Los propietarios y moderadores tienen además:

| Comando | Qué hace |
| --- | --- |
| `ADD mylist user@example.com First Last` | añade un suscriptor |
| `DEL mylist user@example.com` | elimina un suscriptor |
| `MODINDEX mylist` | enumera los mensajes pendientes de moderación |
| `DISTRIBUTE mylist <key>` | acepta un mensaje retenido |
| `REJECT mylist <key>` | rechaza un mensaje retenido |

## Moderar una lista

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

Cuando un mensaje necesita moderación, Sympa lo envía por correo a los moderadores. Acéptelo o
rechácelo con los enlaces de ese correo, respondiendo con el comando `DISTRIBUTE` o `REJECT` que
indica, o en la web en el menú **Moderar** de la lista.

## Gestionar una lista en la web

Los propietarios abren la lista y después **Admin**. Desde ahí gestionan los suscriptores, los
añaden o eliminan uno a uno o en bloque, y editan los ajustes de la lista, las plantillas de
mensajes y los archivos.

Los listmasters crean las listas desde la página Listas del módulo NS8. Una lista creada solo en
la interfaz web de Sympa no tiene dirección de correo y no recibe correo: pregunte a su
administrador de NS8.

## Tipos de lista

Una lista parte de un tipo elegido al crearla. El propietario puede cambiar cada ajuste más
tarde. Estos son los tipos de Sympa:

| Tipo | En pocas palabras |
| --- | --- |
| Lista de discusión | archivos públicos, solo los suscriptores envían |
| Boletín | público y moderado, direcciones de los suscriptores ocultas |
| Boletín HTML | como Boletín, enviado como HTML |
| Línea de ayuda | todos pueden enviar, archivos privados, suscripción controlada |
| Grupo de trabajo privado | solo los suscriptores envían, archivos privados, suscripción controlada |
| Confidencial | solo el propietario añade miembros, archivos privados, lista visible solo para los miembros |
| Foro web público | lectura por correo o en los archivos web |

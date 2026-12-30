# ns8-sympa

[English](README.md) · [Français](README.fr.md) · **Español** · [Italiano](README.it.md) · [Deutsch](README.de.md)

Gestor de listas de correo [Sympa](https://www.sympa.community/) para
[NethServer 8](https://github.com/NethServer/ns8-core).
Cree listas de discusión, boletines y grupos de trabajo en un dominio de correo del clúster. Los
miembros se suscriben por correo o en la web, los propietarios gestionan sus listas en la
interfaz web de Sympa, y los usuarios de un dominio de usuarios de NS8 inician sesión con su
propia cuenta.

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

El módulo ejecuta Sympa del paquete de EPEL, con PostgreSQL. No recibe correo de Internet por sí
mismo. La aplicación Mail de NS8 recibe el correo de las listas y lo reenvía al módulo. Sympa
envía el correo a través del smarthost del clúster.

Una instancia sirve las listas de un dominio de correo, como `mylist@example.org`. Para tener
listas en otro dominio, instale otra instancia. Dos instancias no pueden compartir un dominio.

## Documentación

- [Guía de administración](docs/es/admin-guide.md): para el administrador de NS8. Requisitos,
  configuración, direcciones de correo, listas, inicio de sesión, copia de seguridad y
  restauración, desinstalación, solución de problemas.
- [Guía de usuario](docs/es/user-guide.md): para propietarios de listas y suscriptores.
  Suscribirse, enviar mensajes, moderar, gestionar una lista en la web, comandos por correo.
- [Arquitectura](docs/es/architecture.md): flujo del correo, contenedores, datos, eventos y
  acciones.
- [Manual de Sympa](https://www.sympa.community/manual/): el manual del proyecto Sympa.

## Inicio rápido

El clúster necesita una aplicación Mail y el smarthost del clúster.

```sh
add-module ghcr.io/stephdl/sympa:latest 1
```

La salida del comando devuelve el nombre de la instancia, por ejemplo `sympa1`. Después rellene
la página Configuración: nombre de host, dominio de las listas, listmasters y servidor de correo.
Abra la página Listas: cree las direcciones de Sympa con su banner y después cree una lista.

La interfaz web responde en `https://<host>/sympa`.

## Limitaciones conocidas

- Un dominio de correo por instancia. Cuando existe la primera lista, el dominio de las listas y
  el servidor de correo no pueden cambiar.
- Las direcciones de correo están en la aplicación Mail. Solo la página Listas del módulo las
  crea y las quita, con el token del administrador que ha iniciado sesión.
- Eliminar el módulo no elimina sus direcciones. Quítelas antes desde Configuración.
- Sin el smarthost del clúster, el correo saliente se queda en la cola.
- Guardar la configuración reinicia el pod: el correo espera un momento en la cola de la
  aplicación Mail.
- Let's Encrypt se desactiva después de una restauración o un traslado. Actívelo otra vez en
  Configuración.

## Pruebas

Las pruebas unitarias del código Python y de las reglas de la interfaz (ejecutor de pruebas de
Node) se ejecutan en contenedores, así que solo hace falta podman. No dejan ningún archivo en el
árbol de código fuente. La CI ejecuta el mismo script antes de construir la imagen.

```sh
tests/unit/run.sh
```

Pase una versión de Python, `3.11` o `3.13`, o `ui` para la prueba de Node, para ejecutar solo
una.

Las pruebas de Robot Framework de [tests/](tests/) instalan un dominio de usuarios OpenLDAP y
una aplicación Mail, después configuran Sympa, crean una lista y se suscriben a ella por correo.
Comprueban la entrega de la lista a un buzón, un rebote que no debe entrar en bucle, una
dirección no declarada que se rechaza, el inicio de sesión LDAP en la interfaz web, los eventos
`smarthost-changed` y `user-domain-changed`, la reconfiguración y las entradas no válidas. La
prueba cambia el smarthost del clúster y lo restaura al final.

En el escenario `update`, la batería de pruebas instala la versión publicada en el repositorio de
software de stephdl, `https://forge.de-labrusse.fr/ns8/updates/`, lo añade al clúster y actualiza
a la imagen que se prueba. La CI ejecuta `install` y `update`.

```sh
./test-module.sh <leader address> ghcr.io/stephdl/sympa:latest
```

`test-module.sh` no pasa ningún escenario: ejecuta `install`. Para ejecutar `update`, o para
reutilizar una aplicación Mail con `MAIL_MODULE`, añada `-v SCENARIO:update` o
`-v MAIL_MODULE:mail1` al comando `robot` del script.

## Traducciones

La interfaz está traducida al inglés, francés, italiano, alemán, español, portugués, portugués
de Brasil y euskera, en `ui/public/i18n/<lang>/translation.json`. Este README y las páginas
de `docs/` están traducidos al francés, español, italiano y alemán, en `README.<lang>.md` y
`docs/<lang>/`.

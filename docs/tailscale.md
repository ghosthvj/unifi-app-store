# Tailscale paso a paso

[Guía visual](README.md) · [Primera instalación](instalacion.md) · [Mantenimiento](mantenimiento.md) · [Recuperación](recuperacion.md)

Puedes elegir las funciones de Tailscale al instalar o volver más tarde. Si ya lo instalaste, ejecuta `/data/ucg-fiber/current/abrir` en el gateway y elige **Configuración de Tailscale** desde la red local.

![En una instalación nueva, Intro vincula el router después de instalar](capturas/09a-primera-vinculacion.png)

| Qué quieres hacer | Qué elegir |
| --- | --- |
| Dejar la cuenta para otro día | Escribe **1**. El servicio queda instalado y pendiente de inicio de sesión. |
| Vincular el router sin dar acceso a la LAN | Pulsa **Intro** en la instalación inicial. Tendrás que aprobar el enlace al terminar. |
| Compartir una red, permitir entradas o usar la salida a Internet | Escribe **3**. Elige cada función por separado. |

El gestor usa el [modo en espacio de usuario de Tailscale](https://tailscale.com/docs/reference/kernel-vs-userspace-routers). Mantiene desactivados Tailscale SSH, la aceptación de DNS y rutas de otros nodos y la gestión del cortafuegos por Tailscale. Las políticas de acceso de tu cuenta siguen siendo importantes.

## A. Vinculación simple

En una instalación nueva, **Intro** propone el nombre `unifi-gateway`. Confirma la instalación con `INSTALAR`.

<details>
<summary>Vincular desde el menú si lo dejaste pendiente</summary>

En **Configuración de Tailscale** elige **2**. Aquí **Intro** mantiene el nodo pendiente. En la pregunta del nombre, pulsa Intro para aceptar `unifi-gateway` o escribe uno distinto. En este ejemplo se usó `gw-test`.

![Menú para vincular un nodo ya instalado que sigue pendiente](capturas/09-tailscale-opcional.png)

![La opción 2 solicita el nombre del nodo sin habilitar conexiones entrantes ni rutas](capturas/15-vinculacion-simple.png)

</details>

Abre en tu navegador el enlace de **tu** terminal y autoriza el nodo en la cuenta correcta. No compartas el enlace. El aviso `netfilter=off` es el previsto en esta instalación.

![Enlace de inicio de sesión de la prueba simple, oculto por privacidad](capturas/16-enlace-simple.png)

Espera a que termine el programa. Comprueba el nombre del equipo en [Machines](https://login.tailscale.com/admin/machines). El ejemplo muestra **conectado**, con las entradas bloqueadas, sin redes compartidas y sin ofrecer salida.

![Confirmación del estado del nodo con vinculación simple](capturas/17-conectado-sin-rutas.png)

Si ves «sin vincular» o «pendiente de aprobación», revisa primero la cuenta y la autorización. Vuelve a **Configuración de Tailscale** para comprobar el estado o generar otro enlace si procede.

## B. Vinculación avanzada

En este recorrido se comparte la LAN de gestión `10.30.0.0/23` y se ofrece salida a Internet. La red de invitados queda fuera. Cada paso muestra una decisión independiente.

### 1. Nombra el gateway

Elige **3**. Usa letras minúsculas, dígitos y guiones. Los guiones solo pueden ir en medio del nombre.

![La opción avanzada solicita el nombre del gateway](capturas/20-elegir-avanzadas.png)

### 2. Decide si permites entradas

Elige **Sí** para que otros equipos autorizados por tu política de Tailscale puedan iniciar conexiones. Es un requisito para los dos pasos siguientes. Si eliges **No**, el asistente omite la selección de redes y la salida.

![Permiso de conexiones entrantes de Tailscale](capturas/21-permitir-entradas.png)

### 3. Decide si quieres compartir una LAN

Elige **Sí** para usar el gateway como [router de subred](https://tailscale.com/docs/features/subnet-routers). Si solo necesitas una salida a Internet, elige **No** y continúa con el paso 5.

![Pregunta sobre compartir una red local](capturas/22-compartir-lan.png)

### 4. Selecciona solo las redes necesarias

Comprueba la IP, la máscara y la interfaz. Escribe `1` para compartir únicamente la primera red de este ejemplo. Puedes indicar varias con comas o `0` para ninguna. Comprueba posibles solapamientos con la red de origen, otras sedes, Site Magic y otros routers de subred.

![Se ofrecen una LAN y una red de invitados para elegir por número](capturas/23-elegir-subred.png)

### 5. Decide si ofreces salida a Internet

Elige **Sí** si quieres que clientes autorizados puedan navegar con la conexión del gateway. Si solo necesitas entrar a los equipos de casa, elige **No**. Ofrecer salida y usarla desde un cliente son acciones separadas.

![Pregunta del nodo de salida después de seleccionar la red 1](capturas/24-nodo-de-salida.png)

### 6. Revisa y confirma

Esta pantalla es una **propuesta**. Revisa cada prefijo. Si pides subredes o salida, escribe `ANUNCIAR`. Si únicamente cambias opciones sin anuncios, verás `APLICAR`. Otra respuesta cancela la propuesta. Algunas cuentas tienen aprobaciones automáticas que pueden dar acceso en cuanto se anuncia una ruta.

![Resumen previo con una sola subred, salida activada y la palabra ANUNCIAR](capturas/25-confirmar-anuncios.png)

<details>
<summary>Confirmar sin anunciar redes o cancelar la propuesta</summary>

Si no vas a compartir redes ni salida, el asistente pide `APLICAR`. La siguiente imagen muestra el caso con las entradas bloqueadas.

![Confirmación APLICAR para una propuesta sin anuncios](capturas/25b-sin-anuncios.png)

En este ejemplo se escribió `n` y se canceló la propuesta. Se conservó la configuración anterior.

![Ejemplo de cancelación antes de la vinculación](capturas/25c-cancelar-propuesta.png)

</details>

### 7. Vincula y comprueba la cuenta

En una instalación nueva revisa el resumen de las aplicaciones y escribe `INSTALAR`. Cuando aparezca el enlace privado, ábrelo y aprueba el nodo. Si cambias opciones de un nodo ya conectado, el asistente conserva la identidad que tiene.

![Enlace privado del flujo avanzado oculto tras confirmar los anuncios](capturas/26-vinculacion-privada.png)

El programa comprueba las preferencias del nodo. La aprobación de cada recurso se revisa aparte en la cuenta.

![Verificación local de las opciones y recordatorio de aprobación en la consola](capturas/27-verificar-anuncios.png)

![Estado final del nodo conectado con la LAN de gestión y la salida solicitadas](capturas/28-estado-de-tailscale.png)

### 8. Revisa las aprobaciones y prueba desde fuera

En [Machines](https://login.tailscale.com/admin/machines) busca el nombre del **nuevo gateway** y abre el menú de ese dispositivo.

1. En **Edit subnet routes**, activa únicamente los prefijos que corresponden y guarda. Revisa también la [política de acceso a subredes](https://tailscale.com/docs/features/subnet-routers).
2. Si ofreciste salida, entra en **Edit exit node**, permite la salida y guarda. Elige ese nodo en el cliente que quieras probar. Consulta la [guía de nodos de salida](https://tailscale.com/docs/features/exit-nodes).
3. Revisa la [caducidad de la clave](https://tailscale.com/docs/features/access-control/key-expiry) y define cómo renovarás la autorización. El script conserva la política de tu cuenta.
4. Usa un móvil con wifi desactivado o un ordenador en otra conexión. Comprueba el acceso a un servicio real de la LAN por su IP. Para la salida, comprueba la navegación y la IP pública, primero sin el nodo y después con él. Comprueba IPv4 e IPv6 por separado si la conexión admite ambos.
5. Vuelve a abrir [Site Manager](https://unifi.ui.com/) y revisa tus sedes. Si sustituyes otro nodo, mantenlo disponible hasta verificar el nuevo. Cuando hagas el relevo repite las pruebas. Dos nodos ofreciendo la misma red pueden hacer que hayas probado el anterior sin darte cuenta.

## C. Usar AdGuard a través de Tailscale

Esta función opcional sirve para clientes remotos que consultan el puerto 53 de la IPv4 de gestión del gateway. Necesitas las dos aplicaciones, el filtrado de **toda la LAN de gestión**, la subred anunciada y aprobada y un cliente que utilice esa ruta. Revisa [los requisitos de DNS remoto](../COMPATIBILIDAD.md).

1. Desde la LAN, vuelve al menú y elige **DNS de Tailscale con AdGuard**. Primero puedes consultar el estado.

![Menú para consultar, activar o retirar el filtrado del DNS remoto](capturas/30-dns-remoto.png)

2. Elige **Activar filtrado por Tailscale** y escribe `FILTRAR`. Puede interrumpir Tailscale unos segundos. El gestor mantiene el DNS de la cuenta y la configuración DNS de UniFi.

![Confirmación de la redirección de DNS del proceso de Tailscale](capturas/31-confirmar-filtrado.png)

3. Abre otra vez ese menú y selecciona **Consultar estado**. Este resultado comprueba las reglas locales. Para probar el recorrido completo hace falta el cliente remoto.

![Comprobación de las reglas y del filtrado por UDP y TCP](capturas/32-dns-verificado.png)

En el cliente remoto, sustituye la IP de ejemplo por la IP de gestión del gateway. Comprueba las tres peticiones en el registro de AdGuard. Pueden aparecer agrupadas bajo la dirección del propio gateway.

```sh
dig @10.30.0.1 ucg-block.test A +short
dig @10.30.0.1 ucg-block.test A +tcp +short
dig @10.30.0.1 example.org A +short
```

El dominio de prueba debe dar `0.0.0.0` por ambos protocolos. El nombre público debe resolver. Estas consultas explícitas verifican ese servidor DNS. Para comprobar qué usa el cliente habitualmente, repite la prueba sin `@10.30.0.1` y revisa su configuración DNS.

Para quitar solo esta integración, elige **Retirar este filtrado** y confirma con `RETIRAR`. Las reglas locales de AdGuard se mantienen.

![Confirmación para retirar únicamente el filtrado por Tailscale](capturas/33-retirar-filtrado.png)

## D. Gestionar un nodo ya vinculado

Abre **Configuración de Tailscale**. El primer bloque muestra el estado leído del nodo. Para terminar sin cambios, pulsa Intro en **Conservar la configuración**.

![Opciones disponibles en un nodo conectado](capturas/29-opciones-del-nodo.png)

<details>
<summary>Pausar y reanudar sin desvincular</summary>

Hazlo desde la LAN. Elige **Pausar el nodo sin desvincularlo** y escribe `PAUSAR`. Se interrumpen las conexiones que dependan del nodo.

![Confirmación de pausa de un nodo con la cuenta vinculada](capturas/34-pausar.png)

![El nodo ha quedado pausado y conserva la identidad](capturas/39-resultado-de-pausa.png)

Para volver, entra en **Configuración de Tailscale**, revisa las opciones y elige **Sí**. Si había anuncios, confirma de nuevo con `ANUNCIAR`. Comprueba los clientes.

![Reanudación de las rutas y la salida con confirmación explícita](capturas/35-reanudar.png)

</details>

<details>
<summary>Cambiar nombre, redes o salida</summary>

Elige **Cambiar nombre, entradas, redes o nodo de salida**. Puedes mantener el nombre con Intro y repetir los pasos del recorrido avanzado.

![Edición del nombre anterior y de las preferencias del nodo](capturas/36-cambiar-nombre.png)

La propuesta sustituye a la selección anterior. En el ejemplo se cambia a `gw-end`, se retira la subred y se mantiene la salida.

![Propuesta de mantener solo la salida y retirar los anuncios de subred](capturas/37-solo-salida.png)

</details>

<details>
<summary>Retirar todas las rutas y bloquear entradas</summary>

Elige **Retirar todos los anuncios y bloquear entradas** y confirma con `RETIRAR`. Revisa el resultado desde la LAN. El nodo permanece vinculado y deja de ofrecer subredes y salida.

![Confirmación para quitar todos los anuncios sin desvincular la cuenta](capturas/38-retirar-anuncios.png)

</details>

[← Primera instalación](instalacion.md) · [Cómo actualizar →](mantenimiento.md)

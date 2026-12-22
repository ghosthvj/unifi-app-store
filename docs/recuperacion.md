# Recuperación y retirada

[Guía visual](README.md) · [Primera instalación](instalacion.md) · [Tailscale](tailscale.md) · [Mantenimiento](mantenimiento.md)

**Si la red ha dejado de resolver nombres**, entra al gateway por su IP desde la LAN. Recupera el DNS anterior en un cliente y comprueba la navegación. Si habías cambiado DHCP, restaura el valor previo en las redes afectadas y renueva primero ese cliente. Mantén acceso local durante la recuperación.

| Qué ves | Primera acción |
| --- | --- |
| La instalación se detiene antes de confirmar | [Revisa la selección o la descarga](#1-corregir-una-entrada-o-descarga) |
| Se interrumpió la sesión con el router | [Vuelve al menú](#2-volver-después-de-una-interrupción) |
| Hay panel, pero falla el DNS | [Revisa AdGuard y reactiva las reglas](#3-recuperar-el-dns) |
| Hay que devolver el DNS a UniFi | [Retira las reglas del puerto 53](#4-retirar-el-filtrado-de-la-lan) |
| Falló un arranque o una actualización | [Comprueba versiones y usa Reparar](#5-reparar-el-arranque) |
| Necesitas la versión anterior | [Vuelve a la copia guardada](#6-volver-a-la-versión-anterior) |
| Quieres retirar las aplicaciones | [Desinstala conservando los datos](#7-desinstalar-y-conservar-datos) |

## 1. Corregir una entrada o descarga

El asistente permite corregir una respuesta sin volver al principio. Si te pide la IP del ordenador, usa un cliente en la red local de gestión.

![El asistente rechaza la IP de invitados para abrir el panel y vuelve a preguntar](capturas/62-ip-de-invitados.png)

Para elegir varias redes, escribe números separados por comas. Incluye la red 1 y evita repetir números.

![Ejemplo de selección no válida y nueva oportunidad de introducir las redes](capturas/63-corregir-redes.png)

Si el alcance no es el que querías, escribe algo distinto de `INSTALAR` en la confirmación. En el ejemplo se escribió `NO`.

![Cancelación de una instalación antes de aplicar cambios](capturas/64-cancelar.png)

<details>
<summary>Si falla la descarga o el archivo no coincide</summary>

- Si tienes un enlace temporal antiguo, usa el [comando público](instalacion.md#1-abre-la-consola-y-pega-la-línea). Pégalo entero en Debug o en una sesión SSH interactiva del router.
- Si falla la descarga, comprueba que el router puede resolver nombres y acceder por HTTPS a `raw.githubusercontent.com`, `github.com` y `release-assets.githubusercontent.com`.
- Si falla SHA-256, detente. Revisa el origen y la conectividad. Vuelve a obtener la versión verificada y conserva los controles de integridad.
- Si el tamaño de la lista no es válido, comprueba el proveedor y repite la operación solo cuando responda correctamente. Si ya hay datos en el equipo, empieza por **Estado y diagnóstico**.

![El asistente detiene la prueba al detectar un archivo de Tailscale que no coincide](capturas/65-archivo-alterado.png)

![El asistente rechaza una lista de AdGuard incompleta](capturas/66-lista-incompleta.png)

</details>

## 2. Volver después de una interrupción

Si ya hay una instalación, abre la consola local y ejecuta lo siguiente.

```sh
/data/ucg-fiber/current/abrir
```

Elige **Estado y diagnóstico**. Si falta el menú o no supera la verificación, usa una [descarga nueva y verificada](instalacion.md) y revisa qué instalación reconoce. Evita borrar `/data/ucg-fiber`.

En esta prueba se pulsó Ctrl+C al llegar a la pregunta de Tailscale, cuando AdGuard ya estaba instalado. La terminal pudo mostrar las credenciales antes de salir. Un corte de corriente o la pérdida de la sesión pueden impedir que las veas.

![Interrupción durante la pregunta de Tailscale, con las credenciales de AdGuard protegidas](capturas/60-interrupcion.png)

Para retomar la vinculación, elige **Configuración de Tailscale**. El gestor conserva la cuenta existente de AdGuard. El menú no vuelve a revelar su contraseña.

![El nodo sigue pendiente y se puede continuar la vinculación desde el menú](capturas/61-vinculacion-pendiente.png)

Si no carga el panel, revisa la URL, el puerto y la IP de origen autorizada. Prueba desde ese ordenador en la LAN. Compara la huella del certificado. Si el acceso cambió después de renovar DHCP, revisa la reserva del cliente en UniFi.

## 3. Recuperar el DNS

Si el servicio local responde pero falla la resolución de un dominio de control, el instalador retira las reglas nuevas del puerto 53. En este ejemplo, una lista de prueba impidió resolver `example.org`. El panel quedó disponible.

![Retirada automática de las reglas después de fallar la comprobación de resolución](capturas/67-dns-no-validado.png)

1. Guarda la contraseña si se muestra. En AdGuard revisa los servidores de salida, las listas, las reglas propias y el registro de consultas. Conserva la regla de control `ucg-block.test`.
2. Corrige el problema. Vuelve al menú y elige **Activar el DNS de las redes ya configuradas**. Comprueba los orígenes antes de escribir `ACTIVAR`.

![El asistente muestra la red de origen y confirma que el DNS vuelve a responder tras escribir ACTIVAR](capturas/68-revisar-origenes.png)

3. Repite [las consultas por UDP y TCP](instalacion.md#9-prueba-antes-de-cambiar-dhcp) desde un cliente de cada red. Comprueba los nombres internos y Site Manager antes de extender el uso.

> **Durante la recuperación puede haber respuestas sin filtrar.** Al detenerse AdGuard, el gestor intenta retirar sus reglas para que atienda el DNS nativo de UniFi. Un proceso bloqueado puede tardar más en detectarse. Esta protección depende de que el DNS nativo tenga una salida funcional e independiente. Si tu política exige bloqueo continuo, revisa este comportamiento antes de desplegar.

## 4. Retirar el filtrado de la LAN

Restablece primero el DNS que utilizabas en los clientes. Desde el menú local elige **Retirar las reglas DNS del puerto 53** y escribe `RETIRAR`. Si tenías el filtrado remoto por Tailscale, también se retira esa integración. Para quitar solo la parte remota, usa el [menú específico de Tailscale](tailscale.md).

![Retirada del DNS de red en una instalación con ambas aplicaciones](capturas/50-retirar-dns.png)

La web y el proceso de AdGuard pueden seguir activos. En este punto, ver `ucgf-dns.service inactive / disabled` es coherente con haber retirado las reglas.

<details>
<summary>Ver el mismo recorrido si solo instalaste AdGuard</summary>

![Retirada del puerto 53 en una instalación de AdGuard sin Tailscale](capturas/58-retirada-en-una-lan.png)

![El servicio de AdGuard sigue activo y las reglas DNS se han desactivado](capturas/58b-adguard-sigue-activo.png)

![La reactivación muestra el alcance guardado de una instalación con AdGuard](capturas/59-origen-unico.png)

</details>

Para recuperar el filtrado anterior, elige **Activar el DNS de las redes ya configuradas** y confirma con `ACTIVAR`. La operación reutiliza los permisos originales. Si elegiste un único equipo al instalar, la reactivación respeta esa restricción.

![Revisión del alcance antes de volver a activar el puerto 53](capturas/51-reactivar-dns.png)

![Verificación local completada y dirección del gateway que hay que comprobar desde la LAN](capturas/52-dns-restablecido.png)

## 5. Reparar el arranque

Después de un reinicio normal, espera a que UniFi termine de arrancar y abre **Estado y diagnóstico**. Si se perdió un servicio o hubo un corte durante una actualización, comprueba la compatibilidad de las versiones y abre el menú desde una descarga verificada. Esto permite usar la recuperación incluida en el nuevo paquete.

Elige **Reparar después de un reinicio o actualización** y escribe `REPARAR`. Puede interrumpir las aplicaciones. Comprueba después el panel, el DNS de cada red, los anuncios de Tailscale y Site Manager.

![Confirmación de la reparación desde una descarga del gestor](capturas/53-reparar.png)

![Comprobación de AdGuard, estado de Tailscale y frecuencia de actualización tras reparar](capturas/54-estado-recuperado.png)

Si tras recuperar una instalación que habías retirado siguen faltando las reglas del puerto 53, revisa el alcance antes de reactivarlas.

**Una actualización de firmware es un caso distinto.** Puede borrar las unidades de arranque. Si ya existe un mecanismo compatible de UniFi Common, el gestor puede registrar la recuperación en `/data/on_boot.d`. El instalador no incorpora ese mecanismo. Si las versiones dejan de ser compatibles, conserva los datos y espera una revisión que las admita. Consulta [qué se probó en máquinas virtuales y en el UCG Fiber](../PRUEBAS.md).

## 6. Volver a la versión anterior

Si hay una versión previa guardada y necesitas recuperarla, revisa primero tus cambios recientes. La vuelta atrás restaura también los ajustes de AdGuard guardados con la copia. Guarda aparte los cambios que quieras conservar. El historial y la identidad de Tailscale quedan fuera de esa copia.

Selecciona **Volver a la versión anterior** y escribe `VOLVER`. Se reinician los servicios afectados.

![Avisos de reinicio y restauración de ajustes al volver atrás](capturas/55-volver.png)

En este ensayo, el menú 1.4.6 recuperó la instalación 1.4.4 tras reiniciar la máquina de prueba. La línea **UniFi Gateway** indica la versión que se ha activado.

![La comprobación confirma la versión 1.4.4 y el bloqueo por UDP y TCP tras volver atrás](capturas/55b-regreso-a-144.png)

## 7. Desinstalar y conservar datos

Antes de retirar el servicio, deja de usar el gateway como nodo de salida o router de subred en los clientes que dependan de él. Si lo sustituyes por otro, prueba el relevo. Comprueba también el DNS alternativo y el acceso local.

Elige **Desinstalar y conservar datos**. Escribe `DESINSTALAR` para confirmar.

![Confirmación de la retirada de aplicaciones conservando los datos](capturas/56-desinstalar.png)

El estado y las claves permanecen en `/data/ucg-fiber`. Para recuperar esa instalación usa una descarga verificada y **Reparar**. Si vas a entregar el equipo a otra persona, revisa el acceso en tu cuenta de Tailscale y la [retirada completa](../AVANZADO.md#mantenimiento-y-recuperación) antes de transferirlo.

![Confirmación del directorio en el que se han conservado los datos y las claves](capturas/57-datos-conservados.png)

[← Volver a mantenimiento](mantenimiento.md) · [Índice de guías](README.md)

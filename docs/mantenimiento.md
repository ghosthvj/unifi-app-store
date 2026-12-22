# Mantenimiento y actualizaciones

[Guía visual](README.md) · [Primera instalación](instalacion.md) · [Tailscale](tailscale.md) · [Recuperación](recuperacion.md)

[Actualizar aplicaciones](#2-actualiza-adguard-home-y-tailscale) · [Actualizar el gestor](#4-actualiza-el-gestor) · [Cambiar el acceso al panel](#acceso-al-panel-de-adguard)

## 1. Vuelve al menú instalado

Ejecuta esta línea en Debug o SSH del router. El menú funciona sin conexión al servidor de descargas.

```sh
/data/ucg-fiber/current/abrir
```

Elige la opción por su nombre. Los números cambian según las aplicaciones instaladas y el estado de la red.

<details>
<summary>Ver todas las opciones del menú</summary>

| Opción | Qué puedes hacer |
| --- | --- |
| Estado y diagnóstico | Consultar las versiones, los servicios, las pruebas DNS y el acceso al panel. |
| Reparar después de un reinicio o actualización | Restaurar el arranque en versiones compatibles de UniFi. |
| Actualizar conservando selección y datos | Actualizar el gestor. Aparece al ejecutar el instalador de la versión nueva. |
| Volver a la versión anterior | Recuperar el gestor anterior y la copia de configuración de AdGuard, si están disponibles. |
| Desinstalar y conservar datos | Retirar los servicios instalados y conservar sus datos. Si instalaste ambos, se retiran los dos. |
| Retirar las reglas DNS del puerto 53 | Devolver las consultas al DNS de UniFi y mantener AdGuard instalado. |
| Activar el DNS de las redes ya configuradas | Recuperar el filtrado tras revisar las redes y las pruebas de AdGuard. |
| Configuración de Tailscale | Vincular, pausar, reanudar, cambiar el nombre, permitir entradas, compartir redes, ofrecer salida o retirar anuncios. |
| Actualizar aplicaciones y elegir frecuencia | Consultar versiones, instalar las estables ahora o elegir entre revisión cada 24 horas y actualización manual. |
| DNS de Tailscale con AdGuard | Consultar, activar o retirar el filtrado remoto si se cumplen los [requisitos](tailscale.md#c-usar-adguard-a-través-de-tailscale). |
| Acceso al panel de AdGuard | Elegir equipos y redes para la web HTTPS de forma independiente del DNS. |
| Salir | Cerrar el menú sin aplicar cambios. |

</details>

![Menú local sin la opción de sustituir el gestor](capturas/40-menu-local.png)

Pulsa **Intro** para ver **Estado y diagnóstico**. Si vuelves a la consola, ejecuta la misma línea para abrir el menú.

![Estado de los servicios, verificación del bloqueo, nodo sin vincular y actualizaciones diarias](capturas/41-estado.png)

- **AdGuard Home** debe indicar que ha comprobado el bloqueo por UDP y TCP. `HTTP 401` es el resultado esperado de la comprobación interna sin sesión.
- **Tailscale** puede quedar pendiente si elegiste posponer el inicio de sesión. Si ya lo vinculaste, comprueba los anuncios y las aprobaciones.
- **Actualizaciones** indica el modo y, cuando hay registro, la última comprobación. El reloj mostrado es el del gateway.
- **Conectividad** muestra indicadores, incluyendo TCP 8883 y HTTPS. En el laboratorio no hay Internet. En tu red, abre [Site Manager](https://unifi.ui.com/) y entra en la consola. Consulta también los [requisitos de acceso remoto de Ubiquiti](https://help.ui.com/hc/en-us/articles/115012240067-Enabling-UniFi-Remote-Management).

### Acceso al panel de AdGuard

Abre `/data/ucg-fiber/current/abrir` y elige **Acceso al panel de AdGuard**. Pulsa Intro para conservar los permisos o escribe la selección completa que sustituirá a la anterior. Comprueba que mantienes acceso desde algún equipo y confirma con `APLICAR`. Solo se reinicia el panel HTTPS. La URL, la contraseña, el DNS y Tailscale se conservan.

Si quieres volver a una versión anterior a la 1.4.7, deja primero un único origen de la red de gestión, ya sea una IP o una subred.

[Ejemplos y captura del selector](instalacion.md#elige-quién-puede-abrir-el-panel)

## 2. Actualiza AdGuard Home y Tailscale

El gestor actualiza los programas. Las listas de AdGuard se gestionan desde el panel web. El firmware se actualiza desde UniFi.

Elige **Actualizar aplicaciones y elegir frecuencia**. En una instalación nueva el modo diario queda activado. El gestor comprueba los canales estables de las aplicaciones instaladas. Para revisar qué hay disponible sin aplicar nada, pulsa Intro.

![Menú de componentes con las cinco opciones de búsqueda, instalación y frecuencia](capturas/45-menu-de-aplicaciones.png)

El resultado compara la versión instalada y la estable. En esta prueba el servidor de laboratorio ofrece las mismas versiones. Consultar versiones no cambia la frecuencia elegida.

![AdGuard Home y Tailscale aparecen al día en la prueba aislada](capturas/46-versiones-disponibles.png)

### Instalar ahora

Selecciona **Instalar versiones estables ahora** y escribe `ACTUALIZAR` si tienes una ventana de mantenimiento. Si hace falta cambiar un programa puede haber una interrupción. Después comprueba el panel, las consultas DNS y el acceso desde otro cliente de Tailscale.

![Confirmación para instalar las versiones estables de las aplicaciones](capturas/47-instalar-aplicaciones.png)

### Elegir la frecuencia

- **Automáticas cada 24 horas**. Después de una comprobación con éxito, la siguiente corresponde 24 horas más tarde. Tras un fallo el gestor vuelve a intentarlo después de una hora. Un cambio de versión principal requiere revisión.
- **Solo manuales**. Desactiva las comprobaciones periódicas. Mantienes la posibilidad de consultar e instalar desde el menú.
- **Volver sin cambios**. Sal de la selección sin modificar el modo actual.

<details>
<summary>Ver la confirmación de los dos modos</summary>

![Selección de actualizaciones exclusivamente manuales](capturas/48-solo-manuales.png)

![Restablecimiento de la comprobación automática cada 24 horas](capturas/49-comprobacion-diaria.png)

</details>

### Actualizar las listas desde el panel web

En AdGuard, abre **Suscripciones a filtros → Listas de bloqueo** y pulsa **Buscar actualizaciones**. El gestor se encarga por separado de las versiones de AdGuard Home y Tailscale. Sus actualizadores internos quedan desactivados para evitar que dos procesos modifiquen los mismos archivos.

![Lista de prueba con 1002 reglas antes de pulsar Buscar actualizaciones](capturas/46b-actualizar-listas.png)

En esta prueba añadimos una regla al servidor de listas del laboratorio. El botón actualizó la lista de 1002 a 1003 reglas. Verificamos el cambio por UDP y TCP. La regla siguió funcionando al ejecutar de nuevo el instalador y después de reiniciar el servicio de AdGuard.

![Confirmación de una lista actualizada y recuento de 1003 reglas en el panel](capturas/46c-listas-actualizadas.png)

**Si esperabas un cambio y el panel dice que todo está al día**, revisa el origen de la lista, la fecha y una regla que sepas que ha cambiado. En una prueba sin resolución del servidor de listas apareció ese mensaje y el servidor no recibió la descarga. Con el DNS del laboratorio disponible, el mismo botón descargó y aplicó la nueva regla. El número de reglas puede mantenerse igual si se sustituye una por otra.

## 3. Comprueba qué pasa si repites el comando

Al volver a pegar una línea de instalación válida, aparece **Hay una instalación**. Acceder a ese menú conserva las aplicaciones actuales. Observa que en este caso aparece una opción adicional respecto al menú local.

![Menú de una descarga nueva que reconoce ambas aplicaciones instaladas](capturas/42-segunda-ejecucion.png)

Si solo querías ver el estado, pulsa Intro. Para salir sin aplicar cambios elige **Salir**. Esta pantalla permite mantener la instalación existente aunque hubieras elegido una sola aplicación al empezar.

## 4. Actualiza el gestor

1. Guarda una copia de UniFi. Revisa los [cambios de versión](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md). La actualización diaria solo cubre las aplicaciones.
2. Desde la red local, [ejecuta el instalador nuevo](instalacion.md#1-abre-la-consola-y-pega-la-línea) y comprueba la versión de la cabecera.
3. Elige **Actualizar conservando selección y datos** y escribe `ACTUALIZAR`. Comprueba después el panel, el DNS, Tailscale y Site Manager.

![Elección de actualización del gestor y aviso de posible reinicio de los servicios](capturas/43-actualizar-gestor.png)

Si actualizas desde **1.4.4 o 1.4.5 con AdGuard**, prevé una interrupción al cambiar las unidades de arranque. Si solo cambia el menú y los componentes son compatibles, las aplicaciones siguen en marcha.

![Activación de la versión 1.4.6 con el bloqueo y las dos redes verificados](capturas/43b-gestor-actualizado.png)

Accede con la cuenta que tenías. Si ha cambiado la huella del certificado sin que lo esperases, detente y comprueba la instalación antes de introducir credenciales.

![Se mantienen el panel, la IP de acceso y la cuenta sin volver a mostrar la contraseña](capturas/43c-cuenta-conservada.png)

**Si el paquete es idéntico**, el gestor vuelve a comprobar los servicios. En el ensayo se conservaron los procesos, la contraseña, la configuración, los puertos y el certificado.

![Paquete idéntico detectado al repetir la misma versión](capturas/44-paquete-identico.png)

Si hay un corte durante la actualización, usa [Reparar](recuperacion.md) antes de volver a intentarlo. **Actualizar** conserva las aplicaciones elegidas y los orígenes permitidos. Para cambiar el alcance de una instalación limitada a un equipo, consulta [las opciones de migración](../AVANZADO.md#probar-un-equipo-y-pasar-a-una-lan).

[← Configurar Tailscale](tailscale.md) · [Recuperación y retirada →](recuperacion.md)

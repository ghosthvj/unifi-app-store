# Mantenimiento y actualizaciones

[Guía visual](README.md) · [Primera instalación](instalacion.md) · [Tailscale](tailscale.md) · [Recuperación](recuperacion.md)

| Quieres… | Usa |
| --- | --- |
| Comprobar el estado o cambiar ajustes | El menú guardado en el gateway |
| Actualizar los programas AdGuard Home y Tailscale | **Actualizar aplicaciones y elegir frecuencia** |
| Actualizar el propio gestor UniFi App Store | El comando de la versión nueva y **Actualizar conservando selección y datos** |
| Actualizar filtros, reescrituras o servidores DNS | El panel HTTPS de AdGuard |
| Actualizar el firmware de UniFi | La consola de UniFi y las [comprobaciones de recuperación](recuperacion.md) |

## 1. Vuelve al menú instalado

Desde Debug o SSH local en el gateway, ejecuta la siguiente línea. Funciona incluso si el servidor de descargas está inaccesible.

```sh
/data/ucg-fiber/current/abrir
```

![Menú local sin la opción de sustituir el gestor](capturas/40-menu-local.png)

Para probar este menú en el ordenador, ejecuta `sh instalar.sh --demo-menu` en la carpeta del proyecto. La vista previa muestra la opción elegida y termina sin ejecutarla.

En el gateway, pulsa **Intro** para entrar en **Estado y diagnóstico**. Las opciones restantes cambian según las aplicaciones instaladas y las funciones disponibles. Después de una acción, el asistente puede terminar y devolverte a la consola. Ejecuta la misma línea para volver al menú.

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

Revisa el [historial de cambios](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) y abre la versión elegida en [Releases](https://github.com/jcastro/unifi-app-store/releases). La nota de cada versión indica qué se ha cambiado. Elige el ZIP del instalador y comprueba su archivo `.sha256` si usas una copia local. La actualización diaria de AdGuard Home y Tailscale deja el gestor en su versión actual.

Guarda una copia antes de empezar. Usa [el procedimiento de descarga](instalacion.md) de la versión nueva, comprueba la versión de la cabecera y elige **Actualizar conservando selección y datos**. Confirma con `ACTUALIZAR` desde una conexión local.

![Elección de actualización del gestor y aviso de posible reinicio de los servicios](capturas/43-actualizar-gestor.png)

**Al pasar de la 1.4.4 a la 1.4.6 con AdGuard**, cambian las unidades de arranque. El gestor reinicia los servicios afectados. La captura muestra la comprobación de la 1.4.6 tras actualizar una máquina que tenía la 1.4.4.

![Activación de la versión 1.4.6 con el bloqueo y las dos redes verificados](capturas/43b-gestor-actualizado.png)

Accede con la cuenta que tenías. Si ha cambiado la huella del certificado sin que lo esperases, detente y comprueba la instalación antes de introducir credenciales.

![Se mantienen el panel, la IP de acceso y la cuenta sin volver a mostrar la contraseña](capturas/43c-cuenta-conservada.png)

**Si el paquete es idéntico**, el gestor vuelve a comprobar los servicios. En el ensayo se conservaron los procesos, la contraseña, la configuración, los puertos y el certificado.

![Paquete idéntico detectado al repetir la misma versión](capturas/44-paquete-identico.png)

Si hay un corte durante la actualización, usa [Reparar](recuperacion.md) antes de volver a intentarlo. **Actualizar** conserva las aplicaciones elegidas y los orígenes permitidos. Para cambiar el alcance de una instalación limitada a un equipo, consulta [las opciones de migración](../AVANZADO.md#probar-un-equipo-y-pasar-a-una-lan).

[← Configurar Tailscale](tailscale.md) · [Recuperación y retirada →](recuperacion.md)

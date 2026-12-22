# Historial de cambios

[Guía de instalación](docs/instalacion.md) · [Opciones del menú](README.md#opciones-del-menú) · [Todas las versiones](https://github.com/jcastro/unifi-app-store/releases)

Cada número abre la versión de GitHub con su ZIP y su archivo de verificación. La fecha corresponde al código de esa versión. La serie 1.4 está en pruebas con UniFi OS 6.0.19 y Network 11.1.61 local.

El gestor se actualiza ejecutando el instalador de la versión elegida. La comprobación automática de cada 24 horas cubre AdGuard Home y Tailscale cuando están instalados. Para volver atrás, consulta [qué se restaura y qué se conserva](docs/recuperacion.md).

## [1.4.11](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.11) · 2026-12-22

**Pruebas automáticas del instalador**

- El asistente mantiene una pregunta básica por aplicación. Los nuevos recorridos verifican las siete selecciones con tres aplicaciones, el orden, la petición de IP en Debug y la cancelación antes de instalar.
- GitHub Actions prueba los programas reales en Linux ARM64 y x86-64 con la red aislada. Las publicaciones y las pruebas manuales incluyen el asistente en macOS.
- El flujo comprueba el historial y los enlaces, construye el ZIP, repite las pruebas desde una copia limpia y genera la suma SHA-256 y las notas. Al publicar revisa los adjuntos contra el código de la etiqueta.
- [Ver los resultados](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml) y [consultar el alcance de las pruebas](https://github.com/jcastro/unifi-app-store/blob/v1.4.11/PRUEBAS.md).

Esta versión se centra en las pruebas y la documentación. Mantiene los ajustes de AdGuard y Tailscale. No necesitas actualizar el router para beneficiarte de las pruebas en GitHub. La última versión verificada en un UCG Fiber físico es la 1.4.9.

## [1.4.10](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.10) · 2026-12-22

**Catálogo ampliable y configuración por aplicación**

- Marca las aplicaciones en cualquier orden. El asistente sigue el catálogo, indica qué aplicación estás configurando y reúne los ajustes en un único resumen antes de instalar.
- Ejecuta `sh instalar.sh --demo-asistente 3` para practicar con AdGuard Home, Tailscale y Resumen local. La tercera aplicación solo aparece en la demostración. Las instalaciones existentes conservan su selección.
- Las fichas admiten preguntas básicas, opciones avanzadas, requisitos e incompatibilidades. Los servicios locales de Python sin red comparten el proceso de instalación, aislamiento y recuperación. [Cómo añadir una aplicación](https://github.com/jcastro/unifi-app-store/blob/v1.4.10/AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo).
- La [guía de seguridad](https://github.com/jcastro/unifi-app-store/blob/v1.4.10/docs/seguridad.md) explica cómo entrar en Debug, qué archivos cambia el gestor y qué accesos conviene revisar.

Pasaron **265 pruebas automáticas y 15 recorridos en Linux aislado**. Diez usaron el ZIP de la versión, incluida la actualización desde 1.4.9 sin reiniciar AdGuard ni Tailscale en esa prueba. También se verificaron la vuelta atrás, el acceso al panel, DNS y la vinculación a un servidor de pruebas. Los otros cinco usaron un paquete de laboratorio con la tercera aplicación. Se comprobó que una actualización incompatible se rechaza antes de parar ese servicio.

La última versión probada en un UCG Fiber físico es la 1.4.9. La 1.4.10 queda en pruebas de laboratorio.

## [1.4.9](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.9) · 2026-12-22

**Asistente por aplicación**

- Marca una o las dos aplicaciones. Cada pregunta muestra el nombre y la posición, por ejemplo, **Tailscale · Aplicación 2 de 2**.
- Con **Intro**, AdGuard filtra solo las consultas de tu equipo al router y reserva el panel a ese equipo. Si la consola no detecta tu IP local, te la pide. Para filtrar toda la red desde el principio, elige **2**.
- Con **Intro**, Tailscale propone vincular el router al terminar, sin conexiones entrantes ni redes compartidas. Elige **1** para aplazarlo. La vinculación requiere tu aprobación personal.
- **3 · Opciones avanzadas** permite elegir las redes y el acceso al panel de AdGuard o configurar el nombre, las entradas, las subredes y el nodo de salida de Tailscale.
- Revisa el resumen de todas las aplicaciones antes de escribir `INSTALAR`. Para practicar sin cambiar nada, ejecuta `sh instalar.sh --demo-asistente` en la carpeta del ZIP.
- La guía de inicio resume la instalación en cuatro pasos. Incluye nueve capturas nuevas o actualizadas.

Pasaron **249 pruebas automáticas y 10 recorridos en Linux aislado**, incluidas la cancelación, la vinculación con un servidor local de pruebas, la actualización desde 1.4.8 y la vuelta a esa versión. La última prueba en un UCG Fiber físico corresponde a 1.4.7.

## [1.4.8](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.8) · 2026-12-22

**Interfaz de terminal**

- La franja resalta la fila bajo el cursor. Las casillas y el resumen indican qué se instalará. Las flechas mueven el cursor, Espacio cambia una casilla e Intro continúa.
- El menú agrupa las acciones del gestor y las de aplicaciones y red. Los avisos y las confirmaciones se adaptan al ancho de la consola. La interfaz sigue siendo legible sin colores.
- Desde la carpeta del proyecto, prueba el selector con `sh instalar.sh --demo` y el mantenimiento con `sh instalar.sh --demo-menu`. Las vistas previas terminan sin conectarse al gateway.

**Pruebas.** Pasaron 238 pruebas automáticas y cinco recorridos en Linux aislado. Se instalaron las dos aplicaciones juntas y por separado, se probó el mantenimiento y se actualizó desde 1.4.7 conservando servicios, credenciales, puertos y filtros. También se comprobó la vuelta a 1.4.7. Queda pendiente la prueba de 1.4.8 en un Fiber físico.

## [1.4.7](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.7) · 2026-12-22

**Acceso al panel de AdGuard**

- Elige redes de gestión o equipos concretos al instalar y desde **Acceso al panel de AdGuard**. Escribe `?` para consultar los equipos detectados. Puedes combinar un número de red con una dirección o un código de equipo.
- El acceso HTTPS se configura por separado del DNS. Cambiar los permisos reinicia el panel y conserva la URL y la contraseña. Prueba el selector con `sh instalar.sh --demo-panel`.
- Antes de volver a una versión anterior a 1.4.7, deja un solo origen permitido en la red de gestión.

**Pruebas.** Se comprobaron 24 conexiones HTTPS en laboratorio. En el Fiber físico se verificaron panel, DNS, reescrituras, subred, nodo de salida y Site Manager. Durante la actualización se observaron unos 12 segundos de resolución sin filtrado.

## [1.4.6](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.6) · 2026-12-22

**Selección individual y DNS**

- Cada aplicación tiene su casilla. En catálogos grandes puedes buscar, pasar de página y escribir `*` para revisar la selección. La vista previa `sh instalar.sh --demo 20` incluye 18 fichas ficticias.
- Las instalaciones nuevas importan de AdGuard las listas de bloqueo y permitidos, las reescrituras y las reglas personales. Las actualizaciones mantienen el perfil existente.
- El diagnóstico avisa si los equipos comparten la cuota de consultas UDP. Las reglas de DNS local y por Tailscale usan cadenas propias para conservar el orden de las reglas de UniFi.

**Pruebas.** En el Fiber físico se comprobaron el reinicio, el panel, el DNS, Tailscale y Site Manager. Al actualizar desde 1.4.4 o 1.4.5 con AdGuard puede haber una interrupción de los servicios.

## [1.4.5](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.5) · 2026-12-21

**Recuperación del DNS y guía visual**

- Si AdGuard se detiene, se cierra el panel y comienza la retirada de las redirecciones DNS. Si el proceso queda colgado, la detección depende de los controles periódicos. Durante la recuperación UniFi puede resolver sin filtrado.
- El asistente separa la preparación, la instalación y la activación. Al terminar muestra el estado de Tailscale, la URL del panel y la huella del certificado. La contraseña nueva se muestra una sola vez.
- La guía incorpora capturas de la consola, del panel, del registro DNS y de la actualización de listas.

**Pruebas.** Se comprobaron los recorridos en laboratorio. Para actualizar desde 1.4.4 con AdGuard, reserva tiempo para un reinicio de los servicios.

## [1.4.4](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.4) · 2026-12-21

**Recuperación tras interrumpir una actualización**

- El gestor comprueba que la versión recuperada sea la esperada y mantiene la copia hasta verificar los servicios.
- Tras un corte a mitad de una actualización anterior, abre el instalador actualizado, elige **Reparar** y comprueba el panel y el DNS antes de repetir la actualización.

## [1.4.3](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.3) · 2026-12-21

**Corrección de respuestas y conservación de puertos**

- Puedes corregir direcciones, nombres y redes sin volver al principio. Si falla la prueba DNS, revisa el panel y reactiva las redes configuradas desde el menú.
- El gestor conserva los puertos alternativos al repetir el comando, actualizar o volver atrás. Se corrigió el diagnóstico posterior a la recuperación.
- La preparación de ejecutables por bloques reduce el consumo de memoria. Una descarga fallida detiene la instalación.

## [1.4.2](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.2) · 2026-12-21

**DNS de Tailscale con AdGuard**

- Se añade el filtrado opcional de consultas remotas a la IPv4 de gestión del gateway. Requiere ambas aplicaciones, el filtrado de toda la LAN de gestión y la subred anunciada y aprobada.
- La opción empieza desactivada. El gestor retira las reglas si falta la ruta o el filtro. Se puede retirar esta integración y mantener el filtrado local.

## [1.4.1](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.1) · 2026-12-21

**Actualización del gestor y diagnóstico de Tailscale**

- Cuando solo cambia el gestor y los componentes son compatibles, las aplicaciones siguen en marcha durante la actualización.
- El diagnóstico distingue las subredes anunciadas de la ruta principal, indica la aprobación de la salida y avisa si falta una ruta predeterminada IPv6.
- El gestor coordina las actualizaciones de Tailscale y comprueba las preferencias del nodo al iniciarlo, vincularlo o reanudarlo.

## [1.4.0](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.0) · 2026-12-21

**Instalación desde la consola del gateway**

- El asistente se ejecuta en Debug o SSH de UniFi. Descarga, comprueba y prueba AdGuard Home, Tailscale o ambos antes de activar los servicios elegidos.
- AdGuard permite probar el DNS en un equipo o cubrir redes completas. Tailscale puede quedar pendiente, vincularse sin anuncios o compartir subredes y ofrecer salida a Internet.
- El menú local permite consultar el estado, reparar el arranque, actualizar las aplicaciones de forma manual o diaria, volver atrás y desinstalar conservando los datos.

## Etapa anterior

La [1.3.0](https://github.com/jcastro/unifi-app-store/tree/3278c2cb9df594725b58723b81afce8de95e9475) se ejecutaba desde un ordenador con SSH. Es la primera revisión que conserva este repositorio y precede a la serie de descargas de UniFi App Store.

# UniFi App Store

**AdGuard Home y Tailscale para gateways UniFi** · Versión 1.4.8 en pruebas

[Descargar la 1.4.8](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.8) · [Historial de cambios](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Opciones del menú](#opciones-del-menú) · [Guía visual](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md)

Para equipos con UniFi OS 6.0.19 y UniFi Network 11.1.61 instalado en el propio gateway.

El asistente se ejecuta en el router. Descarga los programas elegidos y los valida. Puedes instalar solo AdGuard Home, solo Tailscale o ambos. Si detecta una instalación existente, abre el menú de mantenimiento.

**Estado de las pruebas** · La 1.4.8 pasó 238 pruebas automáticas y cinco recorridos en laboratorio. La última versión probada en un UCG Fiber ARM64 es la [1.4.7](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.7), con reinicio físico comprobado en la 1.4.6. Consulta la [matriz de compatibilidad](COMPATIBILIDAD.md) y los [resultados y límites de las pruebas](PRUEBAS.md).

> Proyecto independiente y experimental. Ubiquiti advierte de que los cambios por consola pueden afectar a la garantía. Consulta las [condiciones](https://ui.com/eula/?direct=true) y la [guía de acceso a consola](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH). Guarda una copia de UniFi, apunta el DNS actual y conserva acceso local al equipo.

## Elige las aplicaciones

![Casillas independientes de AdGuard Home y Tailscale en el instalador](https://github.com/jcastro/unifi-app-store/blob/main/docs/capturas/01d-selector-ambas.png?raw=true)

**↑ ↓** para moverte · **Espacio** para marcar o desmarcar · **Intro** para continuar

Si usas una terminal sencilla, escribe `1` para AdGuard Home, `2` para Tailscale o `1,2` para las dos. Pulsa Intro para aplicar la selección y otra vez para continuar. El selector empieza vacío. Se pide una confirmación aparte antes de instalar.

La franja señala la fila bajo el cursor. Solo las casillas con `[x]` se instalarán. El texto y los símbolos conservan su significado sin color.

**Prueba el menú sin router.** Desde la carpeta del proyecto en macOS o Linux con Python 3.9 o posterior puedes usar estas vistas previas sin credenciales ni descargas.

| Para ver | Ejecuta |
| --- | --- |
| El selector de aplicaciones | `sh instalar.sh --demo` |
| La búsqueda y las páginas con 18 aplicaciones ficticias adicionales | `sh instalar.sh --demo 20` |
| El menú de mantenimiento sin ejecutar acciones | `sh instalar.sh --demo-menu` |
| Los permisos web de AdGuard con redes de ejemplo | `sh instalar.sh --demo-panel` |

La versión 1.4.8 adapta los colores a la terminal. Para desactivarlos usa `NO_COLOR=1 sh instalar.sh --demo`. Si una consola compatible se identifica como `dumb`, puedes probar `FORCE_COLOR=1 sh instalar.sh --demo`. La salida redirigida a un archivo se guarda sin colores.

## Documentación con capturas

La [guía visual](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) muestra las preguntas reales del instalador, las respuestas de ejemplo y cómo comprobar el resultado. Las IP de las imágenes pertenecen al laboratorio. Usa las de tu red.

| Quiero… | Guía |
| --- | --- |
| Instalar las dos aplicaciones o solo una | [Primera instalación](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md) |
| Vincular el router, compartir una red o usar un nodo de salida | [Tailscale paso a paso](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md) |
| Revisar el estado, actualizar o cambiar la frecuencia | [Mantenimiento](https://github.com/jcastro/unifi-app-store/blob/main/docs/mantenimiento.md) |
| Recuperar el servicio o retirarlo sin perder los datos | [Recuperación y retirada](https://github.com/jcastro/unifi-app-store/blob/main/docs/recuperacion.md) |

## Opciones del menú

Si ya instalaste el gestor, abre Debug o SSH local en el gateway y ejecuta esta línea. El menú está guardado en el equipo y funciona sin conexión al servidor de descargas.

```sh
/data/ucg-fiber/current/abrir
```

Las opciones dependen de las aplicaciones instaladas y del estado de la red. Elige por nombre, ya que el número puede cambiar.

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
| DNS de Tailscale con AdGuard | Consultar, activar o retirar el filtrado remoto si se cumplen los [requisitos](#usar-adguard-desde-tailscale). |
| Acceso al panel de AdGuard | Elegir equipos y redes para la web HTTPS de forma independiente del DNS. |
| Salir | Cerrar el menú sin aplicar cambios. |

![Menú local de mantenimiento con las dos aplicaciones instaladas](https://github.com/jcastro/unifi-app-store/blob/main/docs/capturas/40-menu-local.png?raw=true)

## Acceso al panel de AdGuard

Después de elegir el alcance del DNS, el asistente muestra las redes locales de UniFi que reconoce para administración. **Intro** conserva el acceso actual. En una instalación nueva empieza con tu equipo y debes incluirlo para comprobar la conexión.

| Escribe | Resultado en el ejemplo |
| --- | --- |
| `?` | Muestra las IP vistas recientemente por el router y sus códigos. Si falta un equipo, escribe su IPv4. |
| `E1,E2` | Autoriza solo esas dos IP. Reserva las direcciones en DHCP porque el permiso sigue a la IP. |
| `1,E3` | Autoriza la primera red completa, incluidos equipos futuros, y un equipo de la segunda. |
| `1,2` | Autoriza las dos redes completas. Comprueba los prefijos antes de aceptar. |

La contraseña sigue siendo obligatoria. Las redes de invitados identificadas y las interfaces ambiguas quedan fuera del selector. El cortafuegos de UniFi puede seguir bloqueando el acceso entre redes.

![Selector de equipos y redes](https://github.com/jcastro/unifi-app-store/blob/main/docs/capturas/04c-acceso-panel.png?raw=true)

Abre `/data/ucg-fiber/current/abrir` y elige **Acceso al panel de AdGuard**. Pulsa Intro para conservar los permisos o escribe la selección completa que sustituirá a la anterior. Comprueba que mantienes acceso desde algún equipo y confirma con `APLICAR`. Solo se reinicia el panel HTTPS. La URL, la contraseña, el DNS y Tailscale se conservan.

Si quieres volver a una versión anterior a la 1.4.7, deja primero un único origen de la red de gestión, ya sea una IP o una subred.

Puedes probar el selector sin conectar con un router mediante `sh instalar.sh --demo-panel`.

## Selección, importación y reglas DNS

- Cada aplicación tiene su casilla. En catálogos grandes puedes buscar por nombre o categoría y escribir `*` para ver solo las marcadas. El selector se adapta a las consolas estrechas. Consulta [cómo integrar una aplicación](AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo).
- La [importación en una instalación nueva](AVANZADO.md) se limita a las listas de bloqueo y permitidos, las reescrituras y las reglas personales. Las actualizaciones mantienen la configuración de AdGuard que ya tienes en el gateway.
- El menú de diagnóstico muestra la cuota de consultas UDP de AdGuard para IPv4 si puede leerla. Si varios equipos comparten la misma cuota, avisa del riesgo de pérdida de respuestas. Conserva los valores de la instalación existente.
- Las reglas de DNS de las redes seleccionadas y de Tailscale usan cadenas propias con el prefijo `UCGF_`. Mantienen las restricciones de origen, destino y protocolo, y las reglas de UniFi conservan su prioridad. Con esto se evita añadir comentarios que UniFi intentaba interpretar continuamente como identificadores de reglas. Queda por verificar el registro de UniFi en el equipo físico.
- Si tienes las dos aplicaciones instaladas, la retirada desde el menú afecta a las dos y conserva los datos. Puedes desactivar el filtrado por separado o pausar Tailscale.

## Antes de cambiar desde la 1.4.4 o la 1.4.5

Esta revisión cierra el panel si AdGuard se detiene o no puede arrancar. Si el proceso termina de forma inesperada, el router empieza a retirar las reglas DNS del gestor sin esperar al siguiente control periódico. **Durante la recuperación, el DNS nativo de UniFi puede responder sin el filtrado de AdGuard.** El tiempo depende de la red y del equipo.

Pasar de la 1.4.4 o la 1.4.5 a esta revisión con AdGuard requiere reiniciar los servicios del gestor. Usa la consola desde la red local y reserva una ventana para la interrupción. Comprueba después el panel, el DNS y las conexiones de Tailscale.

Comprueba el número de versión en el menú antes de continuar. Mientras el repositorio sea privado, utiliza el comando temporal del propietario para descargar el gestor.

## Instalar con una línea desde Debug o SSH

**Mientras el repositorio sea privado**, usa un Mac con GitHub CLI conectado a una cuenta con acceso al repositorio. En Terminal ejecuta lo siguiente. El comando para pegar en el router quedará en el portapapeles. El router descargará el ZIP automáticamente.

```sh
gh api -H 'Accept: application/vnd.github.raw+json' repos/jcastro/unifi-app-store/contents/comando.py | python3 -IB - --copiar
```

Para elegir una versión concreta, abre [Releases](https://github.com/jcastro/unifi-app-store/releases) y descarga el archivo `UniFi-App-Store-<versión>.zip` y su `.sha256`. [Comprueba el ZIP](DISTRIBUCION.md#comprobar-el-archivo), descomprímelo y abre `Copiar-comando.command`. En Linux usa `python3 -IB comando.py` desde esa carpeta. Los enlaces **Source code** de GitHub contienen el código fuente.

El comando contiene un enlace temporal de descarga del ZIP privado. Quien tenga ese enlace podrá descargarlo mientras dure. Evita compartirlo, grabarlo o publicarlo. Si caduca, genera otro. El token de tu cuenta se queda en el ordenador.

**Solo si el repositorio y la versión se hacen públicos**, estará disponible esta línea sin GitHub CLI. Revisa antes el [script de entrada](install.sh).

```bash
( instalador=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.8/install.sh) && bash -c "$instalador" )
```

1. Abre tu consola local de UniFi Network. En Dispositivos, selecciona el gateway y abre **Ajustes → Debug**. También puedes usar SSH de la consola. No abras SSH desde Internet.
2. Pega **una sola línea** en la terminal del router. Si el gateway ya tiene la aplicación, verás las opciones de mantenimiento directamente.
3. En una instalación nueva marca cada aplicación que quieras y pulsa Intro. Si incluyes AdGuard y Debug no identifica la IP del ordenador, escribe la IP local del equipo desde el que administrarás el panel. El asistente localiza su red. Reserva esa IP en UniFi.
4. Elige el alcance del DNS. Puedes probar con tu equipo, elegir la red principal, indicar varias redes por número o mantener el servicio local. **Si vas a cubrir toda la LAN, elige esa red al instalar.** El modo de prueba limita también los permisos de AdGuard. Ampliarlos requiere preparar una instalación nueva. DHCP permanece intacto.
5. Comprueba el resumen y escribe `INSTALAR`. El router prueba los binarios en una red temporal aislada. El asistente registra los servicios seleccionados, habilita las actualizaciones diarias y verifica la instalación.
6. Si eliges Tailscale, puedes dejarlo pendiente, vincularlo o elegir las opciones avanzadas. Abre el enlace privado en tu navegador y aprueba el nodo en tu cuenta.
7. Si instalas AdGuard, al finalizar verás la URL HTTPS, el usuario `admin` y una contraseña aleatoria. Guárdala en un gestor de contraseñas. **Se muestra una sola vez**. La reinstalación conserva la cuenta existente sin recuperar ni revelar su contraseña original.
8. Abre el panel desde tu equipo. Prueba DNS y Site Manager antes de modificar el DHCP. Si utilizaste SSH temporal, puedes cerrarlo.

### Ejemplo de primera instalación

Supón que el router está en `192.168.1.1` y tu ordenador en `192.168.1.35`. Usa las direcciones reales de tu red.

| Pregunta | Para probar con un equipo |
| --- | --- |
| ¿Qué quieres instalar? | Marca cada casilla con Espacio y pulsa Intro. Con números, usa `1,2` e Intro para marcar ambas y vuelve a pulsar Intro. |
| IP del ordenador | Escribe `192.168.1.35`. Por SSH puede aparecer ya detectada. |
| ¿Quién usará AdGuard? | Pulsa Intro para limitarlo a tu equipo. Si quieres cubrir toda la LAN desde el principio, elige **Toda la red 1**. |
| Confirmación | Revisa la IP de origen y los puertos. Escribe `INSTALAR` para continuar. |
| Tailscale | Pulsa Intro para dejarlo sin vincular o elige una de las dos formas de [vincular el nodo](#elegir-las-funciones-de-tailscale). |
| Al terminar | Guarda el usuario y la contraseña y abre la URL indicada. En este ejemplo sería `https://192.168.1.1:13443/` si ese puerto está libre. |

La red 1 es la red del equipo con permiso para abrir el panel. Los permisos del panel se eligen por separado. Si cometes un error en una IP, nombre o lista de redes, puedes corregir ese campo. La opción de varias redes requiere incluir la red 1. Para seleccionar la principal y la tercera escribe `1,3`. Revisa siempre los nombres y los prefijos que ha detectado el asistente.

Si ya instalaste los programas y decides posponer Tailscale, elige **Dejar sin vincular**. Conserva la sesión hasta guardar la contraseña. Si pierdes la conexión, el menú no puede recuperar la contraseña original en texto claro.

## Opción desde un ordenador

Descomprime el ZIP completo. Con SSH temporal activo en la consola, abre `Instalar.command` en macOS o ejecuta `sh instalar.sh` en macOS o Linux. Esta ruta necesita Python 3.9 o posterior, OpenSSH y curl. Para AdGuard se utiliza bcrypt a través de `htpasswd` o la biblioteca del sistema en Linux. Revisa la huella SSH, confirma la IP sugerida y elige los componentes. El asistente por SSH puede comprobar el panel y el DNS desde ese cliente.

## Actualizaciones de las aplicaciones

El gestor consulta los canales estables oficiales cada 24 horas. Si encuentra versiones nuevas, comprueba los archivos y la arquitectura, ensaya la configuración de AdGuard y conserva la versión previa para recuperar el servicio si falla la comprobación de inicio. Hay una interrupción breve cuando se sustituyen los binarios. Una comprobación sin novedades mantiene los procesos en servicio. Si falla la consulta se vuelve a intentar después de una hora. Un cambio de versión principal requiere revisión.

Desde el menú **Actualizar aplicaciones y elegir frecuencia** puedes comprobar sin instalar, instalar ahora, activar el modo diario o pasar a manual. Las listas de AdGuard siguen su propia frecuencia. El gestor desactiva la sustitución del binario desde el panel de AdGuard y la actualización propia de Tailscale. Así mantiene las dos aplicaciones y sus sumas de comprobación en la misma versión. El panel permite gestionar listas, reglas, clientes y configuración. Las actualizaciones del instalador y de UniFi OS son independientes.

## Elegir las funciones de Tailscale

| Opción | Qué se activa |
| --- | --- |
| Dejar sin vincular | Se instala el servicio y queda pendiente de iniciar sesión. |
| Vincular ahora | Elige el nombre y aprueba el enlace en tu cuenta. El nodo queda conectado con entradas bloqueadas y sin anuncios. |
| Opciones avanzadas | Elige el nombre y si otros equipos de tu red Tailscale pueden iniciar conexiones. Si aceptas, puedes compartir una o varias LAN, ofrecer salida a Internet o mantener ambas funciones apagadas. |

Con el modo avanzado revisa el resumen antes de aprobar. Para compartir redes o salida debes escribir `ANUNCIAR`. Elige las redes por número. Comprueba los permisos y las aprobaciones en la [consola de Tailscale](https://login.tailscale.com/admin/machines). Una cuenta con aprobaciones automáticas puede activar un anuncio al instante. La salida permite a otros equipos autorizados navegar con la IP pública del gateway.

Al ejecutar el asistente de nuevo, entra en **Configuración de Tailscale**. Puedes cambiar el nombre, las entradas, las redes compartidas o la salida, retirar los anuncios o pausar y reanudar el nodo sin desvincularlo. Pausar interrumpe el acceso remoto. Gestiona estos cambios desde la LAN. El menú avanzado requiere Python 3.9 o posterior en el gateway.

Para comprobar la conexión utiliza `tailscale ping nombre-del-gateway` desde otro equipo de la misma cuenta. Una respuesta de diagnóstico no garantiza que tengas permiso para usar un servicio de la LAN. Consulta los [tipos de ping](https://tailscale.com/docs/reference/ping-types) y el [modo de red en espacio de usuario](https://tailscale.com/docs/reference/kernel-vs-userspace-routers).

### Usar AdGuard desde Tailscale

Si un cliente remoto consulta la IP de gestión del gateway a través de una subred anunciada, [Tailscale abre una conexión local](https://tailscale.com/docs/reference/kernel-vs-userspace-routers). Esa consulta puede llegar al DNS interno de UniFi aunque los clientes físicos ya reciban el filtrado de AdGuard.

1. Comprueba que instalaste las dos aplicaciones y activaste AdGuard para toda la LAN de gestión. Anuncia esa LAN, apruébala en Tailscale y confirma que el cliente remoto acepta la ruta.
2. Desde la LAN abre `/data/ucg-fiber/current/abrir`. Elige **DNS de Tailscale con AdGuard → Activar filtrado por Tailscale** y escribe `FILTRAR`. El cambio reinicia brevemente Tailscale y conserva la identidad del nodo.
3. En otro equipo conectado por Tailscale consulta la IP de gestión por UDP y TCP con los ejemplos de [verificación](#verificar-adguard-y-cambiar-dhcp). Comprueba el bloqueo y un dominio permitido. Confirma que el cliente utiliza el túnel. Si ambas redes tienen el mismo prefijo podría consultar un equipo de su red local.
4. Para desactivarlo, elige **Retirar este filtrado** y confirma con `RETIRAR`. Se mantienen las reglas de las LAN. Al retirar todo el DNS del puerto 53 también se elimina el filtrado remoto.

La opción viene desactivada. Solo cubre consultas al puerto 53 de esa IPv4. En AdGuard pueden aparecer agrupadas bajo la dirección del gateway. La opción mantiene los ajustes DNS de la cuenta y de UniFi. Revisa por separado [qué DNS usan los clientes con nodo de salida](https://tailscale.com/docs/reference/dns-in-tailscale) y los dispositivos con DNS privado. Si el filtro deja de estar disponible, la consulta puede volver al DNS nativo sin bloqueo.

### Si sustituyes otro router de Tailscale

1. Anota los prefijos aprobados del nodo anterior, su política de acceso y si ofrece salida a Internet. Mantén ese nodo disponible durante la validación. Cada equipo conserva su identidad y sus claves.
2. En **Opciones avanzadas**, selecciona solo las redes necesarias. El gateway mantiene el DNS y las rutas de UniFi. La aceptación de DNS y rutas de otros nodos, Tailscale SSH y la gestión del cortafuegos por Tailscale quedan desactivadas.
3. En [Machines](https://login.tailscale.com/admin/machines) abre el menú del gateway. En **Edit subnet routes** marca los prefijos y guarda. En **Edit exit node** permite la salida si la pediste. Revisa también la [caducidad de la clave](https://tailscale.com/docs/features/access-control/key-expiry). Desactivarla evita el vencimiento pero mantiene válido el acceso hasta revocarlo.
4. En **Estado y diagnóstico** revisa la ruta principal y la aprobación de salida. Si dos equipos ofrecen el mismo prefijo, comprueba [cómo selecciona Tailscale la ruta](https://tailscale.com/docs/features/route-selection). Desde otra red, prueba un servicio de la LAN por su IP real.
5. Si un cliente utilizaba el nodo de salida anterior, elige el nuevo por su nombre en ese cliente. Comprueba navegación, DNS y acceso local. La aprobación de salida incluye IPv4 e IPv6. Cada protocolo necesita conectividad en el gateway.
6. Detén el nodo anterior cuando termines las comprobaciones y conserva una forma de volver a arrancarlo. Verifica los clientes de nuevo. Si el equipo anterior tiene arranque automático, puede volver a aparecer tras un reinicio de su servidor.

## Qué cambia en la red

| Componente | Comportamiento |
| --- | --- |
| DNS de los clientes | Solo procesa solicitudes IPv4 por UDP y TCP al puerto 53 del router en las redes y orígenes elegidos. Las políticas nativas previas tienen prioridad. Los clientes con DNS manual, IPv6 o DNS cifrado pueden seguir otra ruta. |
| DNS interno del router | Se mantiene el servicio de UniFi. AdGuard escucha en un puerto alternativo desde 1053. Si falla la comprobación de filtrado local, el supervisor retira sus reglas. En ese caso el DNS nativo puede resolver sin aplicar las listas de AdGuard. |
| DHCP | El asistente conserva DHCP, las reservas y el DNS anunciado. Puedes migrar una red cuando termines las comprobaciones. |
| Panel | HTTPS directo en la IP de gestión, normalmente en el puerto 13443. Usa la URL exacta que imprime el asistente y compara la huella SHA-256 antes de acceder al certificado local. El HTTP interno solo escucha en loopback. |
| Tailscale | Usa el [modo de red en espacio de usuario](https://tailscale.com/kb/1112/userspace-networking). Mantiene desactivados Tailscale SSH, la gestión de Netfilter y la aceptación de DNS y rutas. Inicialmente bloquea conexiones entrantes. Aprobar anuncios puede dar acceso a otros dispositivos de la red. |
| Site Manager | Se comparan la salida HTTPS, la conexión TCP 8883, las rutas predeterminadas, reglas de selección y configuración del resolver. Estos indicadores son parciales. Abre [Site Manager](https://unifi.ui.com/) y confirma el estado y la navegación de tu consola. Consulta la [guía de gestión remota de Ubiquiti](https://help.ui.com/hc/en-us/articles/115012240067-Enabling-UniFi-Remote-Management). |

En una red de invitados el asistente solo crea el permiso adicional si detecta una regla nativa que ya acepta DNS. El permiso queda restringido al origen elegido, la interfaz y las conexiones dirigidas originalmente a esa IP del gateway en el puerto 53. Si detecta una política ambigua, se detiene. Comprueba el aislamiento de invitados, tus dominios internos, las políticas de filtrado y las VPN antes de extender el uso.

## Verificar AdGuard y cambiar DHCP

En el equipo autorizado, sustituye la IP de ejemplo por la del router en tu red.

```sh
dig @192.168.1.1 ucg-block.test A +short
dig @192.168.1.1 ucg-block.test A +tcp +short
dig @192.168.1.1 example.org A +short
dig @192.168.1.1 unifi.ui.com A +short
```

Las dos primeras consultas deben devolver `0.0.0.0`. Conserva la regla de control `ucg-block.test`. Las otras deben devolver direcciones utilizables. Comprueba que cada consulta aparece en el registro de AdGuard. Repite desde **un cliente en cada red**. El asistente solo hace la prueba externa desde tu ordenador.

- El modo de prueba limita AdGuard a un cliente y permite comprobar su comportamiento apuntando manualmente a la IP del router. Antes de migrar una LAN completa, tanto los clientes permitidos en AdGuard como el alcance del puerto 53 deben incluir esa red. Consulta la [guía avanzada](AVANZADO.md).
- Si elegiste toda una red y las comprobaciones pasan, en UniFi Network abre la configuración de esa red. En DHCP, configura como único servidor DNS la IP de su propio gateway. No modifiques la WAN. Renueva primero un equipo de prueba. Los demás irán recibiendo el cambio al renovar su concesión. [Guía de DNS de UniFi](https://help.ui.com/hc/en-us/articles/17484948645015-UniFi-DNS-Troubleshooting-Guide).
- Si una regla de contenido de UniFi, una VPN o un DNS privado del dispositivo cambian el recorrido, verifica qué servidor recibió la consulta antes de anunciar el DNS a más equipos.

## Reinicios, actualizaciones y recuperación

El estado reside en `/data/ucg-fiber`. Los servicios se registran en systemd y comprueban las versiones al arrancar. Si cambia la IP o la interfaz, el DNS gestionado requiere revisión. El supervisor comprueba las direcciones, las zonas y el bloqueo local. Si AdGuard deja de responder pero su proceso sigue activo, la detección depende de los controles periódicos. Una caída del proveedor DNS externo después de instalar podría pasar inadvertida.

### Reinicio normal

Los servicios elegidos deben arrancar solos. Comprueba la URL del panel, el DNS y Site Manager cuando UniFi haya terminado de arrancar.

### Actualizar este proyecto

Ejecuta el comando de la versión nueva y selecciona **Actualizar conservando selección y datos**. Se mantienen los programas elegidos y los datos. Desde 1.4.1 puedes actualizar solo el gestor entre versiones compatibles de la serie 1.4 sin reiniciar los servicios. El instalador comprueba que coincidan los binarios, las unidades de arranque, la arquitectura y el programa de red. En 1.4.2 el componente opcional de DNS por Tailscale se entrega inactivo. Si hay otros cambios, reserva una ventana para la interrupción. Un paquete idéntico solo vuelve a comprobar los servicios.

El gestor conserva una versión anterior y una copia de la configuración de AdGuard para volver atrás. Si se interrumpió la actualización, usa primero **Reparar**. Cuando hayas arrancado el menú desde una descarga nueva, la recuperación utilizará el código incluido en ese paquete. El historial y la identidad de Tailscale quedan fuera de esa instantánea. Para recuperarla, elige **Volver a la versión anterior** y confirma con `VOLVER`. Esta operación reinicia los servicios y recupera también los ajustes de AdGuard de la copia.

### Actualizar UniFi

El firmware puede borrar las unidades de arranque. Si ya hay un mecanismo compatible de UniFi Common habilitado, se añade un archivo de recuperación en `/data/on_boot.d`. El asistente no instala ese mecanismo. Si se conservan los datos y las versiones siguen admitidas, vuelve a ejecutar el asistente y elige **Reparar**. Con versiones desconocidas, espera a una versión del instalador probada con ellas. La restauración automática en futuras versiones de UniFi no está garantizada.

### Ante un problema

| Situación | Qué hacer |
| --- | --- |
| Se cortó la corriente durante una actualización | Abre la consola local. Si el gestor era anterior a 1.4.4, pega el comando de la versión nueva para usar su recuperación. Elige **Reparar** y confirma con `REPARAR`. El proceso puede reiniciar las aplicaciones. Comprueba la versión activa, el DNS y el panel antes de actualizar de nuevo. |
| El enlace privado caducó | Genera otro comando en el ordenador. El ZIP se comprueba antes de abrirlo. |
| Ya existe una instalación | Abre **Estado y diagnóstico**. Puedes volver al menú incluso sin Internet. |
| Un puerto está ocupado | Utiliza la URL que aparece al final. Las actualizaciones mantienen los puertos que se eligieron al instalar. |
| El panel funciona, pero ha fallado la prueba DNS | Si el asistente retiró las reglas, revisa las listas y servidores DNS en AdGuard. Abre el menú y elige **Activar el DNS de las redes ya configuradas**. Confirma los orígenes con `ACTIVAR`. |
| Otro equipo no puede abrir el panel | Comprueba la IP de origen indicada al terminar. Revisa **Acceso al panel de AdGuard** en el menú. |
| Tailscale está pendiente | En el menú elige **Configuración de Tailscale** y completa la vinculación. |

Accede localmente por IP. Devuelve primero el DNS anterior a DHCP y renueva un cliente. Retira las reglas del puerto 53 o elige Desinstalar. Esta última opción conserva los datos y la identidad de Tailscale. Si se pierde `/data`, necesitarás una copia independiente.

## Documentación

- [Compatibilidad y límites](COMPATIBILIDAD.md)
- [Pruebas realizadas y cómo repetirlas](PRUEBAS.md)
- [Opciones avanzadas y recuperación por terminal](AVANZADO.md)
- [Dependencias y distribución](DISTRIBUCION.md)

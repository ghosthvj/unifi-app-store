# UniFi App Store

**1.3.0 · AdGuard Home y Tailscale para gateways UniFi**  
UniFi OS 6.0.19 y Network 11.1.61 instalado en el gateway.

Este asistente instala AdGuard Home, Tailscale o ambos. Se ejecuta en tu ordenador y utiliza SSH para gestionar el gateway. Permite probar el filtrado con un solo ordenador antes de cambiar el DNS de una red completa.

> Proyecto comunitario independiente. Ubiquiti advierte de que los cambios por consola fuera del uso previsto pueden afectar a la garantía. Consulta sus [condiciones](https://ui.com/eula/?direct=true) y la [guía de acceso a consola](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH). Guarda una copia de UniFi y apunta el DNS actual antes de empezar. Ten acceso local al router, incluso si se pierde Internet.

## Instalar

1. Descomprime la carpeta completa. Necesitas macOS o Linux, Python 3.9 o posterior, OpenSSH y curl. Para AdGuard se utiliza `htpasswd` con bcrypt. En Debian o Ubuntu lo proporciona `apache2-utils`.
2. Desde un ordenador en la red local, habilita temporalmente el SSH **de la consola**. Mantén cerrado el acceso desde Internet. Comprueba la huella al conectar por primera vez.
3. En macOS abre **Instalar.command**. En Linux o desde Terminal en macOS, abre la carpeta y ejecuta `sh instalar.sh`. Si has descargado el ZIP de Internet, comprueba antes la suma publicada y revisa el código.
4. Confirma la IP sugerida o introduce otra IP y el puerto SSH. Por ejemplo, `192.168.1.1:2222`. Elige ambos programas, solo AdGuard o solo Tailscale.
5. Con AdGuard, elige el alcance del filtrado. Para empezar recomendamos **solo este ordenador**. Para una instalación definitiva puedes elegir la LAN principal o varias redes por número. Comprueba los prefijos y las interfaces. El panel HTTPS se limita al ordenador de administración. Reserva su IP en UniFi.
6. Revisa el resumen. Escribe `INSTALAR` para iniciar el ensayo aislado y la instalación. Si elegiste AdGuard, elige una contraseña exclusiva para `admin` de 12 a 72 bytes. Las contraseñas no aparecen mientras escribes.
7. Si elegiste Tailscale, puedes dejarlo pendiente, vincularlo con el enlace que aparece en tu terminal o elegir las opciones avanzadas de conexión, subredes y salida a Internet. El enlace de acceso es privado. Evita mostrarlo en grabaciones.
8. Vuelve a abrir el asistente para consultar el estado o reparar. El panel HTTPS y los servicios siguen disponibles con SSH cerrado.

El asistente descarga en el ordenador los archivos oficiales de [AdGuard Home v1.0.3](https://github.com/AdguardTeam/AdGuardHome/releases/tag/v1.0.3) y [Tailscale 1.106.6](https://pkgs.tailscale.com/stable/) que correspondan a tu selección y arquitectura. Comprueba sus huellas SHA-256 antes de ejecutarlos. Las listas de filtros son contenidos actualizables que se obtienen por HTTPS. La instalación sencilla usa AdGuard DNS filter, 4 MiB de caché y registro de consultas en memoria.

## Elegir las funciones de Tailscale

| Opción | Qué se activa |
| --- | --- |
| Dejar sin vincular | Se instala el servicio y queda pendiente de iniciar sesión. |
| Vincular ahora | Elige el nombre y aprueba el enlace en tu cuenta. El nodo queda conectado con entradas bloqueadas y sin anuncios. |
| Opciones avanzadas | Elige el nombre y si otros equipos de tu red Tailscale pueden iniciar conexiones. Si aceptas, puedes compartir una o varias LAN, ofrecer salida a Internet o mantener ambas funciones apagadas. |

Con el modo avanzado revisa el resumen antes de aprobar. Para compartir redes o salida debes escribir `ANUNCIAR`. Elige las redes por número. Comprueba los permisos y las aprobaciones en la [consola de Tailscale](https://login.tailscale.com/admin/machines). Una cuenta con aprobaciones automáticas puede activar un anuncio al instante. La salida permite a otros equipos autorizados navegar con la IP pública del gateway.

Al ejecutar el asistente de nuevo, entra en **Configuración de Tailscale**. Puedes cambiar el nombre, las entradas, las redes compartidas o la salida, retirar los anuncios o pausar y reanudar el nodo sin desvincularlo. Pausar interrumpe el acceso remoto. Gestiona estos cambios desde la LAN. El menú avanzado requiere Python 3.9 o posterior en el gateway.

Para comprobar la conexión utiliza `tailscale ping nombre-del-gateway` desde otro equipo de la misma cuenta. Una respuesta de diagnóstico no garantiza que tengas permiso para usar un servicio de la LAN. Consulta los [tipos de ping](https://tailscale.com/docs/reference/ping-types) y el [modo de red en espacio de usuario](https://tailscale.com/docs/reference/kernel-vs-userspace-routers).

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

El estado reside en `/data/ucg-fiber`. Los servicios se registran en systemd y comprueban las versiones al arrancar. Si cambia la IP o la interfaz, el DNS gestionado requiere revisión. El supervisor comprueba las direcciones, las zonas y el bloqueo local. Una caída del proveedor DNS externo después de instalar podría pasar inadvertida.

### Reinicio normal

Los servicios elegidos deben arrancar solos. Comprueba la URL del panel, el DNS y Site Manager cuando UniFi haya terminado de arrancar.

### Actualizar este proyecto

Descarga y comprueba la nueva carpeta y ejecuta el asistente. Selecciona Actualizar. Se mantienen los servicios elegidos y los datos. El gestor conserva una versión anterior y una copia de la configuración de AdGuard para volver atrás. El historial y la identidad de Tailscale no forman parte de esa instantánea.

### Actualizar UniFi

El firmware puede borrar las unidades de arranque. Si ya hay un mecanismo compatible de UniFi Common habilitado, se añade un archivo de recuperación en `/data/on_boot.d`. El asistente no instala ese mecanismo. Si se conservan los datos y las versiones siguen admitidas, vuelve a ejecutar el asistente y elige **Reparar**. Con versiones desconocidas, espera a una versión del instalador probada con ellas. La restauración automática en futuras versiones de UniFi no está garantizada.

### Ante un problema

Accede localmente por IP. Devuelve primero el DNS anterior a DHCP y renueva un cliente. Retira las reglas del puerto 53 o elige Desinstalar. Esta última opción conserva los datos y la identidad de Tailscale. Si se pierde `/data`, necesitarás una copia independiente.

## Documentación

- [Compatibilidad y límites](COMPATIBILIDAD.md)
- [Pruebas realizadas y cómo repetirlas](PRUEBAS.md)
- [Opciones avanzadas y recuperación por terminal](AVANZADO.md)
- [Dependencias y distribución](DISTRIBUCION.md)


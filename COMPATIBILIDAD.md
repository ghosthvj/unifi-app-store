# Compatibilidad de UniFi Gateway 1.4.10

El equipo físico utilizado fue un **UCG Fiber ARM64** con UniFi OS **6.0.19** y UniFi Network **11.1.61** local. El asistente contrasta cada consola con sus requisitos. Coincidir en las dos versiones es insuficiente para certificar otros modelos o topologías.

| Control | Requisito |
| --- | --- |
| Sistema | Gateway UniFi con Linux, Bash, systemd, acceso a Debug o SSH y Network instalado localmente. Se aceptan sufijos de compilación numéricos. |
| Arquitectura | Binarios Linux little-endian ARM64, ARMv7 y x86-64. El asistente verifica la huella SHA-256 y la cabecera ELF. |
| Almacenamiento | `/data` escribible y ejecutable. El control de instalación exige al menos 240 MiB libres incluso después de preparar el paquete. Deja espacio adicional para los archivos temporales, filtros, estado y versión anterior. |
| Memoria | Al menos 360 MiB disponibles al instalar. Para repetir el ensayo con servicios activos se requieren 440 MiB. Límites configurados de 230 MiB para AdGuard, 192 MiB para Tailscale y 52 MiB para el panel. El soporte real depende de los cgroups. |
| Puertos | Deben quedar puertos libres para los servicios elegidos. La búsqueda automática contempla 128 candidatos por puerto. Un puerto manual ocupado detiene la operación. |
| Panel | Python 3.9 o posterior, una IPv4 privada de gestión inequívoca y zonas LAN o CUSTOM reconocidas. Hasta 64 orígenes IPv4 entre /16 y /32 en 16 interfaces contando la de gestión. OpenSSL y activación de sockets de systemd. Conviene conservar la reserva DHCP del cliente. El certificado local dura un año. El estado avisa con 30 días de antelación. |
| DNS de red | Python 3.9 o posterior en el gateway, iptables y cadenas de zonas de UniFi reconocidas. De 1 a 16 interfaces IPv4 locales distintas. Se excluyen túneles habituales, interfaces con salida predeterminada y redes ambiguas. |
| Redirección | Orígenes IPv4 entre /16 y /32 dentro de la red elegida. Una LAN mayor permite acotar un cliente o una subred. Se rechazan prefijos solapados y direcciones de red, broadcast o gateway como clientes individuales. |
| Clientes con otros DNS | DNS cifrado, IPv6 y servidores ajenos al router siguen su propio recorrido. Las políticas anteriores de filtrado de UniFi tienen prioridad. |
| Tailscale | Se comprueba que no haya otro daemon de Tailscale en el propio gateway al incluir ese componente. Un nodo independiente en otro equipo puede seguir funcionando. |
| DNS de Tailscale con AdGuard | Opcional. Requiere las dos aplicaciones, una LAN de gestión IPv4 privada entre /16 y /30 que no sea de invitados, cobertura completa de esa red y su anuncio en Tailscale. Requiere `setpriv`, el grupo numérico 60441 libre, soporte para el módulo `owner` y la salida NAT reconocida de UniFi. El asistente verifica las condiciones antes de activar la integración. |

## Dónde detenerse

- Si necesitas que ninguna consulta salga sin filtrar, revisa la política de respaldo antes de instalar. Al fallar AdGuard, el gestor deja que UniFi atienda el DNS. Depende de que el DNS nativo funcione por separado y tenga servidores independientes de AdGuard.
- Si el router requiere Network externo, solo usa IPv6, tiene una arquitectura desconocida, carece de systemd o tiene otra versión, no fuerces la instalación modificando el identificador de modelo.
- Con varias WAN, VLAN, VPN, redes superpuestas, reglas de bloqueo propias o portales cautivos, revisa los orígenes permitidos y prueba cada red por separado. El asistente puede rechazar una configuración compleja aunque funcione con una adaptación manual.
- La IP de administración debe estar en la red local desde la que se ejecuta el asistente de AdGuard. Un salto SSH, una VPN o un proxy pueden cambiar la IP observada por la consola.
- Si quieres anunciar una subred de Tailscale, comprueba los solapamientos con redes remotas y Site Magic. Su modo en espacio de usuario tiene [diferencias respecto al enrutamiento del núcleo](https://tailscale.com/docs/reference/kernel-vs-userspace-routers).
- Las versiones futuras del firmware pueden modificar rutas de archivos, zonas, systemd y mecanismos de restauración. Si una nueva versión de Network se instala mientras un servicio está en marcha, la comprobación de inicio se realizará en el próximo arranque de ese servicio.

## Qué conviene comprobar antes de usarlo a diario

1. Abre el panel local de UniFi y la consola desde [Site Manager](https://unifi.ui.com/). Confirma la conectividad desde fuera de tu LAN cuando sea posible.
2. Prueba los nombres internos, la resolución pública, las listas y cada red de invitados. Revisa las excepciones propias de tu red.
3. Verifica DHCP, Wi-Fi, servicios de cámaras, VLAN, VPN entre sedes y políticas de rutas que utilices. La comparación automática es parcial.
4. Observa memoria disponible, intercambio, CPU, temperatura y latencia durante 24 a 48 horas, incluida una actualización de listas.
5. Con el DNS anterior disponible y una ventana de mantenimiento, prueba un reinicio de tu modelo y revisa el estado. Consulta [las pruebas realizadas](PRUEBAS.md).

# Qué cambia en el router

[Cómo empezar](../README.md#cómo-empezar) · [Qué hacer si algo falla](recuperacion.md) · [Pruebas realizadas](../PRUEBAS.md)

## Antes de pegar el comando

**Debug** está en **UniFi Network → Dispositivos → tu gateway → Ajustes → Debug**. Con UniFi OS operativo y permisos de administración puedes entrar sin habilitar SSH. Lee el aviso de Ubiquiti. Si la línea se corta, cancela con **Ctrl+C**. [Ubiquiti desaconseja pegar comandos largos en Debug](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH).

El instalador usa permisos de administrador. Guarda una copia de UniFi, la IP de gestión y el DNS anterior. Usa una versión de confianza y comprueba su [suma SHA-256](../DISTRIBUCION.md#comprobar-el-archivo). La huella comprueba que has recibido el archivo previsto. Si alguien controlara tanto la descarga como su huella, esa comprobación sería insuficiente. Mantén en privado la contraseña de AdGuard, el enlace de autorización de Tailscale y cualquier enlace temporal de descarga.

## Archivos y accesos

| Componente | Efecto |
| --- | --- |
| [Gestor](../gateway/manage) | Guarda datos y versiones en `/data/ucg-fiber` y crea unidades `ucgf-*` en `/etc/systemd/system`. Si existe el arranque compatible de UniFi Common, añade `/data/on_boot.d/61-ucg-fiber.sh`. |
| Cuenta del router | El instalador no cambia la contraseña de root, las claves de acceso ni la configuración de SSH. La cuenta `admin` que genera pertenece a AdGuard. |
| [Panel HTTPS](../panel_access.py) | El servidor interno escucha en la dirección local del sistema. El acceso HTTPS se limita a las interfaces y orígenes elegidos. Empieza por una sola IP y comprueba la huella del certificado. |
| [DNS de AdGuard](../gateway/lan.py) | Añade reglas para las consultas que los clientes elegidos envían al gateway. El instalador conserva DHCP y los servidores DNS del propio router. El respaldo de UniFi necesita un DNS independiente que funcione. |
| [Tailscale](tailscale.md) | La propuesta inicial no comparte subredes ni ofrece salida a Internet y mantiene Tailscale SSH desactivado. Al compartir una LAN revisa [qué usuarios y equipos pueden acceder](https://tailscale.com/docs/features/subnet-routers). |
| [Nuevos servicios locales](../AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo) | Solo se empaquetan los que se registran en el proyecto. El proceso de la aplicación usa una cuenta temporal sin privilegios, aislamiento de red y límites de recursos. |

## Después de instalar

1. Comprueba el panel desde un equipo autorizado y otro excluido. Verifica el DNS y [Site Manager](https://unifi.ui.com/) antes de extender el filtrado.
2. Revisa las redirecciones de puertos y las reglas WAN que ya tuvieras. El gestor no configura una redirección desde Internet hacia el DNS, el panel o SSH. Tailscale puede usar UDP para conectar dispositivos autorizados. [Cómo se conecta Tailscale](https://tailscale.com/docs/reference/faq/firewall-ports).
3. Si activaste SSH para instalarlo, desactívalo al terminar si ya no lo necesitas. Si falla el DNS, entra por la IP local y sigue la [guía de recuperación](recuperacion.md). Desinstalar conserva los datos y la identidad de Tailscale. Si retiras el router definitivamente, revisa también los equipos autorizados en tu cuenta.

# UniFi App Store

[![Pruebas del instalador](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml/badge.svg?branch=main&event=push)](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml)

Instala **AdGuard Home**, **Tailscale** o ambos en tu router UniFi. [Versión 1.4.11 en pruebas](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.11).

## Cómo empezar

Necesitas [UniFi OS 6.0.19 y Network 11.1.61 en el router](COMPATIBILIDAD.md). Guarda una copia de UniFi. Los cambios por consola pueden afectar a la garantía.

**[unifi.jonatancastro.com](https://unifi.jonatancastro.com/)** es el enlace permanente. Mientras no haya una versión estable, muestra un aviso y termina sin instalar. Para las versiones en pruebas sigue los pasos privados de abajo.

Cuando haya una estable, abre **UniFi Network → Dispositivos → tu router → Ajustes → Debug**. Revisa [el comando que se ejecutará](https://unifi.jonatancastro.com/install.sh), pega esta línea y continúa en el paso 3.

```sh
curl -fsS https://unifi.jonatancastro.com | bash
```

[Cómo se publica y se comprueba la última estable](https://github.com/jcastro/unifi-app-store/blob/main/canal/README.md)

### 1. Genera el comando en el Mac

Abre **Terminal** con Python 3.9 o posterior y [GitHub CLI](https://cli.github.com/). Inicia sesión con `gh auth login` si hace falta. Usa una cuenta con acceso al repositorio privado.

```sh
gh api -H 'Accept: application/vnd.github.raw+json' repos/jcastro/unifi-app-store/contents/comando.py | python3 -IB - --copiar
```

Cuando aparezca **Comando temporal copiado**, pasa al router. No compartas ni grabes el comando.

### 2. Pégalo en el router

Desde la red local, abre **UniFi Network → Dispositivos → tu router → Ajustes → Debug**. Funciona con UniFi OS activo y sin habilitar SSH. Acepta el aviso si estás de acuerdo. Pega con **⌘V**, revisa la línea y pulsa **Intro**. [Ubiquiti desaconseja pegar comandos largos en Debug](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH). Si la línea se corta, cancela con **Ctrl+C** y usa SSH local.

### 3. Elige qué instalar

Usa **↑ ↓** para moverte, **Espacio** para marcar y **Intro** para continuar.

Pulsa **Intro** una vez por aplicación para aceptar las propuestas. Si eliges las dos, primero configuras **AdGuard Home · Aplicación 1 de 2** y luego **Tailscale · Aplicación 2 de 2**.

- **AdGuard Home** filtra solo las consultas de tu equipo al router. Solo ese equipo abre el panel. Si te pide la IP local, escribe la de tu ordenador. Para filtrar toda esta red, elige **2** desde el principio. Ampliar el filtrado requiere reinstalar.
- **Tailscale** te pedirá vincular el router al terminar, sin compartir redes. Elige **1** para dejarlo pendiente.

Para personalizar una aplicación, elige **3 · Opciones avanzadas** en su pantalla. Revisa el resumen y escribe `INSTALAR`. Si elegiste vincular Tailscale, abre el enlace privado y aprueba el router.

### 4. Comprueba que funciona

- **Panel de AdGuard** · Guarda la contraseña de `admin`. Solo aparece una vez. Abre la URL HTTPS indicada desde el Mac y [comprueba la huella](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#8-guarda-la-contraseña-y-abre-el-panel).
- **Filtro de AdGuard** · Prueba `dig @192.168.1.1 ucg-block.test +short` en el Mac, sustituyendo la IP de ejemplo por la del router. Debe devolver `0.0.0.0`. Para usar el filtro, configura la IP del router como DNS del Mac.
- **Tailscale** · Si lo vinculaste, comprueba que aparece conectado en [Machines](https://login.tailscale.com/admin/machines).

Antes de [cambiar el DNS de la red](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#9-prueba-antes-de-cambiar-dhcp), comprueba que puedes navegar y abrir [Site Manager](https://unifi.ui.com/).

¿Quieres practicar? Descomprime el ZIP de la versión y ejecuta `sh instalar.sh --demo-asistente` en esa carpeta. Usa datos de ejemplo y termina sin instalar nada. Para ensayar con una tercera aplicación, ejecuta `sh instalar.sh --demo-asistente 3`.

## Opciones del menú

Si ya está instalado, vuelve al menú desde **Debug o SSH en el router**.

```sh
/data/ucg-fiber/current/abrir
```

[Menú y actualizaciones](https://github.com/jcastro/unifi-app-store/blob/main/docs/mantenimiento.md#1-vuelve-al-menú-instalado) · [Configurar Tailscale](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md) · [Recuperar o desinstalar](https://github.com/jcastro/unifi-app-store/blob/main/docs/recuperacion.md)

[Guía con capturas](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) · [Linux y otras formas de instalación](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#1-abre-la-consola-y-pega-la-línea) · [Añadir una aplicación](AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo) · [Historial](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Pruebas](PRUEBAS.md) · [Código del instalador](https://github.com/jcastro/unifi-app-store/blob/v1.4.11/install.sh)

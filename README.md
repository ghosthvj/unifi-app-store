# UniFi App Store

Instala **AdGuard Home**, **Tailscale** o ambos en tu router UniFi. [Versión 1.4.8 en pruebas](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.8).

## Cómo empezar

Necesitas [UniFi OS 6.0.19 y Network 11.1.61 en el router](COMPATIBILIDAD.md). Guarda una copia de UniFi. Los cambios por consola pueden afectar a la garantía.

### 1. Genera el comando en el Mac

Abre **Terminal** con Python 3.9 o posterior y [GitHub CLI](https://cli.github.com/). Inicia sesión con `gh auth login` si hace falta. Usa una cuenta con acceso al repositorio privado.

```sh
gh api -H 'Accept: application/vnd.github.raw+json' repos/jcastro/unifi-app-store/contents/comando.py | python3 -IB - --copiar
```

Cuando aparezca **Comando temporal copiado**, pasa al router. No compartas ni grabes el comando.

### 2. Pégalo en el router

Desde la red local, abre **UniFi Network → Dispositivos → tu router → Ajustes → Debug**. Pega con **⌘V** y pulsa **Intro**. También puedes usar SSH local.

### 3. Elige qué instalar

Usa **↑ ↓** para moverte, **Espacio** para marcar y **Intro** para continuar.

| Cuando aparezca… | Qué hacer |
| --- | --- |
| AdGuard | Indica la IP local del Mac si te la pide. Elige **Solo este ordenador para probar** y pulsa **Intro** en **Acceso al panel**. |
| Resumen | Revisa la selección y escribe `INSTALAR`. |
| Tailscale | Elige **2** para vincular sin anunciar rutas. Confirma el nombre y abre el enlace de autorización. Con **1** lo dejas pendiente. |

**Si quieres filtrar toda la red**, [elígela durante la instalación](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#4-decide-quién-usará-el-dns). Ampliar la prueba requiere reinstalar. El asistente conserva DHCP.

### 4. Comprueba que funciona

- **Panel de AdGuard** · Guarda la contraseña de `admin`. Solo aparece una vez. Abre la URL HTTPS indicada desde el Mac y [comprueba la huella](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#8-guarda-la-contraseña-y-abre-el-panel).
- **Filtro de AdGuard** · Prueba `dig @192.168.1.1 ucg-block.test +short` en el Mac, sustituyendo la IP de ejemplo por la del router. Debe devolver `0.0.0.0`. Para usar el filtro, configura la IP del router como DNS del Mac.
- **Tailscale** · Si lo vinculaste, comprueba que aparece conectado en [Machines](https://login.tailscale.com/admin/machines).

Antes de [cambiar el DNS de la red](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#9-prueba-antes-de-cambiar-dhcp), comprueba que puedes navegar y abrir [Site Manager](https://unifi.ui.com/).

## Opciones del menú

Si ya está instalado, vuelve al menú desde **Debug o SSH en el router**.

```sh
/data/ucg-fiber/current/abrir
```

[Menú y actualizaciones](https://github.com/jcastro/unifi-app-store/blob/main/docs/mantenimiento.md#1-vuelve-al-menú-instalado) · [Configurar Tailscale](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md) · [Recuperar o desinstalar](https://github.com/jcastro/unifi-app-store/blob/main/docs/recuperacion.md)

[Guía con capturas](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) · [Linux y otras formas de instalación](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#1-abre-la-consola-y-pega-la-línea) · [Historial](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Pruebas](PRUEBAS.md) · [Código del instalador](https://github.com/jcastro/unifi-app-store/blob/v1.4.8/install.sh)

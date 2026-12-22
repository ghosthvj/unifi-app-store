# UniFi App Store

[![Pruebas del instalador](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml/badge.svg?branch=main&event=push)](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml) · [v1.4.11 en pruebas](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.11)

Instala y gestiona aplicaciones directamente en tu router UniFi. **Elige una o varias** y configúralas una a una con el asistente.

**[Cómo empezar](#cómo-empezar)** · [Guía con capturas](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) · [Volver al menú](#opciones-del-menú)

## Catálogo · 2 apps disponibles

| Aplicación | Tipo | ¿Qué puedes hacer? |
| --- | --- | --- |
| 🛡️ [**AdGuard Home**](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#4-decide-quién-usará-el-dns) | DNS | Bloquear anuncios y rastreadores en un equipo o en redes completas. |
| 🔗 [**Tailscale**](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md) | VPN | Acceder a tu red desde fuera de casa o usar el router como nodo de salida. |

En futuras versiones se podrán añadir más aplicaciones. [Propón una app](https://github.com/jcastro/unifi-app-store/issues/new?title=Propuesta+de+app+%C2%B7+) o descubre [cómo añadirla al catálogo](AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo).

## Cómo empezar

Necesitas [UniFi OS 6.0.19 y Network 11.1.61 en el router](COMPATIBILIDAD.md). Guarda una copia de UniFi. Los cambios por consola pueden afectar a la garantía.

### 1. Abre la consola del router

Desde tu red local, abre **UniFi Network → Dispositivos → tu router → Ajustes**. Baja hasta **Debug** y acepta el aviso si estás de acuerdo. Puedes usarlo sin activar SSH.

### 2. Pega el comando

Pega la línea en **la consola del router**. El router descarga [el instalador 1.4.11 en pruebas](https://github.com/jcastro/unifi-app-store/blob/v1.4.11/install.sh) sin que tengas que iniciar sesión en GitHub.

```sh
( instalador=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.11/install.sh) && bash -c "$instalador" )
```

Comprueba que la línea termina en `"$instalador" )` y pulsa **Intro**. Si está cortada, cancela con **Ctrl+C** y usa una sesión SSH local. [Ayuda de Ubiquiti sobre Debug y SSH](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH).

Si aparece **Hay una instalación**, entrarás en el [menú de mantenimiento](https://github.com/jcastro/unifi-app-store/blob/main/docs/mantenimiento.md#3-comprueba-qué-pasa-si-repites-el-comando).

### 3. Elige qué instalar

<kbd>↑</kbd> <kbd>↓</kbd> Moverte · <kbd>Espacio</kbd> Marcar o desmarcar · <kbd>Intro</kbd> Continuar

<details>
<summary>Ver el selector y cómo elegir con números si no funcionan las flechas</summary>

![Ejemplo del selector con AdGuard Home y Tailscale marcadas en una versión anterior](https://raw.githubusercontent.com/jcastro/unifi-app-store/main/docs/capturas/01d-selector-ambas.png)

Si no funcionan las flechas, escribe `1` para AdGuard, `2` para Tailscale o `1,2` para ambas. Pulsa **Intro** para marcar y otra vez para continuar.

</details>

El asistente muestra solo las aplicaciones que has marcado, en el orden del catálogo.

- Para **AdGuard Home**, indica la IPv4 del ordenador desde el que abrirás el panel. Pulsa **Intro** para filtrar solo sus consultas al router o **2** para toda esa red. Ampliar el filtrado después requiere reinstalar. El panel queda limitado a ese ordenador en ambos casos.
- Para **Tailscale**, pulsa **Intro** para vincular el router al terminar sin compartir redes o **1** para dejarlo pendiente.

Para personalizar una aplicación, elige **3 · Opciones avanzadas** en su pantalla. Revisa el resumen y escribe `INSTALAR`. Mantén la consola abierta. Si elegiste vincular Tailscale, abre el enlace privado y aprueba el router.

### 4. Comprueba que funciona

- **Panel de AdGuard** · Guarda la contraseña de `admin`. Solo aparece una vez. Abre la URL HTTPS indicada desde el equipo autorizado y [comprueba la huella](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#8-guarda-la-contraseña-y-abre-el-panel).
- **Filtro de AdGuard** · Desde un equipo incluido, ejecuta `nslookup -type=A ucg-block.test 192.168.1.1` con la IP de tu router. Debe responder `0.0.0.0`. Para usar el filtro, configura la IP del router como DNS del equipo.
- **Tailscale** · Si lo vinculaste, comprueba que aparece conectado en [Machines](https://login.tailscale.com/admin/machines).

Antes de [cambiar el DNS de la red](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#9-prueba-antes-de-cambiar-dhcp), comprueba que puedes navegar y abrir [Site Manager](https://unifi.ui.com/).

¿Quieres practicar? [Prueba el asistente sin instalar nada](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md#probar-el-asistente-sin-instalar).

## Opciones del menú

Si ya está instalado, vuelve al menú desde **Debug o SSH en el router**.

```sh
/data/ucg-fiber/current/abrir
```

[Menú y actualizaciones](https://github.com/jcastro/unifi-app-store/blob/main/docs/mantenimiento.md#1-vuelve-al-menú-instalado) · [Configurar Tailscale](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md) · [Recuperar o desinstalar](https://github.com/jcastro/unifi-app-store/blob/main/docs/recuperacion.md)

[Otras formas de instalación](https://github.com/jcastro/unifi-app-store/blob/main/docs/instalacion.md#1-abre-la-consola-y-pega-la-línea) · [Historial](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Pruebas](PRUEBAS.md) · [Código del instalador](https://github.com/jcastro/unifi-app-store/blob/v1.4.11/install.sh)

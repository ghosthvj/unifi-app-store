# UniFi App Store · Guía visual

**Versión 1.4.5 en pruebas** · AdGuard Home y Tailscale en un gateway UniFi

[Inicio del proyecto](../README.md) · [Compatibilidad](../COMPATIBILIDAD.md) · [Pruebas](../PRUEBAS.md) · [Uso avanzado](../AVANZADO.md)

Si es tu primera vez, empieza por [probar el DNS con un solo cliente](instalacion.md). Puedes dejar Tailscale pendiente. Cuando termines, prueba el DNS desde la red local y entra en Site Manager antes de extender el cambio.

![Primera pregunta del instalador con las opciones de ambas aplicaciones, solo AdGuard Home o solo Tailscale](capturas/01-aplicaciones.png)

## Elige el recorrido

| Quieres… | Abre esta guía |
| --- | --- |
| Ejecutar el script, elegir las aplicaciones y abrir AdGuard | [1 · Primera instalación](instalacion.md) |
| Aprobar el enlace de Tailscale, compartir una LAN o dar salida a Internet | [2 · Tailscale y DNS remoto](tailscale.md) |
| Volver al menú, repetir la instalación o cambiar las actualizaciones | [3 · Mantenimiento](mantenimiento.md) |
| Recuperar el DNS, reparar el arranque, volver atrás o retirar los servicios | [4 · Recuperación y retirada](recuperacion.md) |

## Si ya está instalado

Desde la consola local del **gateway** puedes abrir el menú sin descargar nada.

```sh
/data/ucg-fiber/current/abrir
```

Elige **Estado y diagnóstico**. Las opciones dependen de las aplicaciones instaladas y de si has descargado otra versión. Sigue el texto de cada opción aunque cambie su número.

## Cómo leer las capturas

Cada imagen muestra la salida de una sesión interactiva real del script en un equipo virtual desechable. El texto explica qué se escribió después de cada pregunta. Al pulsar **Intro** se selecciona el valor entre corchetes. La barra superior identifica el laboratorio y queda fuera del programa.

- Se reprodujo el terminal con xterm.js a 92 columnas y se recortó cada captura al tramo relevante. Se ocultaron la contraseña, la huella y los enlaces privados. Las imágenes se pueden abrir a tamaño completo en [capturas](capturas/).
- Las direcciones, nombres y filtros son de prueba. Se simularon los datos del gateway y las descargas HTTPS en una red aislada. Para probar los recorridos con autorización se dirigió el inicio de sesión de Tailscale a un servidor Headscale de laboratorio.
- Por eso aparece `Linux amd64` junto al modelo simulado y la conexión a Site Manager puede figurar como **sin confirmar**. En tu consola real revisa [Site Manager](https://unifi.ui.com/). Detente si falla el acceso o cambia la conectividad.
- El UCG Fiber físico se comprobó hasta la 1.4.4. El reinicio físico se probó con la 1.4.0. Las pruebas de la 1.4.5, los fallos forzados y los cambios de firmware simulados se describen en [Resultados y límites](../PRUEBAS.md).

> **Si vas a grabar un vídeo**, evita mostrar el comando temporal privado, el código de vinculación de Tailscale, los datos de tu red y la pantalla con la contraseña real. Puedes usar estas capturas para esos pasos.

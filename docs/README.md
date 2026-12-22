# UniFi App Store · Guía visual

**Versión 1.4.8 en pruebas** · AdGuard Home y Tailscale en un gateway UniFi

[Inicio del proyecto](../README.md) · [Compatibilidad](../COMPATIBILIDAD.md) · [Pruebas](../PRUEBAS.md) · [Uso avanzado](../AVANZADO.md)

**95 capturas** · 90 de terminal y 5 de la web de AdGuard. Puedes abrir cada imagen a tamaño completo.

Si es tu primera vez, empieza por [probar el DNS con un solo cliente](instalacion.md). Puedes dejar Tailscale pendiente. Cuando termines, prueba el DNS desde la red local y entra en Site Manager antes de extender el cambio.

![Casillas de AdGuard Home y Tailscale con las dos aplicaciones seleccionadas](capturas/01d-selector-ambas.png)

## Elige el recorrido

| Quieres… | Abre esta guía |
| --- | --- |
| Ejecutar el script, elegir las aplicaciones y abrir AdGuard | [1 · Primera instalación](instalacion.md) |
| Aprobar el enlace de Tailscale, compartir una LAN o dar salida a Internet | [2 · Tailscale y DNS remoto](tailscale.md) |
| Ver la [entrada al panel](instalacion.md#8-guarda-la-contraseña-y-abre-el-panel) y comprobar desde un cliente que el DNS filtra | [Verificación en AdGuard](instalacion.md#9-prueba-antes-de-cambiar-dhcp) |
| Saber por qué se usan los puertos 53 y 1053 y [revisar las cuotas](instalacion.md#límite-por-ipv4-en-adguard) | [Qué hace cada DNS](instalacion.md#qué-hace-cada-dns) |
| Volver al menú, repetir la instalación o cambiar las actualizaciones | [3 · Mantenimiento](mantenimiento.md) |
| Recuperar el DNS, reparar el arranque, volver atrás o retirar los servicios | [4 · Recuperación y retirada](recuperacion.md) |

## Si ya está instalado

Desde la consola local del **gateway** puedes abrir el menú sin descargar nada.

```sh
/data/ucg-fiber/current/abrir
```

Elige **Estado y diagnóstico**. Las opciones dependen de las aplicaciones instaladas y de si has descargado otra versión. Sigue el texto de cada opción aunque cambie su número.

## Cómo leer las capturas

Las capturas del gateway proceden de sesiones interactivas reales del script en equipos virtuales desechables. En el Mac se ejecutaron la demostración del selector y el generador con un portapapeles de prueba para evitar guardar el enlace privado. El texto explica qué se escribió después de cada pregunta. En el selector, **Intro** confirma las casillas marcadas. En las preguntas con un valor entre corchetes, **Intro** acepta ese valor. La barra superior identifica el laboratorio y queda fuera del programa.

- Se reprodujo el terminal con xterm.js a 92 columnas y se recortó cada captura al tramo relevante. Se ocultaron la contraseña, la huella y los enlaces privados. Las imágenes se pueden abrir a tamaño completo en [capturas](capturas/).
- El comando del Mac descargó desde GitHub el generador y obtuvo el enlace temporal. Se comprobó que la descarga real del ZIP privado coincidía byte por byte con el paquete de prueba.
- Las cinco imágenes de la web proceden del panel de AdGuard Home de las máquinas de prueba. Se abrió la página de acceso y se utilizó una sesión de laboratorio autenticada. Ninguna captura contiene consultas de una red real.
- Las direcciones, nombres y filtros del gateway son de prueba. Se simularon los datos del gateway y las descargas HTTPS en una red aislada. Para probar los recorridos con autorización se dirigió el inicio de sesión de Tailscale a un servidor Headscale de laboratorio.
- Por eso aparece `Linux amd64` junto al modelo simulado y la conexión a Site Manager puede figurar como **sin confirmar**. En tu consola real revisa [Site Manager](https://unifi.ui.com/). Detente si falla el acceso o cambia la conectividad.
- El UCG Fiber físico se comprobó hasta la 1.4.7, con reinicio en la 1.4.6. En la 1.4.8 se actualizaron 22 capturas del selector, la instalación y el mantenimiento. Las imágenes de versiones anteriores ilustran los pasos comunes.
- La 1.4.8 pasó 238 pruebas automáticas y cinco recorridos en Linux aislado. Se instalaron las aplicaciones juntas y por separado, se probó el mantenimiento y se actualizó desde la 1.4.7. Al actualizar se conservaron los puertos, las credenciales y los filtros. También se comprobó la vuelta a la 1.4.7.

> **Si vas a grabar un vídeo**, evita mostrar el comando temporal privado, el código de vinculación de Tailscale, los datos de tu red y la pantalla con la contraseña real. Puedes usar estas capturas para esos pasos.

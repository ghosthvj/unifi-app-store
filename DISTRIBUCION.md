# Distribución de UniFi App Store

El ZIP contiene el asistente, los archivos de servicio, pruebas locales, documentación, el código del auxiliar HTTPS y tres compilaciones del auxiliar. La carpeta de trabajo de una instalación puede contener cachés y preferencias personales. Usa el archivo distribuible original para compartir esta versión.

## Comprobar el archivo

En macOS utiliza `shasum -a 256 -c UniFi-App-Store-1.4.1.zip.sha256` desde la carpeta que contiene ambos archivos. En Linux puedes utilizar `sha256sum -c UniFi-App-Store-1.4.1.zip.sha256`. Contrasta también la suma con una fuente de confianza independiente. La suma comprueba integridad y no autentica por sí sola al distribuidor.

## Dependencias

- [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome) y [Tailscale](https://github.com/tailscale/tailscale) se descargan de sus canales oficiales al ejecutar el asistente. Los binarios de ambos y las listas actualizables de [HostlistsRegistry](https://github.com/AdguardTeam/HostlistsRegistry) quedan fuera de este archivo.
- Las versiones fijadas y las huellas por arquitectura se encuentran en `compat.py`. Los cambios de versión requieren volver a probar las descargas, el arranque y las políticas de red.
- El código del auxiliar está en `helper/main.go`. Solo utiliza la biblioteca estándar de Go. La [licencia de Go](https://go.dev/LICENSE) acompaña a los binarios en `helper/LICENSE-Go`. Las compilaciones incluidas identifican Go 1.27.3. Si recompilas el auxiliar, revisa las huellas antes de generar otro paquete.
- La integración toma como referencia la experiencia de la comunidad de [tailscale-unifi](https://github.com/SierraSoftworks/tailscale-unifi) y [UniFi OS Utilities](https://github.com/unifi-utilities/unifios-utilities). El paquete no instala utilidades de arranque de terceros.
- El autor debe decidir los términos de distribución del código propio antes de un lanzamiento público. Este paquete no atribuye al proyecto una licencia elegida por terceros.

## Para una demostración pública

Muestra primero las versiones, el diagnóstico y el alcance seleccionado. Oculta direcciones públicas, números de serie, MAC, nombres reales de las sedes, credenciales, enlaces de autorización y consultas privadas. Utiliza nombres de ejemplo para demostrar las reescrituras. Muestra también cómo volver al DNS anterior y cómo verificar Site Manager. Distingue el ensayo del Fiber físico de los reinicios simulados en laboratorio.


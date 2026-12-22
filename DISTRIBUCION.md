# Distribución de UniFi App Store

El ZIP contiene el asistente, los archivos de servicio, pruebas locales, documentación, el código del auxiliar HTTPS y tres compilaciones del auxiliar. La carpeta de trabajo de una instalación puede contener cachés y preferencias personales. Usa el archivo distribuible original para compartir esta versión.

## Enlace permanente

El repositorio es público. Todos los archivos publicados en [GitHub Releases](https://github.com/jcastro/unifi-app-store/releases) se pueden descargar sin iniciar sesión, incluidas las versiones en pruebas. La [guía de inicio](https://github.com/jcastro/unifi-app-store#cómo-empezar) enlaza a una versión concreta.

El [canal estable](https://github.com/jcastro/unifi-app-store/blob/main/canal/README.md) solo distribuye versiones que han superado las pruebas y que ya no están marcadas como **Pre-release**.

## Preparar una versión

[GitHub Actions](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml) genera una entrega con cada envío que supera las pruebas. Abre la ejecución del commit, descarga el archivo de **Artifacts** y descomprímelo una vez. Dentro están el ZIP del instalador, su `.sha256` y `notas.md`. Se conservan siete días. Usa los dos adjuntos del mismo lote y copia el contenido de `notas.md` en la publicación.

### Generar una copia local

Desde una copia de confianza del proyecto en macOS o Linux, ejecuta en su carpeta principal

```sh
python3 -B tools/crear_paquete.py
```

El programa comprueba las versiones, los auxiliares HTTPS y los archivos permitidos. Crea un ZIP temporal, lo vuelve a abrir y ejecuta las pruebas desde la copia extraída. Al terminar guarda el ZIP y la suma SHA-256 en `dist/`. El proceso funciona sin acceso al router, a GitHub ni a Internet. Si ya hay otro contenido con el mismo nombre en `dist/`, se detiene para conservarlo.

Para cambiar de versión revisa `ucg.py`, `comando.py`, `install.sh` y los documentos. El empaquetador ya incluye los servicios locales registrados en `LOCAL_SERVICES`. Para otros archivos nuevos actualiza la lista de `tools/crear_paquete.py`. Las pruebas de red y reinicio requieren un entorno separado. Consulta [las pruebas y sus límites](PRUEBAS.md).

## Mantener el historial y las versiones de GitHub

1. Añade la versión al principio de [CHANGELOG.md](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) siguiendo el formato de la entrada anterior. Usa el mismo número en el enlace y la etiqueta. Explica las opciones nuevas, lo que se conserva al actualizar y cualquier interrupción prevista. Distingue las pruebas en laboratorio de las realizadas en el gateway físico.
2. Actualiza los enlaces de descarga del README y revisa las capturas afectadas. Genera el paquete desde la revisión que vas a etiquetar. Conserva los archivos de las versiones anteriores sin sustituirlos.
3. Si usas la entrega de GitHub Actions, las notas ya están en `notas.md`. Si trabajas en local, genera las notas con el siguiente comando. Sustituye el número por el de la versión preparada. El programa comprueba la entrada del historial, la etiqueta escrita en el enlace, la suma y la versión interna del ZIP. Solo escribe las notas en la terminal.

```sh
python3 -IB tools/notas_version.py 1.4.11
```

4. En [Releases](https://github.com/jcastro/unifi-app-store/releases), crea un borrador con la etiqueta `v` seguida del número. Apunta la etiqueta al commit que generó el paquete. Pega las notas y adjunta el ZIP original y su archivo `.zip.sha256`. Marca **Pre-release** mientras esté en pruebas.
5. Descarga los dos archivos del borrador y compáralos con los originales. Comprueba el comando de instalación en un entorno de prueba. Tras publicar, abre la ejecución **release** en Actions. Descarga los adjuntos publicados, comprueba los archivos contra la etiqueta y coteja las notas con el historial. Prueba también la descarga sin iniciar sesión en GitHub.

Las versiones de GitHub corresponden al gestor. Las actualizaciones automáticas de AdGuard Home y Tailscale se configuran aparte. El historial y el generador de notas se mantienen en el repositorio.

## Comprobar el archivo

En macOS utiliza `shasum -a 256 -c UniFi-App-Store-1.4.11.zip.sha256` desde la carpeta que contiene ambos archivos. En Linux puedes utilizar `sha256sum -c UniFi-App-Store-1.4.11.zip.sha256`. Contrasta también la suma con una fuente de confianza independiente. La suma comprueba integridad y no autentica por sí sola al distribuidor.

## Dependencias

- [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome) y [Tailscale](https://github.com/tailscale/tailscale) se descargan de sus canales oficiales al ejecutar el asistente. Los binarios de ambos y las listas actualizables de [HostlistsRegistry](https://github.com/AdguardTeam/HostlistsRegistry) quedan fuera de este archivo.
- Las versiones fijadas y las huellas por arquitectura se encuentran en `compat.py`. Los cambios de versión requieren volver a probar las descargas, el arranque y las políticas de red.
- El código del auxiliar está en `helper/main.go`. Solo utiliza la biblioteca estándar de Go. La [licencia de Go](https://go.dev/LICENSE) acompaña a los binarios en `helper/LICENSE-Go`. Las compilaciones incluidas identifican Go 1.27.3. Si recompilas el auxiliar, revisa las huellas antes de generar otro paquete.
- La integración toma como referencia la experiencia de la comunidad de [tailscale-unifi](https://github.com/SierraSoftworks/tailscale-unifi) y [UniFi OS Utilities](https://github.com/unifi-utilities/unifios-utilities). El paquete no instala utilidades de arranque de terceros.
- El autor debe decidir los términos de distribución del código propio antes de un lanzamiento público. Este paquete no atribuye al proyecto una licencia elegida por terceros.

## Para una demostración pública

Muestra primero las versiones, el diagnóstico y el alcance seleccionado. Oculta direcciones públicas, números de serie, MAC, nombres reales de las sedes, credenciales, enlaces de autorización y consultas privadas. Utiliza nombres de ejemplo para demostrar las reescrituras. Muestra también cómo volver al DNS anterior y cómo verificar Site Manager. Distingue el ensayo del Fiber físico de los reinicios simulados en laboratorio.

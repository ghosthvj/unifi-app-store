# Enlace permanente

**[unifi.jonatancastro.com](https://unifi.jonatancastro.com/)** muestra la versión que se puede instalar. Sin una estable, la página muestra un aviso y la terminal termina sin hacer cambios.

### Probar antes de activar la versión estable

En [Actions → Instalador](https://github.com/jcastro/unifi-app-store/actions/workflows/canal.yml) pulsa **Run workflow**, elige **main** y escribe una etiqueta como `v1.4.11` en **ensayo**. Solo se admiten publicaciones que ya han pasado las pruebas. El archivo temporal necesita autorización y caduca tras 15 minutos. El ensayo comprueba la descarga, la integridad y el asistente de ambas aplicaciones con datos ficticios. El router sigue intacto.

### Publicar

1. Sigue [Distribución](../DISTRIBUCION.md) para crear una versión con su ZIP y su suma. Marca **Pre-release** durante las pruebas.
2. Cuando esté lista, quita **Pre-release** en GitHub y guarda. Así autorizas su distribución en el canal estable. Los adjuntos publicados en GitHub ya son públicos durante las pruebas.
3. Comprueba [Actions](https://github.com/jcastro/unifi-app-store/actions/workflows/canal.yml) y [la versión activa](https://unifi.jonatancastro.com/version.json). El campo `estable` vale `null` mientras no haya ninguna.

El flujo se ejecuta tras las pruebas de publicación y vuelve a comprobar GitHub una vez al día. Para sincronizar en el momento, ejecuta el mismo flujo con **ensayo** vacío. Escoge el número estable más alto con formato `vX.Y.Z`. Si esa publicación falla, conserva la versión activa. Una prueba o una versión más antigua nunca la reemplaza. Para corregir una estable publica otra con número superior. Cambiar una versión ya distribuida a borrador o a preliminar no retira los archivos existentes.

### Qué sale de GitHub

Cloudflare recibe un ZIP reducido con el asistente, los servicios y los auxiliares necesarios. Tiene su propia suma SHA-256. Se excluyen el historial, los tests, las herramientas privadas y los datos del router. GitHub acredita cada entrega con una identidad temporal asociada al flujo de `main` y al archivo concreto.

Para comprobar una estable desde Linux sin instalar nada usa `curl -fsS https://unifi.jonatancastro.com | bash -s -- --comprobar`. En redes donde Cloudflare pida una comprobación interactiva, abre primero la página en el navegador. Si aparece un 403, no se ha ejecutado el asistente.

### Mantener el servicio

El Worker `unifi-app-store` usa el almacén KV del mismo nombre con la vinculación `VERSIONES`. Para actualizar su código ejecuta `python3 -IB canal/compilar.py`, revisa el resultado y despliega ese módulo en Cloudflare. Solo hace falta si cambia el Worker o el lanzador. Las nuevas versiones del gestor usan el mismo enlace automáticamente.

Las pruebas locales se ejecutan con `python3 -IB -m unittest discover -s ci` y `node --test canal/test.mjs`.

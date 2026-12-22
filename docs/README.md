# UniFi App Store · Guía visual

[**Cómo empezar en cuatro pasos**](../README.md#cómo-empezar) · [Instalación con capturas](instalacion.md)

| Quiero… | Guía |
| --- | --- |
| Instalar desde la consola del router | [Copiar el comando de GitHub](instalacion.md#1-abre-la-consola-y-pega-la-línea) |
| Elegir quién usa AdGuard | [Equipos y redes para el DNS](instalacion.md#4-decide-quién-usará-el-dns) · [Acceso al panel](instalacion.md#elige-quién-puede-abrir-el-panel) |
| Ver si el filtro funciona | [Abrir AdGuard](instalacion.md#8-guarda-la-contraseña-y-abre-el-panel) · [Probar el DNS](instalacion.md#9-prueba-antes-de-cambiar-dhcp) |
| Acceder desde fuera de casa | [Vincular Tailscale, compartir redes y ofrecer salida](tailscale.md) |
| Actualizar o cambiar opciones | [Menú de mantenimiento](mantenimiento.md) |
| Revisar permisos y accesos | [Qué cambia en el router](seguridad.md) |
| Recuperar el DNS o desinstalar | [Soluciones paso a paso](recuperacion.md) |

## Probar el asistente sin instalar

En macOS o Linux, con Python 3.9 o posterior, descarga el [ZIP del instalador y su archivo `.sha256`](https://github.com/jcastro/unifi-app-store/releases), [comprueba la suma](../DISTRIBUCION.md#comprobar-el-archivo) y descomprímelo. Desde esa carpeta ejecuta `sh instalar.sh --demo-asistente`. Marca las aplicaciones con **Espacio** y avanza con **Intro**. La opción **3** abre los ajustes avanzados de la aplicación que figura arriba.

![Asistente con AdGuard Home como primera aplicación y Tailscale como segunda](capturas/01h-asistente.png)

Para ver el asistente con tres aplicaciones, ejecuta `sh instalar.sh --demo-asistente 3`. [Resumen local](../AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo) sirve de ejemplo y solo aparece en esa demostración.

## Si ya está instalado

Abre Debug o SSH en el router y ejecuta esta línea.

```sh
/data/ucg-fiber/current/abrir
```

Pulsa **Intro** para ver **Estado y diagnóstico**.

![Casillas de AdGuard Home y Tailscale con las dos aplicaciones seleccionadas](capturas/01d-selector-ambas.png)

## Cómo leer las capturas

Las [98 capturas](capturas/) usan datos de laboratorio. Algunos ejemplos de diagnóstico y mantenimiento muestran versiones anteriores. Sustituye las IP por las de tu red. En tu equipo, comprueba el acceso a [Site Manager](https://unifi.ui.com/) aunque el ejemplo muestre la nube sin confirmar.

Para grabar un vídeo, puedes mostrar el comando público. Oculta la contraseña, las IP privadas y los enlaces de autorización de Tailscale.

[Compatibilidad](../COMPATIBILIDAD.md) · [Pruebas](../PRUEBAS.md) · [Uso avanzado](../AVANZADO.md)

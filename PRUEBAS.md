# Pruebas de UniFi App Store 1.4.0

## UCG Fiber físico

Se detectaron la arquitectura ARM64, UniFi OS 6.0.19 y Network 11.1.61. Se ejecutaron los tres paquetes en redes temporales aisladas, con solo loopback activa, sin rutas externas y sin registrar la cuenta de Tailscale. Las tres pruebas terminaron correctamente. Se contrastaron los procesos activos de producción, la política de rutas, las interfaces y el DNS antes y después.

Se comprobó por separado una instalación persistente de la versión anterior con una adaptación local para tres redes. Se verificaron el panel por HTTPS, el DNS de main por UDP y TCP, los bloqueos, cuatro reescrituras, respuestas de IoT y la oferta DHCP de las tres redes. La consola abrió correctamente desde Site Manager después del cambio. La red de invitados no tenía un cliente físico activo en la prueba inicial.

El ensayo inicial de los paquetes fue aislado. El firmware del Fiber físico se mantuvo intacto. Los resultados detallados del laboratorio se indican por separado.

## Laboratorio x86-64

Se utilizó Debian con systemd en una máquina virtual desechable y sin interfaz externa. Se simularon la identificación de UniFi, la versión y sus cadenas de filtrado. Las unidades, los procesos, la consola SSH, los clientes DNS y el servidor HTTPS fueron reales. Las respuestas externas de la prueba sin Internet procedían de datos sintéticos, incluidos los filtros de prueba.

| Escenario | Resultado |
| --- | --- |
| Asistente por SSH desde un cliente | Se completaron los tres recorridos. Se comprobó que la instalación individual solo añadía el servicio elegido. Se probaron un puerto SSH personalizado, un cliente con IP fuera del primer /24 de una LAN /23 y una segunda red /27. |
| AdGuard | Consulta bloqueada, consulta permitida, HTTPS protegido, filtrado desde la red de gestión y desde invitados. Se rechazó el acceso directo de invitados al puerto alternativo. |
| Políticas de red | Se rechazaron el origen de otra subred y una política de denegación previa. Se verificó la retirada de las reglas propias. |
| Actualización | Para las tres combinaciones se probó repetir el mismo paquete, cambiar el manifiesto de versión, actualizar y recuperar la versión previa. Los binarios de terceros se mantuvieron en las versiones fijadas. |
| Mantenimiento | Desinstalación conservando datos, reparación, purga en el entorno de pruebas y comprobación de ausencia del directorio. |
| Arranque | Instalación inicial y tres arranques posteriores del mismo disco de prueba. Se verificaron el certificado, el panel, Tailscale y las consultas DNS tras el arranque. |
| Sustitución del sistema | Eliminación simulada de las unidades con los datos conservados. Se probó el archivo de recuperación en un entorno con mecanismo de inicio compatible simulado. |
| Versión desconocida | Con OS simulado 6.0.20 se detuvo la activación. Al restablecer 6.0.19 se comprobó la reparación y el servicio. |

## Consola del gateway y actualización de las aplicaciones

Se probaron los tres recorridos del asistente dentro de la máquina virtual, el acceso al panel con la contraseña generada, la segunda ejecución sin sobrescribir cuentas, la retirada y el arranque del servicio de actualizaciones. Se ensayó la descarga con un servidor local HTTPS de pruebas y binarios reales verificados. Las versiones de AdGuard Home pasaron de 1.0.2 a 1.0.3 y las de Tailscale de 1.106.4 a 1.106.6. Se probaron un archivo con huella incorrecta, la repetición sin reinstalar, la vuelta atrás y la actualización posterior. Al cambiar de versión AdGuard normalizó algunos valores predeterminados en YAML. Se mantuvieron el acceso, la contraseña, la lista de orígenes permitidos, el certificado y el DNS.

## Comprobaciones locales repetibles

```sh
python3 -B -m unittest discover -s tests -v
bash -n gateway/manage
bash -n gateway/exercise
sh -n instalar.sh
```

El conjunto local no requiere SSH, privilegios administrativos ni acceso a Internet. Incluye la selección de componentes, las versiones, los límites de red, los servicios por separado, entradas inválidas, el panel, los perfiles importados, la conservación de ajustes, el orden del cortafuegos y la retirada del DNS si cambia la conectividad. Las pruebas sobre máquinas virtuales y el hardware físico son comprobaciones separadas.

## Límites

Las respuestas de modelos adicionales son simuladas. El arranque en otras familias, el funcionamiento de todas las aplicaciones de UniFi, la vinculación a una cuenta real de Tailscale, el rendimiento de larga duración y las futuras actualizaciones de UniFi requieren validación independiente. No se distribuye información de la red utilizada.


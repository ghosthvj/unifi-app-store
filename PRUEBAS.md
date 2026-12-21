# Pruebas de UniFi App Store 1.4.2

## UCG Fiber físico

Se detectaron la arquitectura ARM64, UniFi OS 6.0.19 y Network 11.1.61. Se ejecutaron los tres paquetes en redes temporales aisladas, con solo loopback activa, sin rutas externas y sin registrar la cuenta de Tailscale. Las tres pruebas terminaron correctamente. Se contrastaron los procesos activos de producción, la política de rutas, las interfaces y el DNS antes y después.

Se comprobó por separado una instalación persistente de la versión anterior con una adaptación local para tres redes. Se verificaron el panel por HTTPS, el DNS de main por UDP y TCP, los bloqueos, cuatro reescrituras, respuestas de IoT y la oferta DHCP de las tres redes. La consola abrió correctamente desde Site Manager después del cambio. La red de invitados no tenía un cliente físico activo en la prueba inicial.

Después se instaló **1.4.0** desde la consola del gateway con el ZIP privado. Se repitió el comando y se verificó que el menú detectaba la instalación. Una prueba anterior había detectado un fallo en la comprobación de la versión con el sistema de archivos protegido. La recuperación automática devolvió el servicio a la versión previa. En 1.4.0 se separó la comprobación de versión del proceso de cada aplicación.

| Prueba física | Resultado observado |
| --- | --- |
| Reinicio del Fiber | Se comprobó un nuevo identificador de arranque. AdGuard, Tailscale, las reglas DNS, el panel y el gestor diario volvieron sin intervención. En ese arranque el filtrado UDP y TCP se recuperó a los 161 segundos de solicitar el reinicio, con muestreo cada dos segundos. Es una medición de ese equipo. |
| Datos | Se compararon el archivo de configuración, el certificado y el contenido de las cuatro listas con una copia anterior. Se conservaron las cuatro reescrituras, las reglas, las cuentas y la identidad de Tailscale. |
| Red | Se contrastaron las configuraciones de red y las rutas de UniFi. Se abrió la consola desde Site Manager y se comprobaron dos túneles entre sedes. Se observó tráfico real en la LAN principal y en IoT. Los clientes invitados se probaron en el laboratorio. |
| Tailscale aislado en ARM64 | Un controlador temporal y dos nodos sin conexiones externas probaron el bloqueo y la admisión de entradas, cambio de nombre, pausa, reanudación, retirada de rutas y transferencia TCP y UDP por subred y salida. |
| Tailscale con cuenta | Se vinculó el Fiber y se aprobaron la subred elegida y el nodo de salida. Un segundo nodo alcanzó el DNS y un servicio HTTPS de la LAN por Tailscale. Se comparó su certificado con el servicio local antes y después del reinicio. |
| Relevo | Con el nodo anterior apagado, un Mac comprobó la ruta principal, una descarga HTTPS de 512 KiB por la salida IPv4 del Fiber, los contadores de tráfico entre ambos, una consulta UDP externa y el acceso local directo. Después se restauraron las preferencias del Mac. |

El firmware físico se mantuvo intacto. Las pruebas de IPv6 se realizan en un entorno separado. El acceso a un servicio real desde otra red física y el rendimiento de una salida bajo carga dependen también del proveedor de Internet y de las reglas de la cuenta.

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

Con el actualizador web de AdGuard deshabilitado, su API autenticada informó de esta restricción y devolvió HTTP 400 al solicitar el cambio de binario. El gestor del proyecto realizó la actualización. Se ensayó también el paso del gestor 1.4.0 al 1.4.1 con los tres perfiles de instalación. Se conservaron los identificadores de los procesos y el estado. Se verificaron la repetición y el retorno a 1.4.0.

En 1.4.2 se repitieron los tres perfiles desde SSH y desde el asistente dentro de la consola. Se comprobó el salto de 1.4.0 a 1.4.2 en cada perfil sin cambiar los procesos. Se volvió a la versión anterior después de repetir el mismo paquete.

El ensayo del ciclo diario utilizó el servicio real de systemd y adelantó la antigüedad del registro de última comprobación en el laboratorio. El reloj del equipo se mantuvo intacto. Se comprobó que la descarga no comenzaba antes de 86 400 segundos de antigüedad, que un archivo incorrecto mantenía el programa anterior y que tras el umbral de reintento de una hora se instalaban los dos binarios nuevos. El ensayo verifica estos límites con registros simulados.

## DNS por Tailscale en 1.4.2

Se reprodujo la diferencia entre las consultas locales de UniFi, las de una LAN y las recibidas por Tailscale. El DNS de prueba del gateway y AdGuard devolvían respuestas distintas para el mismo dominio. El cliente de Tailscale se alojó en otro espacio de red. Se utilizó un controlador privado para las pruebas de registro y de reanudación.

- Se verificó el cambio desde 1.4.1 con los dos servicios en marcha y la opción aún desactivada. El asistente rechazó la activación antes de vincular el nodo y cuando otro proceso usaba el grupo reservado.
- Tras activar la opción, la LAN y el cliente de Tailscale recibieron la respuesta de AdGuard por UDP y TCP. Una consulta local del sistema siguió llegando al DNS nativo. Se comprobaron también la salida y el acceso a un servicio de la LAN.
- Se retiró deliberadamente una de las dos reglas en la máquina virtual y se comprobó su recuperación. Se verificaron la segunda activación sin cambios, la pausa y reanudación, el reinicio del servicio y la retirada del filtro.
- Se reinició la máquina virtual con el mismo disco, identidad de nodo y configuración. Se validaron de nuevo los dos trayectos de DNS, la salida, la retirada y el restablecimiento del anuncio de la LAN. La eliminación del DNS del puerto 53 retiró también la integración remota.
- Antes de volver a 1.4.1, el control previo detectó el segundo proceso Tailscale del propio laboratorio. Se detuvo ese cliente de prueba, se volvió a la versión anterior y se comprobó desde el cliente que desaparecieron las reglas remotas y se conservó el filtro de la LAN.

## Prueba de rutas con dos nodos aislados

Se usaron los binarios reales de Tailscale, un controlador Headscale temporal y espacios de red separados para el cliente, el gateway y los destinos. No había salida física a Internet. La pasarela funcionaba en espacio de usuario y el cliente usaba una interfaz TUN.

- Con las entradas bloqueadas se rechazó HTTP. Al permitirlas se pudo acceder al destino de prueba. Se comprobó el cambio de nombre y la repetición de la misma selección.
- Se aprobaron dos subredes independientes, se retiró una y se comprobó la otra. Se probó la salida a destinos simulados IPv4 e IPv6 mediante TCP y UDP. Se comprobó también que deseleccionar la salida cortaba ese recorrido.
- Tras pausar y reanudar, el cliente recuperó las rutas. La verificación confirmó que el actualizador nativo seguía desactivado. Retirar los anuncios y bloquear entradas cortó de nuevo el acceso.

La prueba física de salida a Internet se hizo con IPv4. La prueba IPv6 de laboratorio confirma el recorrido en un entorno con conectividad IPv6 disponible.

## Comprobaciones locales repetibles

```sh
python3 -B -m unittest discover -s tests -v
bash -n gateway/manage
bash -n gateway/exercise
sh -n instalar.sh
```

El conjunto local no requiere SSH, privilegios administrativos ni acceso a Internet. Incluye la selección de componentes, las versiones, los límites de red, los servicios por separado, entradas inválidas, el panel, los perfiles importados, la conservación de ajustes, el orden del cortafuegos y la retirada del DNS si cambia la conectividad. Las pruebas sobre máquinas virtuales y el hardware físico son comprobaciones separadas.

## Límites

Las respuestas de modelos adicionales son simuladas. El arranque en otras familias, las aplicaciones de UniFi ajenas a las comprobaciones anteriores, el rendimiento de larga duración y las futuras actualizaciones de UniFi requieren validación independiente. Se han omitido las direcciones, los dominios y los identificadores de la red utilizada.

# Instalación y mantenimiento desde Terminal

Ejecuta cada comando en la carpeta descomprimida, en tu ordenador. Cambia las IP de ejemplo por las de tu red. Las opciones generales van antes de la acción. El menú anterior de macOS se conserva en `UCG-Fiber.command` para los ajustes avanzados. Para una instalación sencilla usa `Instalar.command` o `sh instalar.sh`.

## Diagnóstico y selección

```sh
python3 ucg.py --help
python3 ucg.py --host 192.168.1.1 doctor
python3 ucg.py --host 192.168.1.1 --apps adguard trial
python3 ucg.py --host 192.168.1.1 --apps tailscale plan
python3 ucg.py --host 192.168.1.1 --apps both trial
```

Elige una sola instalación. Usa `--apps tailscale` para omitir los binarios, el panel y la contraseña de AdGuard. Usa `--apps adguard` para omitir Tailscale. El valor predeterminado es `both`. `trial --repeat` permite un ensayo aislado de los binarios con servicios activos si queda suficiente memoria. `--ssh-port` y `--identity` permiten indicar otro puerto o una clave local.

## Instalar AdGuard en varias redes

```sh
python3 ucg.py --host 10.30.0.1 --apps adguard plan \
  --lan auto --panel-from 10.30.1.34 --extra-lan 172.21.9.33/27 --four-lists
```

Verifica el resultado y sustituye `plan` por `install` para instalar. La acción `install` de la línea de comandos deja el DNS en el puerto alternativo. Activa el puerto 53 como paso independiente.

```sh
python3 ucg.py --host 10.30.0.1 lan-preview \
  --scope 10.30.0.1/23=10.30.0.0/23 --scope 172.21.9.33/27=172.21.9.32/27
python3 ucg.py --host 10.30.0.1 lan-on \
  --scope 10.30.0.1/23=10.30.0.0/23 --scope 172.21.9.33/27=172.21.9.32/27
python3 ucg.py --host 10.30.0.1 status
```

La parte izquierda de cada alcance es la IP del router con su prefijo real. La derecha selecciona una subred o un único cliente. Para retirar los alcances usa `dns-off`. Esta operación conserva AdGuard, el panel y las reglas de UniFi. Antes de cambiar el DNS de DHCP prueba UDP, TCP, el panel y la resolución desde cada red.

Para combinar orígenes de administración usa por ejemplo `--panel-from 10.30.1.34,172.21.9.32/27` si ambas redes están disponibles. El modo `exercise` admite solo un cliente.

## Probar un equipo y pasar a una LAN

Si quieres ampliar el alcance sin reinstalar, durante la instalación selecciona las LAN en las que escuchará AdGuard, omite `--dns-from` y usa el puerto 53 inicialmente solo para un equipo. El puerto alternativo quedará accesible desde las LAN autorizadas.

```sh
python3 ucg.py --host 192.168.1.1 --apps adguard install --lan auto --panel-from 192.168.1.20
python3 ucg.py --host 192.168.1.1 dns-on --lan 192.168.1.1/24 --from 192.168.1.20
```

Después de verificar ese cliente, cambia el alcance del puerto 53.

```sh
python3 ucg.py --host 192.168.1.1 dns-off
python3 ucg.py --host 192.168.1.1 dns-on --lan 192.168.1.1/24 --from 192.168.1.0/24
```

El modo **solo este ordenador** del asistente también limita el acceso en AdGuard. En ese caso el supervisor rechaza una ampliación a más clientes. Para una instalación definitiva con otros permisos es necesario preparar una instalación nueva. Guarda primero los ajustes, certificados y estado de Tailscale en una copia privada. Actualizar conserva el alcance y la selección originales. Una desinstalación normal conserva los datos y evita sobrescribirlos por accidente.

## Opciones de AdGuard

| Opción | Uso |
| --- | --- |
| `--lan auto` | Detectar la red de la IP de gestión. También se puede indicar `IP/prefijo`. |
| `--extra-lan IP/prefijo` | Añadir otra IP LAN del router. Repetible. |
| `--panel-from IP` | Permitir el acceso HTTPS desde el cliente indicado. Reserva su dirección. |
| `--dns-from IP` o `--dns-from red/prefijo` | Limitar los clientes admitidos por AdGuard. Repetible. |
| `--local-dns` | Mantener solo el DNS de loopback y el panel autorizado. |
| `--dns-port`, `--web-port` y `--panel-port` | Elegir puertos distintos entre 1024 y 65535. Los valores automáticos comienzan en 1053, 13000 y 13443. |
| `--upstream IP` o `--upstream https://IP/dns-query` | Elegir servidores externos. Se puede repetir. Por defecto se usa Cloudflare por HTTPS. Evita cualquier reenvío que vuelva al mismo gateway. |
| `--zone casa.example=192.168.1.20` | Delegar un dominio en un DNS privado independiente. |
| `--four-lists` | Añadir 1Hosts Lite, OISD Small y Steven Black a AdGuard DNS filter. |
| `--import-adguard RUTA` | Usar un archivo propio de esquema 35 en YAML o JSON. Alternativa a `--four-lists`. |

**Importación.** Las listas HTTPS de un perfil importado se descargarán desde el propio router. El lector local de YAML necesita PyYAML o Ruby. Se importan **las listas de bloqueo y permitidos, las reescrituras DNS y las reglas de filtrado personalizadas**. Se conserva el estado de activación de cada lista y reescritura. La red, los clientes, los límites, los servidores de salida, el registro y la caché se definen en la instalación nueva. Las cuentas, el DHCP, las claves y los certificados de la copia quedan fuera. El archivo debe ser de confianza. Revisa las direcciones HTTPS y las reglas antes de importarlo. Una actualización del gestor conserva la configuración existente.

## Escucha compartida entre redes

Para conservar un perfil de AdGuard que ya escucha en la IP de gestión y permite clientes de varias redes, añade `--shared-listener` a `lan-preview` y `lan-on`. Incluye primero el alcance de gestión y luego los de las LAN secundarias registradas. El destino interno siempre es la IP principal del propio gateway. No se admiten destinos externos. La vista previa comprueba cada zona y el servicio de destino antes de activar reglas. Una instalación con una integración externa requiere revisar esa integración por separado.

## Tailscale

```sh
python3 ucg.py --host 192.168.1.1 --apps tailscale install
python3 ucg.py --host 192.168.1.1 login --hostname gateway-casa
```

El nodo se registra al aprobar el enlace de la terminal. Si quieres compartir una subred, comprueba los permisos, posibles solapamientos y anuncios de otros equipos. La orden sustituye los anuncios existentes de este nodo.

```sh
python3 ucg.py --host 192.168.1.1 routes --subnet 192.168.1.0/24 --allow-incoming
```

Aprueba la red en la [consola de Tailscale](https://login.tailscale.com/admin/machines). `--exit-node` añade la oferta de salida a Internet y también exige `--allow-incoming`. Para retirar anuncios y volver a bloquear el tráfico entrante ejecuta `routes` sin opciones. No grabes los enlaces de autenticación ni la lista de dispositivos personales.

### Opciones de un nodo ya vinculado

La primera orden muestra solo el estado y las preferencias de red. La segunda conserva el nombre si omites `--hostname` y sustituye los anuncios. En este ejemplo permite las conexiones entrantes sin anunciar redes. Ejecuta las órdenes de pausa y reanudación únicamente cuando quieras interrumpir y recuperar la conexión.

```sh
python3 ucg.py --host 192.168.1.1 ts-info
python3 ucg.py --host 192.168.1.1 ts-options --hostname gateway-casa --allow-incoming
python3 ucg.py --host 192.168.1.1 ts-pause
python3 ucg.py --host 192.168.1.1 ts-resume
```

Puedes repetir `--subnet` hasta 16 veces y añadir `--exit-node` de forma independiente. Las rutas han de pertenecer a una única LAN reconocida del gateway. Se rechazan prefijos duplicados, solapados o públicos. La aprobación y la política de acceso corresponden al administrador de Tailscale. El cambio se verifica leyendo las preferencias aplicadas. Se conserva la configuración DNS y de rutas de UniFi. Consulta la [referencia de Tailscale](https://tailscale.com/docs/reference/tailscale-cli).

### DNS de la LAN de gestión por Tailscale

Con ambas aplicaciones instaladas y la LAN de gestión completa filtrada, comprueba los [requisitos](COMPATIBILIDAD.md) y ejecuta desde la red local la acción que corresponda. Activar o retirar la integración puede interrumpir Tailscale unos segundos.

| Acción de `python3 ucg.py --host IP` | Efecto |
| --- | --- |
| `tsdns-status` | Comprueba el proceso, el anuncio local, las reglas y la respuesta DNS. Comprueba aparte la aprobación en la cuenta y el recorrido desde el cliente. |
| `tsdns-on` | Activa el filtrado de consultas a la IP de gestión procedentes del proceso Tailscale de este gateway. |
| `tsdns-off` | Retira esa integración y devuelve al proceso su configuración de arranque original. |

El gestor usa un grupo primario numérico exclusivo para el proceso y comprueba que no conserve capacidades de Linux. No crea cuentas. Dos reglas de la tabla NAT se aplican tras el salto de salida de UniFi. Solo coinciden con el identificador de usuario y grupo del servicio, la interfaz de retorno local, la misma IP de gestión como origen y destino, y el puerto 53 en UDP y TCP. Se utiliza el puerto real de AdGuard elegido en la instalación.

El supervisor revisa la ruta, el proceso, la IP de la LAN y el filtrado local. Si se pausa Tailscale o se retira el anuncio de esa LAN, retira las dos reglas en la siguiente comprobación. Vuelve a evaluarlas cuando se recuperan las condiciones. La retirada de la opción es permanente. Para recuperar un equipo en el que el grupo ha dejado de estar disponible, entra localmente, retira la opción y comprueba el estado de Tailscale.

## Mantenimiento y recuperación

| Acción de `python3 ucg.py --host IP` | Efecto |
| --- | --- |
| `status` | Revisa servicios, DNS, certificado y Tailscale según corresponda. |
| `repair` | Recupera desde `/data` en versiones admitidas. Puede reactivar servicios desinstalados que conserven sus datos. |
| `update` | Instala el paquete verificado de la carpeta manteniendo la selección existente. No gestiona el firmware de UniFi. |
| `rollback` | Recupera la versión anterior y los ajustes de AdGuard de la instantánea. Se pierden los cambios posteriores a esa copia. |
| `dns-off` | Retira solo las reglas DNS administradas por el proyecto. |
| `uninstall` | Detiene los servicios y conserva datos y claves. |
| `purge --confirm BORRAR` | Elimina los datos, el estado de Tailscale y las configuraciones del proyecto. Es irreversible sin una copia. Evita esta acción salvo que quieras eliminar deliberadamente la instalación. |

Si no carga el panel, comprueba primero la IP reservada del cliente y el certificado con `status`. La acción `panel` abre un túnel de diagnóstico a la interfaz HTTP local. Si el gateway utiliza un puerto interno distinto, indícalo con `--web-port`. Al desinstalar revisa también los dispositivos registrados en Tailscale.

## Carga de laboratorio

La acción `exercise` es exclusiva de equipos sin instalación previa. Requiere cuatro archivos propios de listas con nombres `1.txt`, `24.txt`, `5.txt` y `33.txt`. El panel temporal utiliza el puerto 13443 y solo se permite una IP. Usa una contraseña exclusiva para el ensayo.

```sh
python3 ucg.py --host 192.168.1.1 exercise --lists listas --lan 192.168.1.1/24 --panel-from 192.168.1.20
```

## Cómo añadir una aplicación al catálogo

El asistente muestra una casilla por aplicación, pregunta **una por una en el orden del catálogo** y pide una sola confirmación. Prueba las tres pantallas con `sh instalar.sh --demo-asistente 3`. La tercera es un ejemplo. El ZIP de esta versión instala AdGuard Home y Tailscale.

### Un servicio local en dos archivos

Para un proceso Python sin red, sin permisos de administrador y sin datos persistentes propios, usa `LocalService`. El gestor se ocupa de la selección, las preguntas, los ajustes, el arranque, la comprobación del estado, la actualización, la reparación y la retirada.

1. Crea `apps/resumen.py` a partir de [examples/resumen.py](examples/resumen.py). Usa Python 3.9 o posterior y la biblioteca estándar. Con `--check archivo.json` el programa valida los ajustes y termina con éxito o error. Con solo `archivo.json` sigue en primer plano.
2. En [compat.py](compat.py), añade `SAMPLE_SERVICE` a `LOCAL_SERVICES`. Para probar el ejemplo completo en una copia de desarrollo, deja `LOCAL_SERVICES = (SAMPLE_SERVICE,)`. Esta es la ficha del ejemplo.

```python
SAMPLE_SERVICE = LocalService(
    App('resumen', 'Resumen local', 'Ejemplo', '1.0.0', 'Registra la carga del equipo a intervalos.'),
    (Question('interval', 'Frecuencia del resumen', (('60', 'Cada minuto'), ('300', 'Cada 5 minutos')), '300'),),
)
```

Para otra aplicación elige un ID permanente y dale el mismo nombre al archivo. El último valor de cada pregunta es la respuesta predeterminada. Usa `advanced=True` para ocultar preguntas opcionales. Se guardan los identificadores de las respuestas. Evita contraseñas y otros secretos en estos campos.

- `requires=('adguard',)` exige que el usuario marque también AdGuard. `conflicts=('tailscale',)` impide seleccionar las dos. Estas reglas controlan la selección, no el orden de arranque.
- `both` siempre representa AdGuard y Tailscale. Las demás combinaciones se forman automáticamente. Por ejemplo, las tres del ensayo se identifican como `adguard+resumen+tailscale`.
- El empaquetador solo incorpora los archivos registrados. Guarda los ajustes de cada servicio en `/data/ucg-fiber/apps/<id>.json`. Las actualizaciones del gestor conservan las respuestas y validan que funcionen con la nueva versión antes de detener el servicio. Cada aplicación debe seguir aceptando sus ajustes anteriores.

### Qué probar al añadir una aplicación

```sh
python3 -EB -m unittest discover -s tests -p test_extensions.py
sh instalar.sh --demo-asistente
python3 -IB tools/crear_paquete.py
```

La primera orden comprueba el catálogo y el contrato de los servicios. La segunda permite recorrer tu selección sin instalar. La última construye el ZIP y ejecuta todas las pruebas en la copia extraída. Prueba en un equipo aislado la nueva aplicación sola, con las que interactúa, al reiniciar, al actualizar y al desinstalar. Añade pruebas específicas de su función y de los fallos que pueda provocar.

### Límites del servicio local

La [unidad común](gateway/local.service) usa una cuenta temporal sin privilegios, red aislada y límites de 64 MiB, 10 % de un núcleo y ocho tareas. Requiere systemd 247 o posterior y soporte del sistema para esas restricciones. El código se distribuye con el gestor. La actualización diaria de AdGuard y Tailscale se gestiona por separado.

Una aplicación que necesite puertos, acceso a la LAN, binarios externos o permisos especiales requiere una integración revisada y pruebas específicas. Reutiliza el selector y crea su propio paso de configuración en `STEPS`. Define el origen verificado del programa, los permisos mínimos, la comprobación de salud y cómo revertir sus cambios. El catálogo no acepta órdenes de consola ni URL arbitrarias.

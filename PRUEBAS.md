# Pruebas de UniFi App Store

## Pruebas automáticas desde la 1.4.11

[Ver los resultados de GitHub Actions](https://github.com/jcastro/unifi-app-store/actions/workflows/pruebas.yml) · [Qué hacer si falla la publicación](DISTRIBUCION.md#mantener-el-historial-y-las-versiones-de-github)

Cada envío de código, cambio de documentación o del historial, solicitud de cambios y etiqueta `v*` ejecuta las pruebas. La publicación y la edición de una versión también las ejecutan. Para repetirlas, abre **Actions → Pruebas del instalador → Run workflow**. Elige la rama para revisar el código o una etiqueta publicada a partir de la 1.4.11 para revisar también la descarga.

| Comprobación | Qué se verifica |
| --- | --- |
| Asistente | Las siete combinaciones con tres aplicaciones de ejemplo, una respuesta básica por aplicación, orden, opciones avanzadas, petición de IP solo si hace falta y cancelación sin cambios. |
| Compatibilidad | Python 3.9, 3.12 y 3.14 en Linux. En publicaciones y ensayos manuales se añade macOS. El diagnóstico de modelos y versiones de UniFi usa datos simulados. |
| Servicios reales | En Linux ARM64 y x86-64 se descargan y verifican los programas fijados. Se arrancan por separado y juntos sin acceso externo. Se comprueban bloqueo y respuesta DNS por TCP y UDP, protección del panel y Tailscale sin vincular. |
| Panel | El auxiliar HTTPS real recibe 24 solicitudes por arquitectura desde seis clientes en tres redes aisladas. Se comprueban los equipos admitidos y los excluidos. |
| Tercera aplicación | La unidad de ejemplo se inicia sin privilegios. Se comprueban la memoria, el aislamiento de red, el reinicio, el rechazo de ajustes incorrectos y la recuperación. |
| Distribución | Comando público de ambas guías, descarga interrumpida, enlaces, capturas, versión, historial, ZIP, permisos, integridad, notas y ejecución de las pruebas desde una extracción limpia. Al publicar también se descargan y contrastan los dos adjuntos. |

### Comprobación de la guía pública de la 1.4.11

Se descargaron sin sesión el script, el ZIP y su suma. La prueba interactiva usó esos archivos en máquinas Linux aisladas con la identificación y las redes de UniFi simuladas. El asistente instaló AdGuard y Tailscale por separado y juntos. Se verificaron los dos métodos de selección, la cancelación, el acceso HTTPS, las consultas DNS de la guía y la repetición del comando con los mismos ajustes. La vinculación se ensayó aparte con un servidor local de Headscale. La prueba no verifica el acceso a una cuenta real ni a Site Manager.

### Si algo falla

Abre la ejecución roja y el primer paso marcado en rojo. Las pruebas de ambas arquitecturas continúan de forma independiente. Una descarga fallida puede deberse al proveedor. Si la huella no coincide, investiga el cambio antes de actualizar la versión fijada. Para recibir avisos de tus ejecuciones, revisa [las notificaciones de Actions](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs).

El flujo solo tiene acceso de lectura al repositorio. Genera archivos para revisar y deja la publicación en manos del responsable. Una comprobación posterior a la publicación puede avisar de un problema, pero no retira la versión. Los controles de red se ejecutan sin acceder a equipos de producción, cuentas de Tailscale ni consolas UniFi. La prueba física de arranque, firmware, rendimiento bajo carga y Site Manager sigue siendo independiente.

## Catálogo modular de la 1.4.10

En una copia de laboratorio se registró [Resumen local](AVANZADO.md#cómo-añadir-una-aplicación-al-catálogo). Se instaló solo, con AdGuard, con Tailscale y con ambas aplicaciones. También se canceló la instalación de las tres en el resumen. Se comprobaron los servicios seleccionados, el filtrado DNS cuando correspondía, la cuenta sin privilegios, el aislamiento de red y la memoria asignada al ejemplo. Se verificaron la reparación, la conservación de ajustes, el rechazo de una actualización defectuosa antes de parar el servicio y la vuelta a la versión anterior.

En [las pruebas del catálogo](tests/test_extensions.py) se recorren las siete selecciones posibles con tres aplicaciones. Con veinte fichas se comprueban el orden, la numeración y la separación de ajustes. Las veinte aplicaciones son simuladas. El ZIP distribuido ofrece dos aplicaciones instalables. La 1.4.10 se prueba en laboratorio. La última verificación en el UCG Fiber físico corresponde a la 1.4.9.

## Asistente guiado de la 1.4.9

El recorrido de prueba usa las mismas preguntas que una instalación nueva. Ejecuta `sh instalar.sh --demo-asistente` en la carpeta del ZIP. Marca una aplicación o ambas, acepta las propuestas con Intro o elige **3** para personalizar cada una. Comprueba el resumen. Incluso si escribes `INSTALAR`, la simulación termina sin descargar programas, vincular cuentas ni modificar el router.

Las pruebas automáticas cubren el orden y el número de aplicaciones, los accesos del panel, el alcance del DNS, la vinculación inmediata o aplazada, las opciones avanzadas y la cancelación antes de aplicar cambios. La actualización de la 1.4.9 en el UCG Fiber físico conservó los ajustes de las dos aplicaciones.

## Interfaz de la 1.4.8

El ZIP pasó 238 pruebas automáticas y cinco recorridos en Linux aislado. Se instaló AdGuard Home solo, Tailscale solo y ambos juntos. Se probó el menú local y se actualizó desde 1.4.7 con puertos alternativos. Se conservaron los procesos de las aplicaciones, los filtros, el certificado y la cuenta. Se verificaron la repetición del mismo paquete, el rechazo de una descarga anterior y la recuperación de 1.4.7. La última prueba en un UCG Fiber físico corresponde a 1.4.7.

El selector y las vistas previas se comprueban con terminales de 30 a 96 columnas. Las pruebas cubren la selección independiente del foco, el contraste en terminales de fondo claro y oscuro, los avisos, las confirmaciones y la salida sin colores. La vista previa del menú permite elegir incluso desinstalar sin ejecutar la operación. Las comprobaciones de terminal se realizan fuera del router de producción.

## Acceso al panel en la 1.4.7

En Linux aislado se comprobaron 24 conexiones HTTPS con seis clientes y cuatro selecciones de acceso. El ensayo usa el binario real, tres redes de laboratorio y un servidor de prueba que exige autenticación. Comprueba tanto los clientes admitidos como los rechazados. El selector se puede recorrer con `sh instalar.sh --demo-panel`. Al actualizar el UCG Fiber físico a la 1.4.7 se mantuvieron las opciones de AdGuard y Tailscale, las redes y las rutas. Durante unos 12 segundos se mantuvo la resolución pública sin bloqueo. Después se comprobaron las reescrituras, el panel, la subred, la salida de Tailscale y Site Manager.

## Selección individual y compatibilidad del DNS en la 1.4.6

**Alcance de la revisión** · Laboratorio con el gestor, AdGuard Home 1.0.3 y Tailscale 1.106.6. Posteriormente se verificó la 1.4.6 en el Fiber físico con reinicio, DNS, panel, Tailscale y Site Manager. Las pruebas sobre el selector y las nuevas cadenas DNS no equivalen a una certificación de Ubiquiti.

| Comprobación | Qué se verifica |
| --- | --- |
| Selector en una terminal interactiva | Arranca sin marcar. Permite moverse con flechas y cambiar una casilla con Espacio. Se instalaron AdGuard solo, Tailscale solo y ambos. El modo de texto acepta números y nombres. |
| Catálogo grande simulado | Se usan 20 entradas para probar búsqueda, paginación, numeración estable, selección entre páginas y rechazo de combinaciones desconocidas. El catálogo real contiene dos aplicaciones. |
| Importación nueva | Se comprobó una copia de esquema 35 con cuatro listas, cuatro reescrituras y 107 reglas personales. Se mantiene la regla de comprobación del gestor. El perfil de red, las cuentas, los límites y los servidores de salida proceden de la instalación nueva. |
| Estado y mantenimiento | Repetir el instalador ofrece el menú de mantenimiento. Se compara la identidad de los servicios, las cuentas y el certificado antes y después de consultar el estado y repetir el mismo paquete. |
| Arranque y recuperación | En una máquina virtual se pasó desde 1.4.4 a 1.4.6, se volvió a 1.4.4 y se aplicó otra vez 1.4.6. Se verificaron los puertos, el filtrado y los datos del panel a lo largo de cuatro arranques. |
| Reglas de red | La prueba local de dieciséis redes comprueba el orden de retirada de las redirecciones. Las pruebas en Linux usan reglas reales en una red virtual cerrada, con redes de gestión e invitados y puertos alternativos. |

### Recorridos de instalación y recuperación

- **Uso desde una consola.** Se completaron 18 recorridos en texto y 14 en color en máquinas virtuales aisladas. Son 121 y 95 sesiones de terminal respectivamente, con repeticiones intencionales. Incluyen cancelar antes de instalar, corregir una red, detectar un puerto ocupado, perder la conexión, rechazar un paquete alterado, reparar y desinstalar. Los diálogos de color se probaron con teclas reales en una pseudoterminal.
- **Pantallas pequeñas.** Se ensayaron el catálogo de dos aplicaciones y la vista de 20 fichas desde 30 columnas y 12 filas hasta 96 columnas y 30 filas. Se probó marcar en varias páginas, filtrar, desmarcar desde el resumen y volver a la lista sin perder el resto de la selección. Los dos modos de demostración terminan sin iniciar una sesión SSH.
- **Servicios y firmware.** Tres secuencias de cuatro, siete y cuatro arranques probaron el cambio de versión, la recuperación de los servicios y la pérdida de archivos de inicio. Se simularon versiones de sistema y de Network incompatibles y una interfaz que aparece tarde. Se verificó el DNS de referencia por UDP y TCP desde dos redes cuando el filtro no podía arrancar.
- **Tailscale y DNS simultáneos.** En dos máquinas aisladas con un servidor de coordinación local se actualizaron las reglas desde 1.4.4, se repitió el paquete y se reiniciaron ambas máquinas. En dos caídas provocadas de AdGuard, el DNS nativo local respondió por UDP y TCP tras 256 y 297 ms. El filtrado local y por Tailscale volvió a los 11,116 y 11,130 s. El cliente remoto alcanzó la LAN y el destino del nodo de salida durante la recuperación. El proceso de Tailscale se mantuvo activo. Los tiempos dependen del entorno. Las peticiones que atiende el DNS nativo durante la recuperación pueden pasar sin filtrar.
- **Actualización de aplicaciones.** Con el servicio de actualización en ejecución se adelantó la antigüedad de su última revisión. Respetó el plazo de 24 horas y rechazó un archivo con huella incorrecta. Al cumplirse el plazo de reintento de una hora, actualizó AdGuard Home de 1.0.2 a 1.0.3 y Tailscale de 1.106.4 a 1.106.6. Reiniciar el actualizador no produjo una descarga duplicada. El ensayo usa binarios reales y un origen de descargas local controlado.
- **Actualización de listas.** Con el panel real de AdGuard Home 1.0.3 se pasó de 1.002 a 1.003 reglas en una lista de prueba. Un equipo de la LAN virtual obtuvo la nueva respuesta por UDP y TCP. Se conservó tras repetir la instalación y reiniciar AdGuard. El cambio del propio ejecutable desde la web permanece deshabilitado. Lo realiza el gestor.

### Cómo interpretar una pérdida por UDP

Se reprodujo la misma carga de consultas sobre una copia aislada de AdGuard. Dos clientes consultaban un nombre cuyo bloqueo conocíamos. Un tercero envió 59 consultas por segundo durante 14 segundos a un nombre rechazado por control de acceso. El límite de 50 consultas por segundo compartido por la subred dejó pasar 43 de las 56 pruebas de los otros dos clientes. Al repartir la cuota por IPv4 o desactivarla pasaron las 56. Otra repetición con el límite compartido dio 42 de 56. Una entrada descartada antes del control de acceso puede consumir cuota sin aparecer en el historial.

La prueba comprueba un mecanismo de AdGuard. Por sí sola no determina la causa de un fallo en otra instalación. Comprueba los puertos, el primer intento por UDP y TCP, los registros del gateway y el uso de recursos antes de cambiar el límite.

### Qué queda por probar en equipos físicos

El DNS por subred y el de Tailscale de esta versión usan cadenas propias para evitar los comentarios que UniFi intentaba interpretar como reglas internas. Falta confirmar en un equipo físico que desaparezcan esos avisos después de una reprovisión, que Site Manager conserve la conexión remota y que la recuperación sobreviva a una actualización real de UniFi. La versión de software por sí sola no determina la compatibilidad de cada modelo.

## Panel, arranque y recuperación del DNS en 1.4.5

Revisión de laboratorio. La versión 1.4.4 se probó en un UCG Fiber físico con el mismo firmware y sin reiniciar. En una máquina virtual, al simular una versión de UniFi OS o Network no admitida, las aplicaciones quedaron detenidas. El DNS de referencia respondió por UDP y TCP, pero el puerto del panel aceptaba conexiones y devolvía HTTP 502. La corrección enlaza el arranque del panel con el estado de AdGuard.

| Ensayo en una máquina virtual aislada | Qué se comprobó |
| --- | --- |
| Siete arranques sobre un mismo disco | Instalación, pérdida de los archivos de inicio, reparación manual, restauración con un mecanismo de arranque ya presente, cambio de OS y de Network por separado, retorno a versiones compatibles y desinstalación. Al simular incompatibilidad, el puerto HTTPS se cerró y el DNS de referencia respondió por UDP y TCP en dos redes. |
| Cuatro arranques para probar la vuelta atrás | Se pasó de 1.4.4 a 1.4.5, se reinició la máquina, se recuperó la 1.4.4 y se comprobó que los enlaces de inicio coincidían con los originales. Se volvió a arrancar y a actualizar. Se comprobaron los datos, el certificado, los puertos, las listas y las reescrituras. |
| Parada y arranque de AdGuard | Con AdGuard detenido se cerró el panel y respondió el DNS de referencia. Se recuperaron el panel, la restricción de acceso y el filtrado tras arrancar AdGuard. El proceso de Tailscale permaneció activo durante esta comprobación. |

### Cierre inesperado de AdGuard

Se forzó el cierre del proceso en máquinas desechables con dos redes. Se consultó el mismo dominio de bloqueo por UDP y TCP desde las dos redes. El DNS de respaldo devolvía una dirección de prueba diferente. Esto permite distinguir entre una respuesta filtrada, una respuesta de respaldo y una consulta sin respuesta.

La 1.4.4 puede mantener la redirección al proceso que acaba de cerrarse hasta que llega el control periódico o se reinicia el servicio. En esta revisión, systemd detiene también el servicio de redirección. Al detenerse, este retira sus reglas. Una respuesta del DNS nativo durante la recuperación puede carecer del filtrado de AdGuard.

Se repitió esta comparación cuatro veces por versión en Linux x86-64. Cada vez se arrancó el sistema desde el mismo disco y se provocó la salida del proceso a los 0, 4, 8 o 12 segundos de verificar su estado. Los tiempos indican la primera ronda en que las dos redes respondieron con ambos protocolos desde el cierre del proceso.

| Tiempo de espera previo al cierre | Respaldo con 1.4.4 | Respaldo con 1.4.5 |
| --- | --- | --- |
| 0 s | Se observó directamente el filtrado a los 10,75 s | 0,47 s |
| 4 s | 10,30 s | 0,44 s |
| 8 s | 6,35 s | 0,47 s |
| 12 s | 2,36 s | 0,47 s |

El filtrado se recuperó en unos 10 a 11 segundos en ambas versiones. Son mediciones puntuales en un entorno virtual con una consulta por combinación cada 250 ms más el tiempo de respuesta. Pueden perderse consultas durante el cambio. Este ensayo comprueba la salida del proceso. Un proceso bloqueado que continúe en ejecución depende de la comprobación periódica.

En una prueba adicional con dos máquinas virtuales se actualizó de 1.4.4 a 1.4.5 con el DNS de Tailscale activado. El segundo equipo probó el acceso a la subred y al nodo de salida. Se forzó una caída de AdGuard antes y después de reiniciar ambas máquinas. El cliente recibió respuestas del DNS nativo por UDP y TCP mientras se recuperaba AdGuard. El proceso de Tailscale conservó su identidad y siguió transportando tráfico. El filtrado remoto se reanudó automáticamente.

### Cambios de interfaz y diagnóstico

También se ensayó la suspensión temporal del proceso sin cerrarlo. En el laboratorio, el primer control completo por UDP y TCP con el DNS de respaldo llegó a los 16,82 segundos con la 1.4.4 y a los 15,51 segundos con esta revisión. Al reanudar el proceso, el filtrado volvió en las dos redes. Es un caso distinto de la terminación inesperada.

Durante el recorrido visual se detectó que el resumen de la propuesta de Tailscale podía indicar «conectado» antes de la vinculación. La pantalla ahora identifica las opciones por confirmar. Al consultar un nodo ya vinculado se muestra su estado real por separado.

En una instalación limpia, la comprobación de los servicios se ejecuta antes de activar las reglas DNS y las actualizaciones. El asistente distingue esas fases. El menú de diagnóstico conserva los avisos de servicios inactivos y modo manual. Cuando una comprobación falla, se muestran los detalles y se conserva el código de error. La pantalla final incluye la huella SHA-256 del certificado de AdGuard para compararla en el navegador.

### Qué queda fuera

Se simularon los cambios de versión y de archivos del sistema. Una actualización de firmware real puede modificar otros componentes. El equipo físico conserva la versión 1.4.4.

## Recuperar una actualización interrumpida

En la 1.4.3 se reprodujo un fallo de recuperación al conservar el enlace temporal justo antes de cambiar de versión. Las aplicaciones respondían, pero el menú podía indicar que se había recuperado la instalación anterior aunque se hubiera seleccionado la candidata. La 1.4.4 valida el enlace, comprueba el destino final y guarda el estado de recuperación hasta completar las verificaciones.

| Entorno de laboratorio | Resultado comprobado |
| --- | --- |
| Tres momentos de una interrupción | Se reprodujo el estado de los archivos antes de preparar el enlace, con el enlace temporal creado y tras cambiar el enlace activo. Se recuperó el directorio original en los tres casos desde el menú 1.4.4 y también desde una descarga 1.4.4 sobre una instalación 1.4.3. |
| Mismo disco virtual en cinco arranques | Se instaló 1.4.3, se añadió una regla y una reescritura mediante la interfaz HTTPS y se actualizó a 1.4.4. Se volvió a crear el estado de una actualización incompleta con ambos programas reales. Después de arrancar se reparó con el asistente nuevo, se comprobó el retorno a 1.4.3 y se actualizó otra vez. |
| Repetición y retirada | Con 1.4.4 se comprobó la segunda ejecución, la desinstalación conservando los datos, el arranque sin servicios tras desinstalar y la reactivación con un arranque posterior. Se validaron la contraseña, el certificado, las listas, la regla y la reescritura por UDP y TCP desde dos redes. |
| Archivos ajenos | Se pusieron un directorio, un archivo, un enlace roto y dos enlaces no reconocidos en el lugar reservado para la transición. La reparación se detuvo sin cambiar esos objetos ni reiniciar servicios. |

Los cortes se simularon preparando los estados de disco en una máquina virtual aislada. El cambio del identificador de arranque se verificó en cada ciclo. El ensayo no mide los efectos de un fallo eléctrico sobre el almacenamiento físico.

Si se interrumpe una actualización del gestor anterior, pega el comando de la versión nueva, elige **Reparar** y confirma con `REPARAR`. Elige después **Estado y diagnóstico**. Compara los servicios y la versión, comprueba el panel y el DNS, y vuelve a actualizar cuando la instalación esté operativa.

## Recorrido de usuario en 1.4.4

En el Fiber físico se descargó la versión 1.4.4 desde GitHub, se actualizó desde 1.4.3, se abrió el menú instalado y se volvió a ejecutar el comando. Se verificaron los 29 archivos del paquete y se mantuvieron los procesos de los servicios, las listas, la configuración, el certificado y la identidad de Tailscale. Las 110 rondas de control durante la operación respondieron al DNS público, al marcador de bloqueo por UDP y TCP, al panel HTTPS y a la consola local. Se comprobó también el acceso por Site Manager.

En máquinas virtuales ARM64 y ARMv7 se usaron los binarios de cada arquitectura para instalar ambas aplicaciones, solo AdGuard y solo Tailscale. También se ensayó la selección de redes. Las pruebas emulan el procesador y el entorno de UniFi. La compatibilidad con otros modelos de gateway requiere comprobaciones físicas.

Se ejecutaron de nuevo los tres modos de instalación desde una terminal interactiva. El asistente recibió una respuesta solo al aparecer la pregunta correspondiente. En total se cubrieron 27 escenarios, con 179 ejecuciones y 507 respuestas. Se comprobaron los códigos de salida esperados, incluidos los rechazos deliberados. Se ensayaron los dos comandos de descarga contra un servidor HTTPS de laboratorio. Para los casos de vinculación se usó un controlador privado de prueba.

En otro ensayo se conectaron dos máquinas virtuales independientes por un enlace privado, sin tarjeta de red física. La primera ejecutó el gestor, AdGuard y el nodo de Tailscale. La segunda fue el cliente. Se mantuvo actividad durante el paso de 1.4.3 a 1.4.4.

| Momento | Resultado |
| --- | --- |
| Antes | Se comprobó el DNS filtrado por UDP y TCP, el acceso a un servicio de la LAN y el uso de una salida simulada. |
| Durante | Se recibieron las 68 respuestas DNS, 18 respuestas web y 18 respuestas UDP de prueba. Los procesos de los servicios conservaron sus identificadores. |
| Después | Se repitió el comando y se detectó el mismo paquete. Tras volver a arrancar las dos máquinas con sus discos originales se conservó la identidad de cada nodo. Se esperó a que el cliente recuperase la ruta y se repitieron con éxito las comprobaciones de tráfico. |

Para repetir la comprobación en otra red, usa un cliente externo que tenga acceso autorizado. Asegúrate de que la dirección consultada se alcanza por Tailscale, prueba un servicio conocido por IP y contrasta una consulta bloqueada con otra permitida en el registro de AdGuard. Si has activado la salida, selecciónala también en el cliente y comprueba su conexión a Internet. Repite las comprobaciones tras reiniciar. En Site Manager abre la aplicación Network y verifica las sedes antes y después.

## Recorrido de usuario en 1.4.3

Se arrancaron máquinas desechables x86-64 sin salida a Internet y con datos de identificación y cadenas de UniFi simulados. Cada prueba de instalación comenzó sin el directorio de la aplicación. Una terminal interactiva recibió una sola línea, esperó cada pregunta y eligió las respuestas por el texto del menú. Un servidor HTTPS local entregó el ZIP, los binarios oficiales verificados y una lista de prueba. El comando privado usó una URL temporal del laboratorio. El comando público se ensayó contra ese mismo servidor.

| Recorrido | Qué se comprobó |
| --- | --- |
| Primera instalación | Ambas aplicaciones, solo AdGuard y solo Tailscale. Las opciones predeterminadas se aceptaron con Intro. Se comprobó que los servicios omitidos no se instalasen. Se probó la línea desde Bash y desde `sh`. |
| AdGuard | Inicio de sesión HTTPS con la contraseña generada, restricción por IP, consulta permitida, filtro por lista, usuario de administración y ausencia de contraseña al repetir el comando. |
| Redes | Un ordenador, toda la red principal, varias redes y servicio local. Se usaron prefijos /23, /27 y /30, una zona personalizada, invitados y una IP de router distinta de la primera disponible. Se excluyeron dos interfaces con rutas por defecto, un túnel y una interfaz ambigua. Se comprobó que se respetase un bloqueo previo. |
| Corrección de respuestas | IP de invitados, menú fuera de rango, red duplicada, red principal ausente y nombre no válido. Se repitió la pregunta. Cancelar antes de confirmar conservó el sistema intacto. Interrumpir durante la elección opcional de Tailscale conservó el panel y el DNS ya instalados. |
| Descargas | Enlace caducado, script o publicación ausentes, ZIP dañado, binario ausente o incorrecto y lista no válida. Se verificó la ausencia de cambios persistentes. |
| DNS sin respuesta válida | Se retiraron las reglas y se conservaron el panel y las actualizaciones. Tras desactivar una lista de prueba que devolvía una dirección nula y corregir las respuestas, se activó de nuevo el filtrado desde el menú. |
| Mantenimiento | Diagnóstico, modo automático y manual, repetición sin duplicar, retirada del DNS, desinstalación conservando datos y reparación con la misma cuenta y certificado. |
| Puertos alternativos | Con 1053, 13000 y 13443 ocupados se eligieron 1054, 13001 y 13444. Se probó pasar de 1.4.2 a 1.4.3 con los servicios activos, ejecutar de nuevo, rechazar un instalador antiguo y volver a 1.4.2 desde el menú. |
| Tailscale | Además de la prueba sin vincular con el ZIP original, se usó una copia de laboratorio que dirigía los dos comandos de conexión a un Headscale aislado. Se aprobó la vinculación sencilla y avanzada, la subred y la salida. Se probaron la pausa, reanudación, cambio de nombre, retirada de rutas y filtrado DNS remoto. |
| Protección de datos existentes | Se detuvo antes de instalar con un directorio ajeno, una unidad ajena, otra instancia de Tailscale, almacenamiento insuficiente, versión incompatible o ausencia de una LAN de gestión. |

Además, se probaron dos terminales intentando instalar simultáneamente. Solo una llegó a instalar, se generó una sola cuenta y la otra se detuvo. La exclusión de operaciones simultáneas también protegió la retirada del DNS. Con una instalación en uso se ensayaron siete errores de descarga y dos consultas de actualización con el servidor de versiones sin servicio. Se conservó el acceso a la instalación y la siguiente comprobación se completó.

Se detuvo voluntariamente AdGuard en la máquina virtual dos veces. Un servidor de prueba en el puerto nativo respondió a ambas redes por UDP y TCP mientras AdGuard estuvo parado. Al iniciarlo de nuevo, el filtrado se recuperó y Tailscale conservó su proceso. Se ensayaron también la retirada y la reactivación de las reglas desde el menú.

### Memoria y límite de consultas

Al preparar en macOS el paquete para ARM64 con los mismos archivos en caché, el pico de memoria del proceso de empaquetado bajó de 111,4 a 36,6 MiB al copiar los ejecutables por bloques. Se compararon el contenido y los permisos de los ejecutables para ARM64, ARMv7 y x86-64. El consumo en ejecución del router se mide aparte.

Otro ensayo aislado usó ocho IP de la misma subred, respuestas locales y un límite de 50 consultas por segundo. A 40 consultas UDP por segundo en total se recibieron las 80 respuestas. A 120 por segundo durante cuatro segundos se recibieron 200 de 480 al agrupar por /24 y 480 de 480 al limitar por dirección /32. Un solo cliente a 120 consultas por segundo siguió limitado en ambos casos. Esto mide la política de AdGuard. El rendimiento máximo de cada router depende del equipo y de la carga. Las instalaciones nuevas usan /32 para IPv4. Una configuración existente conserva sus ajustes.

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
| DNS remoto en 1.4.2 | Se confirmó que las consultas remotas por el puerto 53 no aplicaban el filtro. Tras activar la opción desde el menú, se comprobaron una respuesta permitida, el bloqueo y cuatro reescrituras por UDP y TCP a través de Tailscale. La resolución propia del sistema se conservó. |
| Observación durante el cambio | En 56 rondas hubo una ronda sin respuesta DNS UDP y otra sin respuesta del panel. La siguiente ronda de cada sonda fue correcta. En las 90 rondas inmediatas de seguimiento se obtuvieron todas las respuestas esperadas. |

Se ejecutó en el Fiber el comando generado desde el ZIP privado 1.4.3. Se probó el estado, el cambio de gestor de 1.4.2 a 1.4.3, el menú local y la segunda ejecución. Se conservaron los procesos, la configuración, los filtros, el certificado, la identidad y las rutas. Durante 115 rondas el bloqueo por UDP y TCP, el panel y el puerto local de UniFi respondieron en todas. Una consulta pública no se validó en el cliente, aunque el servidor la registró sin error. Después se comprobaron de nuevo las cuatro reescrituras, el bloqueo y la resolución por Tailscale. Site Manager mostró las tres sedes en línea y dos enlaces SD-WAN conectados.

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

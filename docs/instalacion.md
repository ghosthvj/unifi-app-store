# Primera instalación en el gateway

[Guía visual](README.md) · [Tailscale](tailscale.md) · [Mantenimiento](mantenimiento.md) · [Recuperación](recuperacion.md)

[Cómo empezar en cuatro pasos](../README.md#cómo-empezar) · [Vincular Tailscale](#7-aprueba-el-enlace-de-tailscale) · [Comprobar el DNS](#9-prueba-antes-de-cambiar-dhcp)

## 1. Abre la consola y pega la línea

**Antes de instalar**, comprueba [los requisitos](../COMPATIBILIDAD.md), guarda una copia de UniFi y apunta el DNS actual. Usa la red local. Revisa el [aviso de UniFi sobre el acceso por consola](https://help.ui.com/hc/en-us/articles/204909374-Connecting-to-UniFi-with-Debug-Tools-SSH).

**En el Mac**, abre Terminal. Necesitas Python 3.9 o posterior y [GitHub CLI](https://cli.github.com/) con acceso al repositorio privado. Si aún no tienes sesión, ejecuta `gh auth login`. Después pega esta línea.

```sh
gh api -H 'Accept: application/vnd.github.raw+json' repos/jcastro/unifi-app-store/contents/comando.py | python3 -IB - --copiar
```

Espera a ver **Comando temporal copiado**. No compartas ni grabes el contenido del portapapeles. Si el enlace caduca, repite el paso.

![Terminal del Mac tras generar la línea temporal desde la carpeta del ZIP con GitHub CLI](capturas/00-preparar-en-mac.png)

**En UniFi Network**, abre **Dispositivos → tu router → Ajustes → Debug**. No necesitas activar SSH para entrar en Debug. Acepta el aviso si estás de acuerdo. Pega con **⌘V** y revisa que la línea esté completa antes de pulsar Intro. Ubiquiti desaconseja pegar líneas largas en Debug. El router descarga y comprueba el ZIP. Si Debug recorta la línea, cancela con Ctrl+C y usa SSH local. Si ves **Hay una instalación**, ve a [Mantenimiento](mantenimiento.md).

<details>
<summary>Linux, otra versión o instalación por SSH</summary>

Descarga de [Releases](https://github.com/jcastro/unifi-app-store/releases) el ZIP de UniFi App Store y su `.sha256`. [Comprueba la descarga](../DISTRIBUCION.md#comprobar-el-archivo) y descomprime el ZIP.

- **Linux** · Con GitHub CLI conectado a tu cuenta, ejecuta `python3 -IB comando.py` desde esa carpeta. Copia la línea resultante en Debug o SSH del router.
- **Mac** · Abre `Copiar-comando.command` desde la carpeta de la versión elegida y pega el resultado en el router.
- **Instalación desde el ordenador por SSH** · Abre `Instalar.command` en macOS o ejecuta `sh instalar.sh`. Necesitas Python 3.9 o posterior, OpenSSH y curl. Para AdGuard se usa `htpasswd` o la biblioteca del sistema en Linux. Revisa la huella SSH antes de aceptar. Cierra el acceso temporal al terminar.

</details>

## 2. Elige las aplicaciones

Marca con **Espacio** las aplicaciones que quieras y pulsa **Intro**. La franja sigue al cursor y las casillas `[x]` indican qué se instalará. Para cancelar, escribe `q` y pulsa Intro.

![Selector individual sin ninguna aplicación marcada con el comando privado](capturas/01a-menu-privado.png)

Si la consola no admite flechas, escribe `1` para AdGuard, `2` para Tailscale o `1,2` para ambos. Pulsa Intro para marcar y otra vez para continuar. Repite el número para desmarcarlo.

<details>
<summary>Ver las tres combinaciones de aplicaciones</summary>

![Solo AdGuard Home marcado antes de confirmar la selección](capturas/01b-selector-adguard.png)

![Solo Tailscale marcado con la flecha abajo y la barra espaciadora](capturas/01c-selector-tailscale.png)

![AdGuard Home y Tailscale marcados en el mismo selector](capturas/01d-selector-ambas.png)

</details>

El encabezado indica qué aplicación estás configurando y cuántas has elegido. Si solo instalas una, verás **Aplicación 1 de 1**. Pulsa **Intro** para aceptar la opción resaltada o **3** para personalizar esa aplicación.

![Las dos preguntas de la primera instalación con el nombre y la posición de cada aplicación](capturas/01h-asistente.png)

Con **solo Tailscale**, pasa a [la pregunta de vinculación](#elige-si-quieres-vincular-tailscale). Con **solo AdGuard**, omite las instrucciones de Tailscale.

<details>
<summary>Practicar sin conectar al router y recorrer un catálogo de 20 fichas</summary>

Con Python 3.9 o posterior, abre la carpeta del proyecto en macOS o Linux. Estas vistas previas terminan sin aplicar cambios.

| Vista previa | Comando |
| --- | --- |
| Asistente completo con datos de ejemplo | `sh instalar.sh --demo-asistente` |
| Tres aplicaciones, incluida una de ejemplo | `sh instalar.sh --demo-asistente 3` |
| Selector de aplicaciones | `sh instalar.sh --demo` |
| Menú de mantenimiento | `sh instalar.sh --demo-menu` |
| Acceso al panel de AdGuard | `sh instalar.sh --demo-panel` |

Para prescindir del color usa `NO_COLOR=1 sh instalar.sh --demo`. Si tu terminal admite colores pero no los detecta, prueba `FORCE_COLOR=1 sh instalar.sh --demo`.

En el catálogo de prueba, `n` y `p` cambian de página, `/vpn` busca y `*` muestra las casillas marcadas.

```sh
sh instalar.sh --demo 20
```

La vista previa incluye las dos aplicaciones reales y 18 fichas ficticias. El número de filas por página se adapta al tamaño de la terminal.

![Catálogo de demostración con veinte fichas repartidas en cinco páginas](capturas/01e-catalogo-ampliado.png)

Marca AdGuard Home con Espacio, escribe `/vpn` y pulsa Intro. Tailscale conserva el número 2. Márcalo con Espacio. AdGuard Home se mantiene en el resumen aunque ya no se vea su ficha.

![Resultado de buscar VPN con AdGuard Home y Tailscale aún seleccionados](capturas/01f-busqueda-vpn.png)

Escribe `/` para recuperar el catálogo y `p` para saltar a la última página. Pulsa Intro después de cada comando. Marca la ficha `20`, revisa las marcadas con `*` y pulsa Intro de nuevo para salir del ensayo.

![Vista de las tres casillas seleccionadas en páginas diferentes de la demostración](capturas/01g-revisar-marcadas.png)

Las fichas de demostración solo aparecen con `--demo 20`. El instalador comprueba que la combinación elegida esté admitida antes de iniciar las descargas.

</details>

<details>
<summary>Alternativa para una versión concreta si GitHub llega a ser público</summary>

El [enlace permanente de la versión estable](https://unifi.jonatancastro.com/) funciona con el repositorio privado. Para ensayar versiones privadas usa el paso 1. La siguiente alternativa fija una versión de GitHub y solo funciona si sus archivos son públicos.

```bash
( instalador=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.11/install.sh) && bash -c "$instalador" )
```

![Descarga simulada del instalador público y primera pregunta del asistente](capturas/01-aplicaciones.png)

</details>

<details>
<summary>Qué cambia con una sola aplicación</summary>

**Solo AdGuard Home**. Completa los pasos 3 a 6. El asistente omite la vinculación de Tailscale y pasa directamente al panel.

![Resumen previo de la instalación exclusiva de AdGuard Home](capturas/11-solo-adguard.png)

![Fin de la instalación de AdGuard Home con la contraseña y la huella ocultas](capturas/12-acceso-a-adguard.png)

**Solo Tailscale**. El asistente omite las preguntas de AdGuard. Elige [cómo vincular Tailscale](tailscale.md) o déjalo pendiente. Después confirma con `INSTALAR`.

![Resumen de Tailscale sin activar DNS ni instalar AdGuard Home](capturas/13-solo-tailscale.png)

![Resultado de instalar únicamente Tailscale y dejar la cuenta pendiente](capturas/14-nodo-pendiente.png)

</details>

## 3. Indica desde dónde vas a administrar AdGuard

Escribe la **IP local del ordenador** donde abrirás el panel. Por SSH puede aparecer ya detectada. La IP de las capturas es de ejemplo.

![Comprobación de versiones, memoria, interfaces y pregunta por la IP del ordenador](capturas/02-ip-del-ordenador.png)

Reserva esa IP en UniFi para que el permiso siga asociado al mismo equipo.

## 4. Decide quién usará el DNS

- **Intro** filtra las consultas de tu equipo a la IP del router. Para ampliar esta prueba necesitarás reinstalar.
- **2** filtra las consultas de toda la red indicada al router. El panel sigue reservado a tu equipo en ambos casos.
- **3** abre las opciones avanzadas de AdGuard. Puedes incluir otras redes, dejar el DNS de UniFi o dar acceso al panel a más equipos.

<details>
<summary>Opciones avanzadas de AdGuard · elegir redes y acceso al panel</summary>

![Selección de un equipo, toda la red principal, varias redes o solo el servicio local](capturas/03-alcance-del-dns.png)

| Elige | Cuándo usarlo |
| --- | --- |
| **Intro** · Solo este ordenador para probar | Para comprobar el filtro con un cliente. También se restringe el acceso dentro de AdGuard. Ampliar este modo requiere preparar una instalación nueva. |
| **2** · Toda la red 1 | Para incluir todos los clientes de la LAN de gestión que consulten al router. Es el alcance necesario en esa LAN para usar el [DNS remoto de Tailscale](tailscale.md). |
| **3** · Elegir varias redes | Para incluir además otras LAN o VLAN detectadas. Verifica cada prefijo y el aislamiento de invitados. |
| **4** · Solo servicio local y panel | Para abrir la web y preparar AdGuard dejando el puerto 53 de los clientes en UniFi. El DNS de AdGuard escucha en el propio gateway. |

**Si eliges varias**, escribe los números separados por comas. Hay que incluir la red 1. Por ejemplo, escribe `3` y después `1,2` para las dos primeras redes. Elige solo las redes a las que quieras aplicar el filtrado.

<details>
<summary>Ver un ejemplo con dos redes</summary>

![Dos redes seleccionadas para el filtro y acceso al panel reservado al ordenador](capturas/04-varias-redes.png)

</details>

### Elige quién puede abrir el panel

En el modo avanzado el acceso a la web se elige por separado. Pulsa **Intro** para autorizar solo tu equipo en una instalación nueva. Si añades otros, incluye también el tuyo.

| Escribe | Resultado en el ejemplo |
| --- | --- |
| `?` | Muestra las IP vistas recientemente por el router y sus códigos. Si falta un equipo, escribe su IPv4. |
| `E1,E2` | Autoriza solo esas dos IP. Reserva las direcciones en DHCP porque el permiso sigue a la IP. |
| `1,E3` | Autoriza la primera red completa, incluidos equipos futuros, y un equipo de la segunda. |
| `1,2` | Autoriza las dos redes completas. Comprueba los prefijos antes de aceptar. |

El panel sigue pidiendo contraseña. El selector excluye las redes de invitados identificadas y las interfaces ambiguas. UniFi puede bloquear el acceso entre redes.

![Redes disponibles y códigos de los equipos detectados al escribir el signo de interrogación](capturas/04c-acceso-panel.png)

<details>
<summary>Comparar los resúmenes para un cliente, una LAN o servicio local</summary>

Un único cliente figura como `10.30.1.34`, equivalente a `10.30.1.34/32`.

![Resumen con un único cliente DNS permitido](capturas/18a-un-cliente.png)

La red completa tiene el origen `10.30.0.0/23`.

![Resumen con toda la LAN de gestión permitida](capturas/18b-una-lan.png)

Con el servicio local, el DNS de AdGuard escucha en `127.0.0.1`. El panel conserva su IP de gestión.

![Resumen del panel sin activación del puerto DNS de los clientes](capturas/18c-servicio-local.png)

</details>

<details>
<summary>Ejemplo con una VLAN y una zona personalizada</summary>

En otra instalación de prueba había una tercera opción. La interfaz `br0.101` estaba en la zona `CUSTOM17` y la dirección del router terminaba en `.2`. Se escribió `3,1,2` para comprobar los tres orígenes, sin suponer que la IP de cada gateway acabara en `.1`.

![Selección de una tercera red en una zona personalizada](capturas/04b-zona-personalizada.png)

![Resumen de las tres redes con máscaras diferentes y sus direcciones de escucha](capturas/04c-tres-redes.png)

Si la interfaz, el origen o la política no se reconocen, detente y revisa [las condiciones de compatibilidad](../COMPATIBILIDAD.md). No fuerces una asignación a otra zona.

</details>

</details>

> **El asistente conserva DHCP.** Si un dispositivo ya consulta la IP del router, el filtro puede afectarle en cuanto confirmes la instalación. Si usa otro servidor, seguirá haciéndolo hasta que cambie su configuración. Pueden intervenir también el DNS cifrado, IPv6 y las políticas previas de UniFi.

### Elige si quieres vincular Tailscale

Pulsa **Intro** para vincular `unifi-gateway` al terminar, con las conexiones entrantes bloqueadas y sin compartir redes. Escribe **1** para hacerlo otro día. Con **3** puedes [cambiar el nombre, compartir redes o activar el nodo de salida](tailscale.md#b-vinculación-avanzada).

## 5. Revisa el resumen

Comprueba a quién se aplica el filtro, quién puede abrir el panel y si se vinculará Tailscale. Escribe `INSTALAR` para continuar. Cualquier otra respuesta cancela la instalación.

![Resumen de la vista previa con las opciones predeterminadas de AdGuard y Tailscale](capturas/05-revisar-e-instalar.png)

<details>
<summary>Ejemplo avanzado con dos redes y el panel reservado a un equipo</summary>

![Resumen por aplicación después de configurar las dos desde el modo avanzado](capturas/05b-resumen-avanzado.png)

</details>

<details>
<summary>Qué pasa si un puerto está ocupado</summary>

El puerto 53 es el que usan los clientes. `1053` es el puerto alternativo de AdGuard y `13443` es el puerto HTTPS habitual. Si están ocupados pueden cambiar. Usa siempre el resultado de tu instalación.

![Elección automática de puertos alternativos cuando los habituales ya están ocupados](capturas/19-puertos-alternativos.png)

</details>

## 6. Deja terminar las tres fases

El instalador verifica los archivos, prueba las aplicaciones en una red aislada y activa los servicios elegidos. Deja la comprobación de actualizaciones en modo diario. Mantén la consola abierta.

**Avisos previstos** · `NeedsLogin` indica que falta vincular Tailscale. Con `netfilter=off`, UniFi gestiona el cortafuegos.

<details>
<summary>Ver la descarga, la prueba y la activación de una versión anterior con más detalles en pantalla</summary>

![Prueba temporal con verificación de archivos, red aislada y comprobación del bloqueo](capturas/06-prueba-aislada.png)

El código HTTP 401 confirma que el panel interno rechazó una petición sin credenciales.

![Segunda fase con la lista inicial de AdGuard, el panel y los puertos](capturas/07-instalacion.png)

![Comprobación de versiones, servicios activos, DNS y protección del panel](capturas/07b-servicios.png)

En el laboratorio la nube figura sin confirmar. Comprueba [Site Manager](https://unifi.ui.com/) desde tu red.

![Verificación de las reglas de las dos redes y del puerto 53](capturas/08-red-y-actualizaciones.png)

![Correspondencia entre cada subred y el gateway al que se deben dirigir las consultas](capturas/08b-comprobacion-local.png)

</details>

## 7. Aprueba el enlace de Tailscale

Si elegiste vincularlo, abre el enlace privado de tu terminal y autoriza el router. Comprueba el nombre en [Machines](https://login.tailscale.com/admin/machines). Si lo dejaste pendiente, puedes [vincularlo desde el menú](tailscale.md#a-vinculación-simple) cuando quieras.

## 8. Guarda la contraseña y abre el panel

**Guarda la contraseña de `admin`. Solo aparece una vez.** Evita grabar esta pantalla. La captura oculta la contraseña y la huella.

![Instalación terminada, Tailscale pendiente, URL de AdGuard, credenciales protegidas y acceso al menú](capturas/10-fin-y-acceso.png)

Desde el equipo autorizado, abre la **URL HTTPS que muestra el instalador**. Compara la huella SHA-256 del certificado con la de la consola. Si difieren, detente. Si coinciden, inicia sesión con `admin` y comprueba que **Protección** esté activa.

<details>
<summary>Ver la pantalla de acceso y el panel</summary>

![Acceso al panel de AdGuard Home en español con los dos campos vacíos](capturas/10a-acceso-web.png)

En el panel aparecerán las consultas que hagas en el siguiente paso.

![Panel de control en la red de prueba con la protección activada y clientes de laboratorio](capturas/10b-panel-de-control.png)

</details>

Una instalación nueva incluye una lista inicial. Configura tus filtros, servidores DNS, clientes y reescrituras en el panel o consulta la [importación avanzada](../AVANZADO.md) antes de migrar una instalación anterior.

## 9. Prueba antes de cambiar DHCP

Si instalaste solo Tailscale, comprueba el nodo en [Machines](https://login.tailscale.com/admin/machines) y el acceso a [Site Manager](https://unifi.ui.com/).

Con AdGuard, desde el ordenador autorizado, sustituye la IP de ejemplo por la del router en tu red. Esta prueba se aplica a los modos que activan el puerto 53.

```sh
dig @10.30.0.1 ucg-block.test A +short
dig @10.30.0.1 ucg-block.test A +tcp +short
dig @10.30.0.1 example.org A +short
dig @10.30.0.1 unifi.ui.com A +short
```

- Las dos primeras deben devolver `0.0.0.0`. Conserva la regla de control `ucg-block.test`. Los otros nombres deben resolver a direcciones utilizables.
- Abre el registro de consultas de AdGuard y confirma que recibió las peticiones. Prueba también tus dominios internos. Repite desde **un cliente de cada red elegida**, con la IP del router de esa red.
- Comprueba que puedes abrir la consola en Site Manager y acceder a las sedes y VPN que utilizas. Si algo falla, revisa [cómo recuperar el DNS](recuperacion.md) antes de continuar.

<details>
<summary>Ver el resultado en el cliente y en el registro DNS</summary>

Así se ven las cuatro consultas en el cliente de laboratorio. Al estar aislado de Internet usamos dos reescrituras de prueba para `example.org` y `unifi.ui.com`. En tu red verás sus direcciones reales. No copies las reescrituras ni las IP de la captura.

![Consultas de bloqueo por UDP y TCP y dos respuestas de prueba desde el cliente](capturas/10c-dns-del-cliente.png)

En **Registro de consultas**, busca la IP del ordenador de prueba. Aquí se ven las cuatro consultas ordenadas de más reciente a más antigua. Las dos de `ucg-block.test` aparecen como **Bloqueado**. Las otras dos indican **Reescrito** por las condiciones de la prueba.

![Registro de AdGuard filtrado por la IP del cliente con los dos bloqueos y las dos reescrituras](capturas/10d-registro-de-consultas.png)

</details>

Si el registro está activo y no aparece tu equipo, revisa la IP de destino, las redes elegidas y el DNS cifrado.

**Solo un equipo** · Anota su DNS anterior y usa la IP del router como DNS en ese equipo. Deja DHCP como está.

**Redes completas** · Si las pruebas salen bien, anuncia por DHCP la IP del router en cada red como DNS. Empieza por una red y renueva un cliente. Mantén la WAN y el DNS interno del gateway como estaban. Si habilitaste SSH para esta prueba, ciérralo al terminar.

## Qué hace cada DNS

Elige una red y usa la IP de su gateway. En el ejemplo, la red de gestión usa `10.30.0.1`.

| Desde dónde | Destino de la consulta | Quién contesta |
| --- | --- | --- |
| Equipo incluido en el filtrado | IP del gateway de su red, puerto 53 UDP o TCP | AdGuard si las reglas nativas de UniFi dejan pasar la consulta y el filtrado está activo |
| Equipo de la misma red fuera de la selección | IP del gateway, puerto 53 | El servicio de UniFi, según la política de esa red |
| Equipo de Tailscale | IP del gateway de gestión, puerto 53 | AdGuard si se activó el DNS remoto, el equipo usa esa IP y tiene acceso a la subred |
| Comprobación directa desde la LAN de gestión autorizada | Puerto de AdGuard que indica el asistente, normalmente 1053 | AdGuard directamente, si la política local permite llegar a ese puerto |
| Navegador del equipo administrador | URL HTTPS que muestra el asistente | Panel de AdGuard |

El puerto 53 está ocupado por el servidor de UniFi. El asistente deja ese servidor en funcionamiento y añade una redirección para las consultas seleccionadas. **En DHCP se indica solo la IP del gateway de cada red.** No escribas `:1053` ni el puerto web. La redirección cubre IPv4 con DNS convencional. Un navegador con DNS cifrado o un equipo que consulta otro servidor pueden seguir otro camino.

Cuando AdGuard se detiene o el supervisor detecta un fallo, intenta retirar la redirección. El DNS de UniFi puede volver a responder mientras se recupera AdGuard. En ese intervalo puedes perder el filtrado y las reescrituras de AdGuard. No existe un segundo intento automático en UniFi para cada consulta que agota su tiempo de espera.

Los [nombres guardados en el gateway](https://help.ui.com/hc/en-us/articles/15179064940439-UniFi-DNS-Records-and-Local-Hostnames) y las reescrituras guardadas en AdGuard son configuraciones independientes. Prueba los nombres internos que utilizas antes de cambiar DHCP. Evita que ambos servidores se reenvíen la misma consulta.

### Cómo acotar una pérdida de respuestas

Comprueba primero el bloqueo desde el cliente autorizado. Si el puerto 53 falla, prueba el puerto directo **que muestre tu instalación** desde la LAN de gestión. El puerto puede variar. No abras accesos para esta prueba.

```sh
dig @10.30.0.1 ucg-block.test A +notcp +time=2 +tries=1 +short
dig @10.30.0.1 ucg-block.test A +tcp +time=2 +tries=1 +short
dig @10.30.0.1 -p 1053 ucg-block.test A +notcp +time=2 +tries=1 +short
dig @10.30.0.1 -p 1053 ucg-block.test A +tcp +time=2 +tries=1 +short
```

La respuesta de control es `0.0.0.0`. Si funciona en el puerto directo y falla en el 53, comprueba el origen seleccionado, la zona y las reglas de DNS. Si falla por UDP en los dos puertos y TCP sigue funcionando, revisa los límites, la carga y los descartes de red antes de atribuir la causa a la redirección. Un puerto directo inaccesible por la política del gateway no demuestra por sí solo un fallo de AdGuard.

### Límite por IPv4 en AdGuard

En **Ajustes → DNS**, comprueba el límite por segundo y la longitud del prefijo IPv4. En inglés aparecen como **Rate limit** y **Subnet prefix length for IPv4 addresses**. Con `50` y `24`, todos los equipos del mismo bloque IPv4 /24 comparten 50 consultas UDP por segundo. Con `50` y `32`, cada IPv4 tiene su propia cuota. Los equipos que lleguen a AdGuard desde una misma IP seguirán compartiéndola.

Desde la 1.4.6, una instalación nueva parte de `50` y `32`, incluso si importas las listas de otro AdGuard. Actualizar una instalación existente conserva su ajuste. Con `0`, AdGuard deja de limitar las consultas. Un equipo en bucle puede generar más carga, así que revisa la CPU y la memoria del router. Los controles que restringen el acceso por red siguen vigentes.

El registro de consultas no cuenta todos los paquetes recibidos. [AdGuard limita el tráfico UDP](https://adguard-dns.io/kb/adguard-home/configuration/) y puede descartar consultas sin responder. En la [versión 1.0.3](https://github.com/AdguardTeam/AdGuardHome/blob/v1.0.3/internal/dnsforward/config.go) la comprobación de cuota ocurre antes de algunas comprobaciones de acceso. Una consulta que no aparece en el historial puede haber consumido cuota.

[Seguir con Tailscale →](tailscale.md) · [Volver al menú y actualizar →](mantenimiento.md)

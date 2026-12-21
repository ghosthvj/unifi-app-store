#!/bin/bash
# Menú nativo para Terminal de macOS.
set -u
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
echo 'UniFi App Store 1.4.0   ·   AdGuard Home y Tailscale'
echo 'Para UniFi OS 6.0.19 y Network 11.1.61. Abrir el menú no modifica el router.'
echo 'La gestión requiere SSH. El panel HTTPS directo funciona con SSH cerrado.'
python3 -c 'import sys; sys.exit(sys.version_info < (3,9))' || { echo 'Hace falta Python 3.9 o posterior.'; exit 1; }
valid_gateway() {
    python3 -c 'import sys,ipaddress,compat; ip=ipaddress.IPv4Address(sys.argv[1]);sys.exit(not any(ip in n for n in compat.PRIVATE))' "$1" 2>/dev/null
}
suggestion=$(route -n get default 2>/dev/null | awk '/gateway:/{print $2;exit}')
if ! valid_gateway "$suggestion"; then suggestion=""; fi
read -r -p "IP privada de la consola [$suggestion] > " host || exit 0
host=${host:-$suggestion}
valid_gateway "$host" || { echo 'Escribe una IP privada válida.'; exit 1; }
read -r -p 'Puerto SSH [22] > ' ssh_port || exit 0
ssh_port=${ssh_port:-22}
if [[ ! $ssh_port =~ ^[1-9][0-9]{0,4}$ ]] || (( ssh_port > 65535 )); then echo 'Puerto SSH incorrecto.'; exit 1; fi
run_ucg() { python3 ./ucg.py --host "$host" --ssh-port "$ssh_port" "$@"; }
setup_ucg() {
    local netif origin ip action dns confirm network extra lists forward profile
    echo 'La instalación es permanente y puede afectar a la garantía. Guarda antes una copia de UniFi.'
    echo 'AdGuard y Tailscale arrancarán con el router. El DHCP y el DNS de la red se mantienen.'
    netif=$(route -n get "$host" 2>/dev/null | awk '/interface:/{print $2;exit}')
    ip=$(ipconfig getifaddr "$netif" 2>/dev/null || true)
    read -r -p "IP/prefijo de la LAN de $host [auto] > " network || return
    read -r -p "IP del único equipo que podrá entrar al panel [$ip] > " origin || return
    origin=${origin:-$ip}
    if [[ -z "$origin" || $origin = */* ]]; then echo 'Se necesita una IP de cliente.'; return 1; fi
    local opts=(--lan "${network:-auto}" --panel-from "$origin")
    echo '¿Quién podrá consultar directamente a AdGuard en su puerto alternativo?'
    echo '  1   Solo el router'
    echo '  2   El router y el equipo del panel'
    echo '  3   Todos los equipos de la LAN elegida y las VLAN que indiques'
    read -r -p 'Elige [1] > ' dns || return
    case "${dns:-1}" in
      1) opts+=(--local-dns) ;;
      2) opts+=(--dns-from "$origin") ;;
      3) while true; do
           read -r -p 'IP/prefijo del router en otra VLAN para DNS (Intro para terminar) > ' extra || return
           [[ -n "$extra" ]] || break
           opts+=(--extra-lan "$extra")
         done ;;
      *) echo 'Opción incorrecta.'; return 1 ;;
    esac
    read -r -p 'Filtrado · 1 lista de AdGuard, 2 cuatro listas, 3 importar AdGuardHome.yaml [2] > ' lists || return
    case "${lists:-2}" in
      1) ;;
      2) opts+=(--four-lists) ;;
      3) read -r -p 'Ruta de tu copia local de confianza, sin comillas > ' profile || return
         [[ -f $profile ]] || { echo 'No se encontró el archivo.'; return 1; }
         opts+=(--import-adguard "$profile") ;;
      *) echo 'Opción incorrecta.'; return 1 ;;
    esac
    read -r -p 'DNS de salida opcional, IPv4 o https://IP/dns-query [Cloudflare cifrado] > ' forward || return
    if [[ -n "$forward" ]]; then opts+=(--upstream "$forward"); fi
    run_ucg plan "${opts[@]}" || return 1
    echo 'Revisa las IP y los accesos. Se volverán a comprobar los puertos al instalar.'
    echo 'Crea una contraseña para admin. Comprueba la huella SHA-256 antes de iniciar sesión.'
    read -r -p 'Escribe INSTALAR para continuar > ' confirm || return
    [[ $confirm = INSTALAR ]] || return 0
    run_ucg install "${opts[@]}" || return 1
    read -r -p '¿Configurar Tailscale ahora? [s/N] > ' action || return
    if [[ $action = [sS] ]]; then tailscale_ucg; fi
}
open_ucg() {
    local port saved=13443
    if [[ -r ".cache/ports-$host" ]]; then
        read -r _ saved < ".cache/ports-$host" || saved=13443
        if [[ $saved == 0 ]]; then echo 'Esta instalación solo tiene panel local. Consulta la guía.'; return 1; fi
    fi
    read -r -p "Puerto HTTPS del panel [$saved] > " port || return
    port=${port:-$saved}
    if [[ ! $port =~ ^[1-9][0-9]{3,4}$ ]] || (( port < 1024 || port > 65535 )); then echo 'Puerto incorrecto.'; return 1; fi
    echo 'Comprueba la huella del certificado con la opción 4.'
    open "https://$host:$port"
}
tailscale_ucg() {
    local choice name subnet confirm
    printf '\n%s\n' 'Tailscale   ·   elige una acción'
    echo '  1   Vincular con tu cuenta y elegir nombre'
    echo '  2   Anunciar una subred'
    echo '  3   Ofrecer salida a Internet'
    echo '  4   Anunciar subred y salida a Internet'
    echo '  5   Retirar anuncios y bloquear conexiones entrantes'
    echo '  0   Volver'
    read -r -p '> ' choice || return
    case "$choice" in
      1) read -r -p 'Nombre [ucg-fiber] > ' name || return
         run_ucg login --hostname "${name:-ucg-fiber}" ;;
      2|3|4)
         echo 'Sustituirá los anuncios del router y permitirá conexiones según los permisos de tu red Tailscale.'
         echo 'Comprueba esos permisos y los anuncios de otros equipos antes de continuar.'
         local args=(routes --allow-incoming)
         if [[ $choice != 3 ]]; then
             read -r -p 'Subred en formato CIDR, por ejemplo 192.168.1.0/24 > ' subnet || return
             args+=(--subnet "$subnet")
         fi
         if [[ $choice != 2 ]]; then args+=(--exit-node); fi
         read -r -p 'Escribe ANUNCIAR para continuar > ' confirm || return
         if [[ $confirm = ANUNCIAR ]]; then run_ucg "${args[@]}"; fi ;;
      5) read -r -p 'Escribe RETIRAR para quitar todos los anuncios del router > ' confirm || return
         if [[ $confirm = RETIRAR ]]; then run_ucg routes; fi ;;
    esac
}
while true; do
    printf '\n%s\n' "Equipo elegido   $host"
    cat <<'MENU'
  1   Diagnóstico de solo lectura
  2   Prueba básica aislada antes de instalar
  3   Instalación avanzada de ambos servicios
  4   Estado y huella del certificado
  5   Configurar Tailscale
  6   Abrir AdGuard en el navegador
  7   Recuperar servicios desde /data
  8   Desinstalar conservando los datos
  9   Ver la guía
 10   Actualizar desde este paquete
 11   Volver a la versión y configuración anteriores
  0   Salir
MENU
    read -r -p '> ' option || exit 0
    case "$option" in
        0) exit 0 ;;
        1) run_ucg doctor ;;
        2) run_ucg trial ;;
        3) setup_ucg ;;
        4) run_ucg status ;;
        5) tailscale_ucg ;;
        6) open_ucg ;;
        7) run_ucg repair ;;
        8) read -r -p 'Escribe DESINSTALAR para detener estos servicios > ' accept || exit 0
           if [[ "$accept" = DESINSTALAR ]]; then run_ucg uninstall; fi ;;
        9) less ./README.md ;;
        10) read -r -p 'Escribe ACTUALIZAR para reiniciar con este paquete > ' accept || exit 0
            if [[ "$accept" = ACTUALIZAR ]]; then run_ucg update; fi ;;
        11) read -r -p 'Se perderán los ajustes de AdGuard posteriores a la actualización. Escribe VOLVER > ' accept || exit 0
            if [[ "$accept" = VOLVER ]]; then run_ucg rollback; fi ;;
        *) echo 'Elige una opción del menú.' ;;
    esac
done

# Movistar Triple VLAN · experimental

Independent implementation for Movistar Spain, informed by [Heriberto (@ghosthvj)'s project](https://github.com/ghosthvj/unifi_triple_vlan). The installer does not fetch or run that project's scripts. Available in UniFi App Store 1.6.0. There is no permanent activation in this version.

Start with [the installer](installation.md), then choose **Movistar Triple VLAN**. You can install it on its own. Leave Internet on VLAN 6 and keep a local way to reach the gateway.

## Try the menu offline

Run `sh setup.sh --demo-wizard` from this checkout. Select **Movistar Triple VLAN**. Pick TV, phone or both. The demo uses sample interfaces and never contacts a gateway.

- **TV · VLAN 2** needs the IPTV address with its prefix or subnet mask and the IPTV gateway from the original router. For the demo only, try `10.64.1.2/10` and `10.64.0.1`. Select the LANs with decoders. Some decoders need DNS `172.26.23.3`. Leave other devices on their current DNS.
- **Phone · VLAN 3** needs the LANs with phones or adapters. The test uses DHCP for voice. Configure your credentials on the phone or adapter. The reference SIP server is `10.31.255.134`, UDP port `5070`, domain `telefonica.net`.
- **Internet · VLAN 6** must already work in UniFi. Choose the correct physical port if several candidates appear. The app does not set up PPPoE, DNS, DHCP servers or a default route.

## What Install does

**Install** stores a private configuration and prepares a plan in `/run/ucgf-movistar`. The app has its own menu, works on its own and leaves no running process while staged. Reboot prepares the plan again. Manager updates pause while this preview is installed. Removing the preview restores access to the manager update menu. AdGuard Home and Tailscale keep their own settings.

**Review saved plan** shows the selected port and bridges. **Change services or LANs** lets you update them without starting a test. **Check compatibility** reads interface, routing and service state. A conflicting VLAN, route, policy table or multicast proxy stops setup. The preview needs Linux IPv4 forwarding, iproute2 with JSON support and iptables. TV needs improxy or igmpproxy. Phone needs udhcpc and preloaded SIP connection tracking and NAT support. No kernel module is reloaded.

## Before a field test

Use a spare Movistar connection, a UniFi backup and local management access. This is experimental. A passing preflight cannot prove that a port belongs to Movistar, that a firewall allows the traffic or that a decoder or phone will work.

**Test on a Movistar line for 5 minutes** requires a separate confirmation. It creates only the selected service VLANs, temporary per-LAN policy routes and scoped firewall rules. A TV proxy and a voice DHCP client run only for their selected tests. Cleanup uses recorded rule specifications and checks interface ownership. No permanent activation is provided in this preview.

Test each service alone, then both. Verify channel changes, two simultaneous decoders, replay, SIP registration and audio both ways. Check Internet, management and unrelated LANs before, during and after each run. Include lease renewal, cable loss, a UniFi reprovision, reboot and removal. Check that the default routes, existing firewall rules and other apps are unchanged. Record the gateway model, software versions and results before claiming support.

If cleanup reports an error, keep the runtime record and review the service journal before retrying. Do not flush firewall tables or delete existing VLANs. No production gateway or Movistar line has been validated for this preview.

## Lab coverage

An isolated ARM64 Linux guest used two virtual Ethernet ports connected only to each other. The provider endpoint, LAN clients and UniFi model and version responses were simulated. The kernel, VLANs, bridges, firewall, policy routes, systemd, igmpproxy and BusyBox DHCP were real.

- TV alone, phone alone and both together passed. Multicast reached the decoder network only. A SIP OPTIONS request and response crossed NAT.
- The gateway menu staged and edited the plan. Restarting the unit did not activate a network test.
- All six installation orders passed in an offline ARM64 Linux guest with simulated UniFi interfaces. Adding and removing an app preserved the other services and their settings.
- AdGuard Home and Tailscale each passed an update and rollback with the other services running. The Tailscale node remained unlinked. Stable manager updates pause while this preview is installed.
- Partial setup failures, forced termination and removal restored the original policy and firewall rules in the lab.

Still unverified on hardware: Movistar channel authorization and replay, real SIP registration and audio, UniFi's improxy implementation, Site Manager, firmware changes and reprovisioning.

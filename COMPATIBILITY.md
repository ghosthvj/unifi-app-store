# Gateway compatibility · 1.5.0

**Reference hardware** · UCG Fiber (ARM64). The installer checks each gateway individually. The installer checks capabilities before making changes.

- **Verified** identifies the reference UCG Fiber on UniFi OS 6.0.19 and Network 11.1.61. The selected app still needs to pass its own checks.
- **Compatible** means the gateway passed initial checks on another model or software combination. Hardware behavior on that build remains unverified.
- **Unsupported** means an essential check failed. Resolve the reported issue before continuing.

| Check | Requirement |
| --- | --- |
| Software | Identifiable UniFi OS and locally installed Network. Numeric release and build numbers are accepted. Unknown formats and conflicting packages stop setup. |
| Console | Administrative Debug or local SSH, Linux with Bash, systemd 243+ (247+ for optional local apps), Python 3.9+, curl and standard UniFi utilities. |
| Architecture | Little-endian ARM64, ARMv7 or x86-64. The installer checks binary headers and hashes. |
| Storage | Writable, executable `/data` with at least 240 MiB free after staging. Leave additional space for downloads, app data, lists and recovery. |
| Memory | At least 360 MiB available for setup. An isolated test alongside installed services requires 440 MiB free. Each optional local service adds 64 MiB to setup requirements. |
| Services | Free ports, no conflicting units or overrides. Tailscale requires no competing daemon on the same gateway. |
| Dashboard | A private management IPv4 address, an active LAN or recognized custom zone, OpenSSL and systemd sockets. Up to 64 sources on 16 interfaces. The primary address must be outside the guest zone. Other eligible LANs, including guests, can connect where UniFi allows it. |
| Filtered DNS | Recognized UniFi zone chains, iptables and 1–16 distinct local IPv4 interfaces. Sources must belong to the selected network and be between /16 and /32. |

The default app limits are 230 MiB for AdGuard, 192 MiB for Tailscale and 52 MiB for the dashboard. Enforcement depends on cgroups. Check actual memory with your own lists and traffic.

### When to stop

- Resolve conflicting routes, unknown zones, duplicate addresses or port conflicts before continuing. Keep local console access.
- If filtering must never be bypassed, review the [DNS fallback](https://github.com/jcastro/unifi-app-store/blob/main/docs/recovery.md#dns-fallback) first. Clients using encrypted DNS, IPv6 or an external resolver can take a different path.
- After changing firmware, verify [offline recovery](docs/recovery.md) and test DNS from a client. Keep a working native DNS path.

[Quick start](README.md#quick-start) · [Automated checks](TESTING.md)

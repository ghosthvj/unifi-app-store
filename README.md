# UniFi App Store

Install **one app at a time** on your UniFi gateway. [1.4.12 · Pre-release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.12)  [![Installer checks](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml/badge.svg?branch=main&event=push)](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml)

## Quick start

**Requires UniFi OS 6.0.19 and Network 11.1.61.** [Check compatibility](COMPATIBILITY.md) and back up UniFi first. This community installer runs as root and may affect your warranty.

**1.** Open **UniFi Network → Devices → your gateway → Settings → Debug**. SSH can stay off.

**2.** Paste this line into the gateway console and press <kbd>Enter</kbd>.

```sh
( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.12/install.sh) && bash -c "$installer" )
```

**3.** Choose **1 · AdGuard Home** or **2 · Tailscale**. Follow the prompts, check the summary and type `INSTALL`.

- **AdGuard Home** — Enter your computer’s local IP when prompted. Press <kbd>Enter</kbd> to test on that device. Save the HTTPS address and admin password. The password appears only once.
- **Tailscale** — Press <kbd>Enter</kbd> and approve the private sign-in link after setup. No networks are shared by default.

### Add another app or manage your installation

Run this in Debug and choose **Install AdGuard Home** or **Install Tailscale**. The first app keeps its settings.

```sh
/data/ucg-fiber/current/open
```

## Catalog · 2 apps available

| App | Type | What it does |
| :--- | :--- | :--- |
| 🛡️ **AdGuard Home** | DNS | Blocks ads and trackers on selected devices or networks. |
| 🔗 **Tailscale** | VPN | Provides remote access, optional subnet routing and an exit node. |

More apps can join the catalog. [Suggest one](https://github.com/jcastro/unifi-app-store/issues/new?title=App+suggestion+%C2%B7+) · [Add an app](ADVANCED.md#add-an-app)

[Visual guide](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) · [Updates](https://github.com/jcastro/unifi-app-store/blob/main/docs/maintenance.md) · [Recovery](https://github.com/jcastro/unifi-app-store/blob/main/docs/recovery.md) · [Security](https://github.com/jcastro/unifi-app-store/blob/main/docs/security.md) · [Tests](TESTING.md) · [Changelog](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Review the installer](https://github.com/jcastro/unifi-app-store/blob/v1.4.12/install.sh)

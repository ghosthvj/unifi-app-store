# UniFi App Store

Install **one app at a time** on your UniFi gateway. [1.4.29 · Pre-release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.29)  [![Installer checks](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml/badge.svg?branch=main&event=push)](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml)

## Quick start

**Requires UniFi OS 6.0.19 and Network 11.1.61.** [Check compatibility](COMPATIBILITY.md) and back up UniFi first. This community installer runs as root and may affect your warranty.

**1.** Open **UniFi Network → Devices → your gateway → Settings → Debug**. SSH can stay off.

**2.** Paste this line into the gateway console and press <kbd>Enter</kbd>.

```sh
( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.29/install.sh) && bash -c "$installer" )
```

**3.** Select an app and press **Enter**. Use ↑ ↓ and **Space** to change options. Select **Continue** or press **Tab** to highlight it, then **Enter**. Review the summary and choose **Install** or **Cancel**.

- **AdGuard Home** — All eligible networks start checked. Review the [DHCP DNS check](docs/installation.md#check-dns-before-changing-dhcp). The installer never changes DHCP. Save the HTTPS URL, username and one-time password. Any eligible LAN allowed by UniFi can reach the login screen, including guests. Choose **a** for restricted access.
- **Tailscale** — Nothing is shared by default. Choose LANs or an exit node if needed. Open the sign-in link and choose **Check connection**. [Setup guide](docs/tailscale.md)

### Add another app or manage your installation

Reopen the catalog in Debug. Select **Available** to install an app or **Installed** to open its settings. Each app has its own settings. Manage Tailscale DNS in the [Tailscale admin console](https://login.tailscale.com/admin/dns).

```sh
/data/ucg-fiber/current/open
```

Choose **Updates → Manager updates** to check GitHub, install the latest stable manager or turn on automatic updates every 24 hours. App updates have their own schedule. [Update guide](docs/maintenance.md#update-the-manager)

## Catalog · 2 apps available

| App | Type | What it does |
| :--- | :--- | :--- |
| 🛡️ **AdGuard Home** | DNS | Blocks ads and trackers on selected devices or networks. |
| 🔗 **Tailscale** | VPN | Provides remote access, optional subnet routing and an exit node. |

More apps can join the catalog. [Suggest one](https://github.com/jcastro/unifi-app-store/issues/new?title=App+suggestion+%C2%B7+) · [Add an app](ADVANCED.md#add-an-app)

[Visual guide](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) · [Updates](https://github.com/jcastro/unifi-app-store/blob/main/docs/maintenance.md) · [Recovery](https://github.com/jcastro/unifi-app-store/blob/main/docs/recovery.md) · [Security](https://github.com/jcastro/unifi-app-store/blob/main/docs/security.md) · [Tests](TESTING.md) · [Changelog](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Review the installer](https://github.com/jcastro/unifi-app-store/blob/v1.4.29/install.sh)

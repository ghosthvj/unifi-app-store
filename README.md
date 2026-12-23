# UniFi App Store

[1.5.0 · Pre-release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.5.0)  [![Installer checks](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml/badge.svg?branch=main&event=push)](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml)

Try **AdGuard Home** or **Tailscale** on your UniFi gateway. Install **one app at a time**.

Both apps restarted automatically on a UCG Fiber. [See the test results](TESTING.md#ucg-fiber-results) · [Report your gateway model and results](https://github.com/jcastro/unifi-app-store/issues/new?template=gateway-test.yml)

## Quick start

**For gateways running UniFi Network locally.** [Check compatibility](COMPATIBILITY.md) and back up UniFi first. This community installer runs as root and may affect your warranty. You can [preview the wizard offline](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md#try-it-without-a-gateway).

**1.** Open **UniFi Network → Devices → your gateway → Settings → Debug**. SSH can stay off.

**2.** Paste this line into the gateway console and press <kbd>Enter</kbd>.

```sh
( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.5.0/install.sh) && bash -c "$installer" )
```

**3.** Choose an app with ↑ ↓ and **Enter**. Toggle options with **Space**. Press **Tab** to highlight **Continue**, then **Enter**. Review the summary and choose **Install** or **Cancel**.

- **AdGuard Home** — To start small, type **a** on the network screen, press **Enter** and choose **Test on this computer only**. Otherwise, all eligible networks start checked and the dashboard allows any eligible LAN that UniFi permits, including guests. Save the HTTPS URL, username and password. [Check DNS](https://github.com/jcastro/unifi-app-store/blob/main/docs/installation.md#check-dns-before-changing-dhcp). DHCP stays unchanged.
- **Tailscale** — Leave network sharing and the exit node off for a first test. Open the private sign-in link and choose **Check connection**. [Setup guide](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md)

### Add another app or manage your installation

Reopen the catalog in Debug. Select **Available** to install an app or **Installed** to open its settings. Each app has its own settings. Manage Tailscale DNS in the [Tailscale admin console](https://login.tailscale.com/admin/dns).

```sh
/data/ucg-fiber/current/open
```

Choose **Updates → Manager updates** to check for stable releases or enable daily updates. App updates have their own schedule. [Update guide](https://github.com/jcastro/unifi-app-store/blob/main/docs/maintenance.md#update-the-manager)

## Catalog · 2 apps available

| App | Type | What it does |
| :--- | :--- | :--- |
| 🛡️ **AdGuard Home** | DNS | Blocks ads and trackers on selected devices or networks. |
| 🔗 **Tailscale** | VPN | Provides remote access, optional subnet routing and an exit node. |

More apps can join the catalog. [Suggest one](https://github.com/jcastro/unifi-app-store/issues/new?title=App+suggestion+%C2%B7+) · [Add an app](ADVANCED.md#add-an-app)

[Visual guide](https://github.com/jcastro/unifi-app-store/blob/main/docs/README.md) · [Updates](https://github.com/jcastro/unifi-app-store/blob/main/docs/maintenance.md) · [Recovery](https://github.com/jcastro/unifi-app-store/blob/main/docs/recovery.md) · [Security](https://github.com/jcastro/unifi-app-store/blob/main/docs/security.md) · [Tests](TESTING.md) · [Changelog](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md) · [Review the installer](https://github.com/jcastro/unifi-app-store/blob/v1.5.0/install.sh)

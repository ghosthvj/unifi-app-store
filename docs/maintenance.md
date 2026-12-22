# Apps and updates

[Visual guide](README.md) · [Tailscale](tailscale.md) · [Recovery](recovery.md)

Run this in Debug or local SSH. The installed menu can open offline.

```sh
/data/ucg-fiber/current/open
```

## Add another app

Select an **Available** app. The wizard asks about that app only. Review your choices and choose **Install**. The download needs internet access. Existing settings and update schedules stay in place.

![Adding an app from the catalog](screenshots/add.png)

## Manage installed apps

Select the **Installed** app you want to manage. Use **Back** to return to the same entry in the catalog.

![Installed apps and store tools](screenshots/menu.png)

| AdGuard Home | Tailscale |
| --- | --- |
| [Dashboard, access and DNS](screenshots/adguard-menu.png) | [Account, routes and exit node](screenshots/tailscale-menu.png) |

**AdGuard Home → Dashboard URL and sign-in** shows the URL and allowed networks. Use your saved credentials. **Tailscale → View status and advertised routes** shows the current node settings.

### Store tools

- **Status and diagnostics** reports the installed versions, service state and available checks.
- **Updates → Update apps and choose frequency** lets you check without installing, apply stable app updates now, enable automatic updates every 24 hours or switch to manual mode. App updates can restart services. Major version changes require review.
- **AdGuard Home filters** update separately. Use the update control on the dashboard’s DNS blocklists page. Use the gateway menu to update the AdGuard binary.
- **AdGuard Home → Remove DNS rules from port 53** restores UniFi DNS for local devices and keeps the dashboard running. From 1.4.22 the installed manager saves the last active networks or single device.
- **AdGuard Home → Enable DNS for configured networks** shows the saved selection. Review it before choosing **Enable**. If an older manager removed the rules and several networks are available, choose the networks again. Install the manager update before removing the rules to save your selection.

## Change DNS networks

Open **AdGuard Home → Change DNS networks** on the gateway. Use Space to toggle sources already authorized during installation. Choose **Continue**, review which devices will use AdGuard or UniFi DNS and choose **Apply**. To add an unconfigured source, back up your settings and reinstall AdGuard. Older shared listeners require the management LAN.

To repeat the [DHCP DNS check](installation.md#check-dns-before-changing-dhcp), keep the current selection and choose **Continue**. This makes no changes. The wizard also checks after applying a new selection or resuming filtering.

Changing or pausing local filtering leaves Tailscale running. Manage remote DNS in the [Tailscale admin console](https://login.tailscale.com/admin/dns).

### Upgrading an older DNS redirect

Only installations that enabled the old **Tailscale DNS with AdGuard** option need this step. Automatic manager updates stop before changing an active redirect.

Run the [new installer](../README.md#quick-start) and choose **Updates → Update and keep selected apps and data**. Choose **Cancel** to keep your current setup or **Remove and update** to retire the gateway redirect. Tailscale may restart. The removal is permanent even if the subsequent update fails.

The account’s DNS settings stay unchanged. Remote clients using the gateway IP may now reach UniFi DNS without filtering. Test them separately. Local AdGuard selections stay in place.

## Remove an app

Back up your settings first. Select the app, choose **Delete** and check its name before confirming with **Delete**. This removes that app’s active data and disables rollback. Other apps and separate backups remain. Removing the last app also removes the manager. Remove old Tailscale devices separately in Machines.

The catalog refreshes automatically after deletion. Choose another app or press **q** to quit. If you removed the last app, the catalog stays open for this session. After quitting, use [Quick start](../README.md#quick-start) to open it again.

**Advanced → Uninstall and keep data** stops all managed services. These apps show **Saved data**. Choose one and select **Restore saved apps and settings** to restore the full installation. **Advanced → Delete all installed apps and their data** removes the manager and all its apps after confirmation.

## Change dashboard access

Select **AdGuard Home → Change dashboard access**. Enter `all` to include eligible LANs that UniFi allows, including guest networks. To restrict access, enter a network number, an IPv4 address or `?` to show detected devices. Combine entries with commas, for example `1,E3`. Press Enter to keep existing access. Review the proposed sources before confirming.

![Dashboard access selection using example networks and detected devices](screenshots/access.png)

A whole network includes future clients. Access follows IP addresses, so use DHCP reservations. Keep a working management device on the list. Test from an allowed and an excluded device. Changing dashboard access leaves DNS coverage unchanged.

## Update the manager

Open **Updates → Manager updates** in the gateway menu. Manager updates are manual by default.

![Manager updates](screenshots/manager-updates.png)

| Choose | What happens |
| --- | --- |
| Check for stable updates | If a newer stable release is available, select **Update** to install it or **Cancel** to keep your version. |
| Install the latest stable version now | Choose **Update** to download, verify and install a newer compatible release. |
| Automatically install stable updates every 24 hours | Choose **Enable** once. To turn this off, choose **Switch to manual updates** and select **Disable**. |
| Advanced | Choose **Update** to install a newer pre-release once. Daily checks always skip pre-releases. |

No stable release yet? Keep your current version or choose a preview for testing. A major version change needs manual review. A manual rollback pauses automatic manager updates. The app schedule is independent.

**Coming from 1.4.13 or earlier?** Back up first. Run the [quick start](../README.md#quick-start) once and choose **Updates → Update and keep selected apps and data**. Confirm with **Update**. Then use the installed menu.

Manager updates use the existing apps and settings. Services can restart briefly. Check DNS, the dashboard, Tailscale and Site Manager afterward. UniFi firmware stays unchanged.

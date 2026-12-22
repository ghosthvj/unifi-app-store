# Apps and updates

[Visual guide](README.md) · [Tailscale](tailscale.md) · [Recovery](recovery.md)

Run this in Debug or local SSH. The installed menu can open offline.

```sh
/data/ucg-fiber/current/open
```

## Add another app

Choose **Install Tailscale** if AdGuard is installed, or **Install AdGuard Home** if Tailscale is installed. Adding an app needs internet access. You can also repeat the [quick start](../README.md#quick-start) to reach the same menu.

![Add Tailscale to an AdGuard installation](screenshots/add.png)

The manager downloads the matching installer, asks about the new app only and waits for `INSTALL`. It reuses the first app’s verified files, keeps its data and preserves the update schedule. If the manager is older, update it first. If setup is interrupted, choose [Repair](recovery.md). Once both apps are present the installation option disappears.

## Manage installed apps

Choose **Status and diagnostics**, **App settings**, **Updates**, **Advanced** or **Exit**. The menu shows only available actions. Use **Back** to leave a submenu. Press Enter after a report to return to the main menu. On compatible terminals the logo stays above the scrolling area.

![Installed menu with both apps](screenshots/menu.png)

- **Status and diagnostics** reports the installed versions, service state and available checks.
- **Updates → Update apps and choose frequency** lets you check without installing, apply stable app updates now, enable automatic updates every 24 hours or switch to manual mode. App updates can restart services. Major version changes require review.
- **AdGuard Home filters** update separately. Use the update control on the dashboard’s DNS blocklists page. Use the gateway menu to update the AdGuard binary.
- **App settings → Remove DNS rules from port 53** restores the native DNS path for local clients. Re-enable the saved scope with **App settings → Enable DNS for configured networks** after verifying it.

## Change DNS networks

Open **App settings → Change AdGuard DNS networks** on the gateway. Use Space to toggle sources already authorized during installation. Press Enter, check the selection and type `APPLY`. This changes port 53 only. To add an unconfigured source, back up your settings and reinstall AdGuard. Older shared listeners require the management LAN. Disable Tailscale DNS integration before editing the selection.

## Remove an app

Open **Advanced**. Back up your settings first.

- **Uninstall and keep data** stops the managed services. Use **Repair** to restore them.
- **Delete one app and its data** appears when multiple apps are installed. Select one app and type `DELETE`. This removes its active data and disables rollback. Other apps and separate backups remain.
- **Delete all installed apps and their data** removes the manager, services and local data after `DELETE`. Back up first. Removing Tailscale does not delete the entry in the Tailscale admin console.

## Change dashboard access

Select **App settings → AdGuard dashboard access**. Enter `all` to include eligible LANs that UniFi allows, including guest networks. To restrict access, enter a network number, an IPv4 address or `?` to show detected devices. Combine entries with commas, for example `1,E3`. Press Enter to keep existing access. Review the proposed sources before confirming.

![Dashboard access selection using example networks and detected devices](screenshots/access.png)

A whole network includes future clients. Access follows IP addresses, so use DHCP reservations. Keep a working management device on the list. Test from an allowed and an excluded device. Changing dashboard access leaves DNS coverage unchanged.

## Update the manager

Open **Updates → Manager updates** in the gateway menu. Manager updates are manual by default.

![Manager updates](screenshots/manager-updates.png)

| Choose | What happens |
| --- | --- |
| Check for stable updates | If a newer stable release is available, type `UPDATE` to install it or press Enter to leave it unchanged. |
| Install the latest stable version now | Type `UPDATE` to download, verify and install a newer compatible release. |
| Automatically install stable updates every 24 hours | Type `AUTO` once. To turn this off, choose **Switch to manual updates** and type `MANUAL`. |
| Advanced | Type `PREVIEW` to install a newer pre-release once. Daily checks always skip pre-releases. |

No stable release yet? Keep your current version or choose a preview for testing. A major version change needs manual review. A manual rollback pauses automatic manager updates. The app schedule is independent.

**Coming from 1.4.13 or earlier?** Back up first. Run the [quick start](../README.md#quick-start) once and choose **Updates → Update and keep selected apps and data**. Confirm with `UPDATE`. Then use the installed menu.

Manager updates use the existing apps and settings. Services can restart briefly. Check DNS, the dashboard, Tailscale and Site Manager afterward. UniFi firmware stays unchanged.

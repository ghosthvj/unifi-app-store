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

Menu numbers depend on the installed apps and active features. Choose by label.

![Installed menu with both apps](screenshots/menu.png)

- **Status and diagnostics** reports the installed versions, service state and available checks.
- **Update apps and choose frequency** lets you check without installing, apply stable app updates now, enable automatic updates every 24 hours or switch to manual mode. App updates can restart services. Major version changes require review.
- **AdGuard Home filters** update separately. Use the update control on the dashboard’s DNS blocklists page. Use the gateway menu to update the AdGuard binary.
- **Remove DNS rules from port 53** restores the native DNS path for local clients. Re-enable the saved scope with **Enable DNS for configured networks** after verifying it.

## Change DNS networks

Open **Change AdGuard DNS networks** on the gateway. Use Space to toggle sources already authorized during installation. Press Enter, check the selection and type `APPLY`. This changes port 53 only. To add an unconfigured source, back up your settings and reinstall AdGuard. Older shared listeners require the management LAN. Disable Tailscale DNS integration before editing the selection.

## Remove an app

- **Uninstall and keep data** stops the managed services. Use **Repair** to restore them.
- **Delete one app and its data** appears when multiple apps are installed. Select one app and type `DELETE`. This removes its active data and disables rollback. Other apps and separate backups remain.
- **Delete all installed apps and their data** removes the manager, services and local data after `DELETE`. Back up first. Removing Tailscale does not delete the entry in the Tailscale admin console.

## Change dashboard access

Select **AdGuard dashboard access**. Enter `all` to include eligible LANs that UniFi allows, including guest networks. To restrict access, enter a network number, an IPv4 address or `?` to show detected devices. Combine entries with commas, for example `1,E3`. Press Enter to keep existing access. Review the proposed sources before confirming.

![Dashboard access selection using example networks and detected devices](screenshots/access.png)

A whole network includes future clients. Access follows IP addresses, so use DHCP reservations. Keep a working management device on the list. Test from an allowed and an excluded device. Changing dashboard access leaves DNS coverage unchanged.

## Update the manager

Back up UniFi and the app settings. Run the [quick start command](../README.md#quick-start) for the new version and select **Update and keep selected apps and data**. Type `UPDATE` and wait for verification. A service may restart. Test DNS, the dashboard, Tailscale and Site Manager again. The daily app check does not update the manager or UniFi firmware.

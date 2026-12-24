# Apps and updates

Open Debug or local SSH and run the installed menu. It works offline.

```sh
unifistore
```

If the name is taken, the gateway is read-only or you have an older version, run `/data/ucg-fiber/current/open` instead. Setup and manager updates leave existing commands alone.

## Add another app

Choose an **Available** app, review its settings and select **Install**. The local menu sets up one app at a time. Existing apps keep running. AdGuard Home and Tailscale downloads need internet access.

![Add an app](screenshots/add.png)

## Manage installed apps

Select an **Installed** app to open its settings. Use **Back** to return to the catalog. Deleting the last app also removes the manager.

![Installed apps](screenshots/menu.png)

| Task | Menu |
| --- | --- |
| Check services and versions | **Status and diagnostics** |
| Find the dashboard URL | [AdGuard Home](screenshots/adguard-menu.png) → **Dashboard URL and sign-in** |
| Pause filtering and keep the dashboard | **AdGuard Home → Remove DNS rules from port 53** |
| Resume filtering | **AdGuard Home → Enable DNS for configured networks** |
| Check routes | [Tailscale](screenshots/tailscale-menu.png) → **View status and advertised routes** |
| Check TV and phone setup | [Movistar Triple VLAN](movistar.md) → **Check network setup** |
| Check the VPN policy | [StopLiga](stopliga.md) → **View policy and status** or **Sync now** |
| Update one app | **AdGuard Home** or **Tailscale** → **Check for updates** → **Update** |
| Update apps or change the daily schedule | **Updates → Update apps and choose frequency** |

Update AdGuard blocklists in the dashboard. Use the gateway menu to update the app itself.

## Change DNS networks

Select **AdGuard Home → Change DNS networks**. Toggle configured sources with **Space**, then **Continue → Apply**. To add a new source, back up your settings and reinstall AdGuard.

Keep the selection unchanged to [check DHCP](installation.md#check-dns-before-changing-dhcp) without applying changes. Manage [Tailscale DNS](tailscale.md#dns) separately.

## Change dashboard access

Open **AdGuard Home → Change dashboard access**. Enter a network number, an IPv4 address or `?` to list devices. Combine entries with commas, such as `1,E3`. Use `all` to allow eligible LANs, including guests where UniFi permits.

Keep a management device on the list. Reserve its IP and test from both allowed and excluded devices. Dashboard access does not change DNS filtering.

![Dashboard access](screenshots/access.png)

## Update the manager

Open **Updates** to see the current schedule. New installations default to stable updates every 24 hours. Upgrading, adding an app or running Repair preserves your choices.

**Movistar or StopLiga installed?** Run the [Quick start command](../README.md#quick-start) again and choose **Updates → Update and keep selected apps and data**. These apps pause automatic manager updates. AdGuard Home and Tailscale keep their own update schedule.

Otherwise, choose **Manager updates** to change the store schedule.

- **Check for stable updates** — Choose **Update** to install or **Cancel** to keep your version.
- **Switch to manual updates → Disable** — Turn off automatic manager updates. To resume, choose **Automatically install stable updates every 24 hours → Enable**.
- **Advanced** — Install a newer pre-release once. Daily updates skip pre-releases.

To change the app schedule separately, open **Updates → Update apps and choose frequency** and select **Manual only** or **Automatic every 24 hours**.

The manager verifies the new package before stopping any app. Menu-only changes keep apps running. App changes restart only the affected services when the manager can identify them. Shared or unrecognized changes can restart all apps.

If AdGuard Home restarts, UniFi can answer DNS queries without filtering until the checks pass. Check DNS, dashboard access, Tailscale and Site Manager afterward.

Major changes require review. Rolling back the manager pauses automatic manager updates. Rolling back an individual app leaves the manager schedule unchanged.

![Manager updates](screenshots/manager-updates.png)

### Upgrading an older DNS redirect

<details>
<summary>Only for the retired Tailscale DNS integration or version 1.4.13 and earlier</summary>

Back up first. Run the [installer](../README.md#quick-start) and choose **Updates → Update and keep selected apps and data**.

An active legacy redirect blocks automatic upgrades. Choose **Cancel** to keep it. **Remove and update** permanently removes the redirect even if the update fails. Tailscale may restart. Account DNS stays unchanged, but remote queries may bypass AdGuard. Test remote filtering separately.

</details>

## Remove an app

Back up first. Select the app and confirm **Delete**. This erases its active data and disables rollback. Other apps and separate backups remain. Remove old Tailscale devices separately in [Machines](https://login.tailscale.com/admin/machines).

Deleting the last app removes the manager. The catalog stays open until you quit. Afterward use [Quick start](../README.md#quick-start).

To keep all settings, choose **Advanced → Uninstall and keep data**. This removes the shortcut. Run `/data/ucg-fiber/current/open` and select **Saved data → Restore saved apps and settings** to bring it back with your apps.

[Recovery](recovery.md) · [Visual guide](README.md)

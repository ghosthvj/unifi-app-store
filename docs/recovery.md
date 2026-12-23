# Recovery

**If DNS fails**, open the gateway by local IP. Restore a working DNS server on one device. If you changed DHCP, restore the previous settings and renew that device’s lease.

## DNS fallback

UniFi keeps port 53. The manager redirects selected clients to AdGuard and tests filtering over UDP and TCP. If checks fail, it removes the redirect and retries after recovery.

Queries can fail briefly or go unfiltered. UniFi needs a working upstream DNS server. To switch back manually, choose **AdGuard Home → Remove DNS rules from port 53** and test a normal lookup.

## After a restart or firmware upgrade

1. Open **Status and diagnostics**.
2. Run [both DNS checks](installation.md#check-dns-before-changing-dhcp) from a selected client.
3. Check the dashboard, [Tailscale](tailscale.md#check-approvals) and [Site Manager](https://unifi.ui.com/).

Startup recovery uses local files. It retries after 90 seconds of uptime and every five minutes. **If firmware removes every startup entry, run Repair manually.** Lost persistent data requires an external backup.

## Restore an installation

Run `unifistore` on the gateway. If the shortcut is missing, use `/data/ucg-fiber/current/open`. If both are missing, repeat [Quick start](../README.md#quick-start) with a compatible release.

Choose **Advanced → Repair after a reboot or update → Repair**. Recovery checks saved files, restores missing services and respects paused DNS. Review any network changes, conflicting services or missing identity before proceeding.

| Problem | Next step |
| --- | --- |
| Download failed | Check gateway DNS and HTTPS access to GitHub. Stop on a checksum mismatch. |
| Adding an app failed | Run Repair and verify the original app. Keep any `failed-add.*` folders private. |
| Dashboard unavailable | Check its IP, port, certificate and [allowed clients](maintenance.md#change-dashboard-access). |
| Filtering still paused | Check upstream DNS and the `dns-healthcheck.test` rule. Review **AdGuard Home → Enable DNS for configured networks** before enabling. |

## Roll back or uninstall

- **Roll back to the previous version** restores a verified backup with the same apps. Newer AdGuard settings may be lost. Rollback cannot undo adding a second app.
- **Uninstall and keep data** stops all managed services. Restore client DNS first. Credentials and Tailscale identity remain in `/data/ucg-fiber`. Keep this folder private.
- [Delete one app](maintenance.md#remove-an-app) to remove its active data.

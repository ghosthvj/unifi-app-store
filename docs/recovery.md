# Recovery

[Visual guide](README.md) · [Maintenance](maintenance.md) · [Compatibility](../COMPATIBILITY.md)

**If names stop resolving**, access the gateway by its local IP. Restore a known working DNS server on one device. If you changed DHCP manually, restore the previous DNS values and renew that device first.

## DNS fallback

UniFi keeps its resolver on port 53. When filtering is enabled, the supervisor redirects eligible clients to AdGuard’s separate port. It checks the service and a known DNS response over UDP and TCP. If the checks fail, it removes the managed redirection and retries after recovery.

Fallback takes time. Queries can fail during the transition and may be unfiltered afterward. UniFi needs its own working upstream. A blocked upstream or a broken external resolver can still cause failures even when a local health check passes. To force the native path, use **AdGuard Home → Remove DNS rules from port 53** and verify a normal lookup from a client.

## After a restart or firmware upgrade

The gateway starts selected apps from `/data/ucg-fiber`. The independent `ucgf-recovery.service` checks the installation on boot. A timer retries after 90 seconds of uptime and every five minutes. Local repair uses the saved files even without internet. Internet access is still needed for external DNS, Tailscale connectivity and software downloads.

Recovery checks the installed software, local file hashes and service definitions. It recreates missing managed units, respects paused DNS and checks each app separately. A conflicting unit, changed LAN, missing identity or unsafe configuration needs review. The manager keeps a private validated AdGuard snapshot and can repair a truncated, invalid file when its surviving prefix includes the same accounts and the listener settings still match. It keeps the incomplete file for inspection.

**Check Status and diagnostics** after an upgrade. Test a normal lookup and the blocking check from a selected client, then open the HTTPS dashboard and Site Manager. Check the Tailscale account separately if installed.

**If every startup entry is erased**, the gateway cannot launch recovery by itself. Use the local menu below. If the persistent data is lost, restore an external backup. Keep backups private.

## Restore an installation

Open `/data/ucg-fiber/current/open` locally. If unavailable, repeat the [quick start](../README.md#quick-start) from a compatible release.

| Situation | What to do |
| --- | --- |
| Download interrupted | Check gateway DNS and HTTPS access to GitHub. Restart the verified command. Stop on a checksum mismatch. |
| Setup disconnected | Start with **Status and diagnostics**. If the manager reports an interrupted operation, choose **Advanced → Repair after a reboot or update** and select **Repair**. |
| Adding a second app failed | Repair restores the prior selection when a pending addition exists. Verify the first app before retrying. Partial settings can remain in a private `failed-add.*` directory. |
| Dashboard unavailable | Check its current IP, port, authorized sources and certificate. Confirm the client IP still matches its reservation. |
| DNS is healthy again | Verify the upstream and the `dns-healthcheck.test` rule. Choose **AdGuard Home → Enable DNS for configured networks**, review the sources and select **Enable**. |
| After a reboot | Check services, DNS, dashboard access, Tailscale and Site Manager. Use Repair if startup units are missing on a supported version. |
| After a firmware change | Review the detected capabilities. Keep native DNS if the gateway cannot safely apply the original filtering policy. |

## Roll back or uninstall

**Roll back to the previous version** requires a verified backup with the same apps. Select **Roll back** only if you accept restoring the saved AdGuard configuration. Changes made since the backup may be lost. This action cannot undo adding a second app.

**Uninstall and keep data** disables the managed services together. Restore any client DNS settings first, then select **Uninstall**. Data, credentials and Tailscale identity stay under `/data/ucg-fiber`. Repair can restore the installation. Keep this directory private. Removing a node from the Tailscale account is a separate action.

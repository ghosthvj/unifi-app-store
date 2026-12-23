# Tailscale

## Connect the gateway

1. Choose **Tailscale**. Keep **Link my account** checked. Sharing is off by default.
2. Select **Continue → Install**. Open the private link and approve the device.
3. Return to the terminal and choose **Check connection**.

![Tailscale setup](screenshots/tailscale.png)

To sign in later, uncheck **Link my account**. Reopen [the menu](maintenance.md) and choose **Tailscale → Configure account, subnets and exit node**.

## Check approvals

Open [Machines](https://login.tailscale.com/admin/machines) and find the gateway. Ask an administrator for device approval if needed.

If you enabled sharing, open **… → Edit route settings**, approve only the intended subnets or **Use as exit node**, then save. Choose **Check again** in the terminal.

## Optional sharing

Keep local access. Check existing VPNs and Site Magic for overlapping routes. Auto-approved routes can become available immediately.

| Option | What it allows |
| --- | --- |
| Incoming connections | Authorized devices can reach the gateway. Required for sharing. |
| Share a network | Authorized devices can reach the selected LAN. |
| Exit node | Clients can use the gateway’s internet connection and public IP. |
| Device name | Sets the name shown in Machines. |

Review the full list before choosing **Advertise**. It replaces the previous selection.

![Review shared networks](screenshots/review-tailscale.png)

Test from another device on mobile data. Check LAN access and [Site Manager](https://unifi.ui.com/). For internet access, select the gateway in the client’s [Exit Node menu](https://tailscale.com/docs/features/exit-nodes). Test IPv4 and IPv6 separately.

**Pause** disconnects the node but keeps its identity. To stop sharing permanently, withdraw routes and disable incoming connections.

## DNS

Manage DNS in the [Tailscale admin console](https://login.tailscale.com/admin/dns). Local AdGuard selections apply only to local traffic. The installer leaves Tailscale DNS unchanged. Tailscale SSH and importing routes stay off.

[Upgrading an older DNS redirect](maintenance.md#upgrading-an-older-dns-redirect) · [Recovery](recovery.md)

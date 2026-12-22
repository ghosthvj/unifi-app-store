# Tailscale

[Installation](installation.md) · [Menu](maintenance.md) · [Recovery](recovery.md)

## Connect the gateway

1. Choose **Tailscale**. Move with ↑ ↓ and press **Space** to change an option. No network is shared by default.
2. Choose **Continue** to review. Select **Install** to download, verify and install the app.
3. Open the private link, sign in and approve the device. Choose **Check connection** in the terminal.

![Tailscale setup](screenshots/tailscale.png)

| Option | What it does |
| --- | --- |
| Link my account | Turn off to install without signing in. Link later under **Tailscale → Configure account, subnets and exit node**. |
| Share a network | Reach devices on that LAN from an authorized remote device. Use the subnet and interface to identify it. |
| Exit node | Let authorized clients choose this router for internet access. This can expose your public IP to their internet traffic. |
| Incoming connections | Let authorized Tailscale devices reach the router. Sharing a network or an exit node requires this. |
| Device name | Change how the router appears in your Tailscale account. |

![Tailscale review](screenshots/review-tailscale.png)

On a basic terminal, choose **1** to leave the router unlinked, **2** to sign in without sharing or **3** to customize sharing. Tailscale SSH and importing other nodes’ routes stay off.

## Check approvals

Open [Machines](https://login.tailscale.com/admin/machines) and locate your device. If it needs [device approval](https://tailscale.com/docs/features/access-control/device-management/device-approval), ask an administrator to approve it. For advertised networks, open **… → Edit route settings**, enable the selected subnets and, if requested, **Use as exit node**. Save and select **Check again**.

You can also open **Tailscale → Configure account, subnets and exit node → Check account and route approvals**. A route that is not primary may be on standby. The router cannot confirm another device’s permissions or internet access. Test over mobile data. To use the exit node, select the router in the client’s [Exit Node menu](https://tailscale.com/docs/features/exit-nodes).

## Optional sharing

Keep local console access while changing these options. Review your tailnet access rules and existing gateways first. Auto-approval can make a new route usable immediately.

1. Choose **Tailscale → Configure account, subnets and exit node** and the option to change the node name, incoming connections, subnets or exit node.
2. Select only the networks you intend to share. Check for overlaps with Site Magic, other VPNs and existing subnet routers. Offering an exit node is a separate choice.
3. Review the full set of advertisements and select **Advertise** if prompted. Changes replace the previous set. Approve the intended routes and exit node in [Machines](https://login.tailscale.com/admin/machines) if needed.
4. Test from a separate tailnet client outside the LAN. Verify access to an allowed device and check [Site Manager](https://unifi.ui.com/). Test IPv4 and IPv6 exit traffic separately. An advertised route may still be awaiting approval or on standby.

To stop sharing, withdraw routes and block incoming connections. **Pause** disconnects the node while keeping its identity. Resuming a node with routes asks for confirmation.

## DNS

Manage DNS in the [Tailscale admin console](https://login.tailscale.com/admin/dns). The installer does not set nameservers, change the client DNS preference or redirect tunnel queries to AdGuard Home. The local network selection applies only to local traffic.

If you used the old gateway redirect, [review the upgrade steps](maintenance.md#upgrading-an-older-dns-redirect) before updating. Test name resolution and filtering separately from a remote client.

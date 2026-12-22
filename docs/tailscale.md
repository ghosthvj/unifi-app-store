# Tailscale

[Installation](installation.md) · [Menu](maintenance.md) · [Recovery](recovery.md)

## Connect the gateway

Choose **Tailscale**. Press Enter to link after setup, **1** to leave it unlinked or **3** to customize the node. Review the summary and type `INSTALL`.

![Default Tailscale configuration](screenshots/review-tailscale.png)

Open the private login link and approve the correct gateway in your account. Do not share the link. Verify the node in [Machines](https://login.tailscale.com/admin/machines). If you skipped sign-in, choose **App settings → Tailscale settings** from the installed menu.

The default setup uses userspace networking. Incoming connections are blocked. The gateway leaves Tailscale SSH off, ignores advertised DNS and routes, and does not advertise any LAN or exit node. Check the node key expiry in the admin console.

## Optional sharing

Keep local console access while changing these options. Review your tailnet access rules and existing gateways first. Auto-approval can make a new route usable immediately.

1. Choose **App settings → Tailscale settings** and the option to change the node name, incoming connections, subnets or exit node.
2. Select only the networks you intend to share. Check for overlaps with Site Magic, other VPNs and existing subnet routers. Offering an exit node is a separate choice.
3. Review the full set of advertisements and type `ADVERTISE` if prompted. Changes replace the previous set. Approve the intended routes and exit node in [Machines](https://login.tailscale.com/admin/machines) if needed.
4. Test from a separate tailnet client outside the LAN. Verify access to an allowed device and check [Site Manager](https://unifi.ui.com/). Test IPv4 and IPv6 exit traffic separately. An advertised route may still be awaiting approval or on standby.

To stop sharing, withdraw routes and block incoming connections. **Pause** disconnects the node while keeping its identity. Resuming a node with routes asks for confirmation.

## Filter DNS over Tailscale

With both apps installed, **App settings → Tailscale DNS with AdGuard** can filter traffic sent to port 53 of the management IPv4 address. This requires an advertised non-guest management LAN covered by AdGuard, a supported local NAT chain, a free process group and the required kernel support. The manager checks those conditions. This option leaves the tailnet’s DNS selection unchanged.

Choose **Check status** first. After enabling, query `ucg-block.test` from a remote client and inspect the AdGuard query log. To undo, choose **Remove this filter**. Tailscale may restart briefly.

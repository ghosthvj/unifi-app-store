# Install your first app

[Visual guide](README.md) · [Compatibility](../COMPATIBILITY.md) · [Recovery](recovery.md)

## 1. Open the console

Back up UniFi and check the [installer](../install.sh). From your local network, open **UniFi Network → Devices → your gateway → Settings → Debug**. Read the console warning. If Debug is unavailable, use an existing local SSH session with administrative access. The command must run on the gateway.

```sh
( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.5.0/install.sh) && bash -c "$installer" )
```

Check that the line ends with `"$installer" )`. If it was cut short, press <kbd>Ctrl</kbd>+<kbd>C</kbd> and paste it again. The gateway downloads the release and checks the ZIP before starting the wizard.

## 2. Choose one app

Use <kbd>↑</kbd> or <kbd>↓</kbd> and <kbd>Enter</kbd>, or type an app number and press <kbd>Enter</kbd>. Type `q` to exit. Select an **Available** app to install it. Select an **Installed** app to [manage it](maintenance.md#manage-installed-apps).

![App selection](screenshots/choose.png)

### AdGuard Home

**All networks** starts checked. Use ↑ ↓ to move. **Space** or **Enter** toggles the highlighted network. Select **Continue** and press **Enter** to review. **Tab** jumps to **Continue**. Toggle the first row to select or clear all. A plain terminal also accepts numbers like `1,3`. Select at least one network. An empty selection keeps the list open.

![AdGuard Home setup](screenshots/adguard.png)

The checkboxes control DNS filtering only. Open the **gateway’s HTTPS URL** from any detected eligible LAN that UniFi permits. This includes IoT and guest networks, even if unchecked for DNS. The installer leaves UniFi’s dashboard access rules unchanged.

For a first test, type **a** on the network screen and press **Enter**. Choose **Test on this computer only**. If prompted, enter your computer’s local IPv4 address. Keep **Dashboard access** limited to that IP and check both settings before installing.

### Tailscale

Use ↑ ↓ and **Space** to choose networks or an exit node. Keep **Link my account** checked to sign in after installation. Select **Continue** and press **Enter** to review. [See how each option works](tailscale.md).

![Tailscale setup](screenshots/tailscale.png)

## 3. Check and confirm

The wizard shows a summary for the chosen app. Choose **Install** or **Cancel** with ← → and press **Enter**. On a basic terminal, enter **1** to install or **2** to cancel. Keep the console open while the wizard downloads the binaries, verifies them, tests the app in isolation and starts the service.

![Review the AdGuard setup](screenshots/review.png)

### Open the dashboard

Save the **HTTPS URL**, username `admin` and generated password. The wizard displays the password once. On the authorized device, visit the printed URL, for example `https://192.168.1.1:13443/`. The port may differ. Open the browser’s certificate details and compare its SHA-256 fingerprint with the one in the console before signing in. Stop if they differ.

![AdGuard Home completion screen with sample credentials](screenshots/adguard-finish.png)

To find the URL again, select **AdGuard Home → Dashboard URL and sign-in**. The password only appears during setup.

### Check DNS before changing DHCP

The wizard reads the IPv4 DNS servers advertised by UniFi for the networks you selected. It checks before installation and again when setup finishes. **It never changes DHCP or renews leases.**

| Result | What to do |
| --- | --- |
| Gateway only | No DHCP change needed. |
| **Change** | Test the gateway first. Then set the network’s only DNS server to the IP after the arrow. A second resolver can bypass filtering. |
| **Verify** | The local DHCP settings are missing or unclear. Check the listed IP on the actual DHCP server, which may be external. |
| **Test only** | Set DNS on the selected device only. Leave network DHCP unchanged. |

From a device on the selected network, replace the example gateway address with the IP shown for that network.

```sh
nslookup -type=A dns-healthcheck.test 192.168.1.1
nslookup -type=A example.org 192.168.1.1
```

Expect `0.0.0.0` for the first query and a normal address for the second. With `dig`, repeat using `dig +tcp @192.168.1.1 dns-healthcheck.test A`. The installer excludes `dns-healthcheck.test` from both the query log and statistics. Upgrading enables both ignore lists, including any saved entries. Older results can remain until they expire. Keep the blocking rule for automatic recovery. Check the second query in the AdGuard query log and [Site Manager](https://unifi.ui.com/). Only clients sending DNS to the gateway use this path. The installer leaves DHCP unchanged.

For a network marked **Change**, open [UniFi Network → Settings → Networks](https://help.ui.com/hc/en-us/articles/15179064940439-UniFi-DNS-Records-and-Local-Hostnames), choose the network and find **DNS Server**. Enter only the recommended gateway IP. Renew one test client’s lease and check its DNS again. Review any existing local DNS dependencies before replacing a server.

To repeat the check, open **AdGuard Home → Change DNS networks** and choose **Continue** without changing the selection. This reads the gateway’s DHCP configuration. It cannot confirm what each client uses, including manual, encrypted or IPv6 DNS.

For Tailscale, check the gateway in [Machines](https://login.tailscale.com/admin/machines). To install the other app, [reopen the menu](maintenance.md).

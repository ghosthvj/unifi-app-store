# Install your first app

[Visual guide](README.md) · [Compatibility](../COMPATIBILITY.md) · [Recovery](recovery.md)

## 1. Open the console

Back up UniFi and check the [installer](../install.sh). From your local network, open **UniFi Network → Devices → your gateway → Settings → Debug**. Read the console warning. If Debug is unavailable, use an existing local SSH session with administrative access. The command must run on the gateway.

```sh
( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.24/install.sh) && bash -c "$installer" )
```

Check that the line ends with `"$installer" )`. If it was cut short, press <kbd>Ctrl</kbd>+<kbd>C</kbd> and paste it again. The gateway downloads the release and checks the ZIP before starting the wizard.

## 2. Choose one app

Use <kbd>↑</kbd> or <kbd>↓</kbd> and <kbd>Enter</kbd>, or type an app number and press <kbd>Enter</kbd>. Type `q` to exit. Select an **Available** app to install it. Select an **Installed** app to [manage it](maintenance.md#manage-installed-apps).

![App selection](screenshots/choose.png)

### AdGuard Home

**All networks** starts checked. Use ↑ ↓ to move. **Space** or **Enter** toggles the highlighted network. Select **Continue** and press **Enter** to review. **Tab** jumps to **Continue**. Toggle the first row to select or clear all. A plain terminal also accepts numbers like `1,3`. Select at least one network. An empty selection keeps the list open.

![AdGuard Home setup](screenshots/adguard.png)

The checkboxes control DNS filtering only. Open the **gateway’s HTTPS URL** from any detected eligible LAN that UniFi permits. This includes IoT and guest networks, even if unchecked for DNS. The installer leaves UniFi’s dashboard access rules unchanged.

For a private dashboard, a single test device or local DNS only, type **a** and press **Enter**. The advanced path can ask for your device IP.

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

From the selected device, replace the example gateway address with yours.

```sh
nslookup -type=A ucg-block.test 192.168.1.1
nslookup -type=A example.org 192.168.1.1
```

Expect `0.0.0.0` for the first query and a normal address for the second. With `dig`, repeat using `dig +tcp @192.168.1.1 ucg-block.test A`. Check the AdGuard query log and [Site Manager](https://unifi.ui.com/). Only clients sending DNS to the gateway use this path. The installer leaves DHCP unchanged. If you later change DHCP, use each selected network’s own gateway address and renew one test client first.

For Tailscale, check the gateway in [Machines](https://login.tailscale.com/admin/machines). To install the other app, [reopen the menu](maintenance.md).

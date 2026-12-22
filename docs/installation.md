# Install your first app

[Visual guide](README.md) · [Compatibility](../COMPATIBILITY.md) · [Recovery](recovery.md)

## 1. Open the console

Back up UniFi and check the [installer](../install.sh). From your local network, open **UniFi Network → Devices → your gateway → Settings → Debug**. Read the console warning. If Debug is unavailable, use an existing local SSH session with administrative access. The command must run on the gateway.

```sh
( installer=$(curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 60 https://raw.githubusercontent.com/jcastro/unifi-app-store/v1.4.12/install.sh) && bash -c "$installer" )
```

Check that the line ends with `"$installer" )`. If it was cut short, press <kbd>Ctrl</kbd>+<kbd>C</kbd> and paste it again. The gateway downloads the release and checks the ZIP before starting the wizard.

## 2. Choose one app

Use <kbd>↑</kbd> or <kbd>↓</kbd> and <kbd>Enter</kbd>, or type an app number and press <kbd>Enter</kbd>. Type `q` to exit. If you see a maintenance menu, the manager found an installation. [Add the missing app](maintenance.md#add-another-app) from there.

![App selection](screenshots/choose.png)

### AdGuard Home

In Debug, enter **the local IPv4 address of the computer that will open the dashboard**. For example, if the gateway is `192.168.1.1` and your laptop is `192.168.1.20`, enter `192.168.1.20`. Reserve that address in UniFi.

![AdGuard Home setup](screenshots/adguard.png)

| Choose | Result |
| --- | --- |
| **1** or Enter | Filter queries from this device to the gateway. Expanding this scope later requires reinstalling. |
| **2** | Filter queries from the entire detected network. Dashboard access stays limited to your device. |
| **3** | Select eligible LANs, devices and dashboard access separately. You can also keep DNS local to the gateway. |

### Tailscale

Press <kbd>Enter</kbd> to approve a private link when setup finishes. Choose **1** to leave the gateway unlinked or **3** for the [advanced options](tailscale.md).

![Tailscale setup](screenshots/tailscale.png)

## 3. Check and confirm

The wizard shows a summary for the chosen app. Check it before typing `INSTALL`. Any other answer cancels. Keep the console open while the wizard downloads the binaries, verifies them, tests the app in isolation and starts the service.

![Review the AdGuard setup](screenshots/review.png)

### Open the dashboard

Save the **HTTPS URL**, username `admin` and generated password. The wizard displays the password once. On the authorized device, visit the printed URL, for example `https://192.168.1.1:13443/`. The port may differ. Open the browser’s certificate details and compare its SHA-256 fingerprint with the one in the console before signing in. Stop if they differ.

### Check DNS before changing DHCP

From the selected device, replace the example gateway address with yours.

```sh
nslookup -type=A ucg-block.test 192.168.1.1
nslookup -type=A example.org 192.168.1.1
```

Expect `0.0.0.0` for the first query and a normal address for the second. With `dig`, repeat using `dig +tcp @192.168.1.1 ucg-block.test A`. Check the AdGuard query log and [Site Manager](https://unifi.ui.com/). Only clients sending DNS to the gateway use this path. The installer leaves DHCP unchanged. If you later change DHCP, use each selected network’s own gateway address and renew one test client first.

For Tailscale, check the gateway in [Machines](https://login.tailscale.com/admin/machines). To install the other app, [reopen the menu](maintenance.md).

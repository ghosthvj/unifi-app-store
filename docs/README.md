# Visual guide

[Install your first app](installation.md) · [Add another app](maintenance.md#add-another-app) · [Tailscale](tailscale.md) · [Updates](maintenance.md) · [Recovery](recovery.md) · [Security](security.md)

![Choose one app in the English wizard](screenshots/choose.png)

The screenshots show the wizard’s local preview with example addresses. On a gateway, the wizard uses the interfaces and devices it detects. Keep credentials, private links and network details out of screenshots.

[Test your gateway](../TESTING.md#test-your-gateway) · [Share your results](https://github.com/jcastro/unifi-app-store/issues/new?template=gateway-test.yml)

## Try it without a gateway

Extract the [release ZIP](https://github.com/jcastro/unifi-app-store/releases/tag/v1.5.0), open a terminal in its folder and run

```sh
sh setup.sh --demo-wizard
```

Try **1** for AdGuard Home. Run the preview again and choose **2** for Tailscale. The preview stops before downloading or installing anything.

| Preview | Command |
| --- | --- |
| Add Tailscale after AdGuard | `sh setup.sh --demo-menu adguard` |
| Add AdGuard after Tailscale | `sh setup.sh --demo-menu tailscale` |
| Manage both installed apps | `sh setup.sh --demo-menu` |
| Select dashboard clients | `sh setup.sh --demo-panel` |
| Try a third sample app | `sh setup.sh --demo-wizard 3` |
| Search a larger catalog | `sh setup.sh --demo 20` |

Menu previews display your choice and stop. Sample apps are demonstrations and are excluded from the public catalog.

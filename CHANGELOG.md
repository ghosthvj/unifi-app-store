# Changelog

## [1.4.13](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.13) · 2026-12-22

**Network selection and app management · Pre-release**

- Choose DNS networks with the arrow keys and Space. All eligible networks start selected. The standard gateway setup no longer asks for a computer IP.
- Use one HTTPS address on the gateway. On new installations, eligible LANs including guests and IoT can reach the login screen where UniFi permits. Choose advanced setup to restrict access. Existing dashboard restrictions stay in place on upgrade.
- Revisit configured DNS networks and dashboard access from the gateway menu. Remove one app or the entire installation with explicit confirmation.
- Keep a backup before updating. Check DNS, dashboard access and Site Manager afterward.

## [1.4.12](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.12) · 2026-12-22

**English edition · Pre-release for UniFi OS 6.0.19 and Network 11.1.61**

- Install one app at a time. Choose AdGuard Home or Tailscale, then return to the menu to add the other. The wizard only asks about the app you selected.
- Keep the first app’s files, account and update schedule. The manager checks the combined installation and includes recovery for an interrupted addition.
- Use `INSTALL` for a new installation or `UPDATE` to keep your existing apps and data. A fresh AdGuard dashboard opens in English. Existing dashboard preferences are preserved.
- Reopen the installed menu with `/data/ucg-fiber/current/open`. The previous on-gateway shortcut remains available for upgrades.
- Follow the English quick start, illustrated walkthrough and recovery guide. The command-line tools, sample app and automated checks now use English too.

Back up UniFi before installing. An upgrade can briefly interrupt the apps. Check DNS, dashboard access, Tailscale and Site Manager afterward.

# Testing

[View installer checks on GitHub](https://github.com/jcastro/unifi-app-store/actions/workflows/checks.yml)

## Local checks

Run these from a clean checkout. Use Python 3.9 or later and a current Node.js release.

```sh
python3 -EB -m unittest discover -s tests
python3 -IB -m unittest discover -s ci
node --test channel/test.mjs
python3 -IB ci/verify.py source
python3 -IB tools/build_package.py
python3 -IB ci/verify.py package
```

The build also runs the test suite from the extracted ZIP. An existing ZIP for the same version cannot be overwritten with different contents.

## What GitHub tests

Pushes, pull requests, version tags and release events run the checks. Manual and release runs also include macOS.

| Area | Coverage |
| --- | --- |
| Boot recovery | Simulated firmware and storage changes, real systemd service loss and re-creation on disposable Linux runners, isolated DNS fallback, offline starts and uninstall. These checks do not replace a real firmware upgrade. |
| Wizard | One app per run, default and advanced choices, multi-input rejection, cancellation, terminal sizes and interrupted input. |
| Install another app | Both orders, saved data, update preferences, duplicate choices, conflicting files and recovery after a failed switch or interrupted installation. Filesystem tests simulate systemd and gateway connectivity. |
| DHCP DNS check | Read-only access, tagged IPv4 pools, manual and mixed DNS, missing or external DHCP, non-default gateway IPs, single-device mode, SSH and repeat checks. |
| Independent apps | Per-app menus and service files, DNS preferences on startup, route changes, resume and rollback, plus cancellation and upgrade checks for legacy redirects. |
| Linux ARM64 and x86-64 | Verified app binaries on loopback in disposable network and process namespaces, both separately and together. DNS blocking, a positive UDP/TCP response and an unauthenticated Tailscale node. |
| Dashboard | Real HTTPS helper with authorized and excluded clients on three isolated networks. Tests cover reordered sockets, missing listeners, permission failures and a launcher that exits early. |
| Extensibility | Sample service, stable app numbers, isolated settings and removal, restricted permissions, saved configuration, restart and invalid data. |
| Distribution | Quick start commands, incomplete downloads, links, screenshots, release metadata, ZIP contents, permissions, checksum and published assets. |

## Hardware checks

Automated tests cannot reproduce a physical gateway, account permissions, WAN behavior or a firmware upgrade. On a test gateway, verify native DNS, filter behavior from selected and excluded clients, dashboard access, Tailscale approvals, Site Manager and a reboot. Check again after updates. Record model and software versions, and remove credentials and network identifiers before sharing logs.

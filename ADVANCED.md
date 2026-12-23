# Advanced setup

For the shortest path use [Quick start](README.md#quick-start). These commands run from a verified, extracted release on a computer with Python 3.9+ and local SSH access to the gateway. Replace all example addresses.

## Preview and diagnose

```sh
sh setup.sh --demo-wizard
python3 ucg.py --help
python3 ucg.py --host 192.168.1.1 doctor
python3 ucg.py --host 192.168.1.1 --apps adguard trial
```

Use `sh setup.sh` for the interactive SSH wizard. On macOS, `Install.command` opens the same wizard. The legacy `UCG-Fiber.command` menu is optional. Verify the gateway host key before signing in. The wizard asks about one app per run.

## AdGuard Home

Start with a read-only plan from the computer that will open the dashboard.

```sh
python3 ucg.py --host 192.168.1.1 --apps adguard plan --lan auto --panel-from 192.168.1.20 --dns-from 192.168.1.20
```

| Option | Effect |
| --- | --- |
| `--lan auto`, `--extra-lan 192.168.20.1/24` | Use the management LAN and optionally another gateway interface. |
| `--panel-from 192.168.1.20` | Restrict direct HTTPS access. Comma-separated addresses and networks are supported. |
| `--dns-from 192.168.1.20` | Allow DNS from this device. Repeat for other devices or prefixes. |
| `--local-dns` | Keep DNS on loopback with an authorized web dashboard. |
| `--dns-port`, `--web-port`, `--panel-port` | Pick distinct ports from 1024–65535. Automatic selection starts at 1053, 13000 and 13443 respectively. |
| `--upstream`, `--zone home.example=192.168.1.10` | Set a resolver or delegate a private zone to a separate DNS server. Avoid DNS loops. |
| `--four-lists` | Add 1Hosts Lite, OISD Small and Steven Black to the AdGuard DNS filter. |
| `--import-adguard /path/to/AdGuardHome.yaml` | Import filter lists, rewrites and custom rules from a trusted schema 35 backup. YAML requires PyYAML or Ruby. JSON is also supported. |

Choose a list preset or an import. New installs use their own administrator, upstreams, clients, limits and network settings. Imported lists are downloaded by the gateway. Keep backups private.

The low-level `install` action provisions services and enables daily stable updates for apps and the manager. Use `updates-off` for apps or `manager-off` for the manager. The matching commands to resume are `updates-on` and `manager-on`. Custom builds with local services keep manager updates manual.

The wizard also handles checks and DNS activation. Use `lan-preview` before `lan-on`. For example, preview a single device with `python3 ucg.py --host 192.168.1.1 lan-preview 192.168.1.1/24=192.168.1.20/32`. The source must already be allowed by AdGuard. Use `--shared-listener` only if a shared listener already covers the intended sources.

## Tailscale and maintenance

```sh
python3 ucg.py --host 192.168.1.1 status
python3 ucg.py --host 192.168.1.1 ts-info
python3 ucg.py --host 192.168.1.1 updates-check
```

Use the [Tailscale guide](https://github.com/jcastro/unifi-app-store/blob/main/docs/tailscale.md) before advertising a network. Run `python3 ucg.py routes --help` for explicit route options. Route changes replace previous advertisements.

For a new app alongside an installation use **Install** in the [menu](https://github.com/jcastro/unifi-app-store/blob/main/docs/maintenance.md). The advanced `add` action accepts one missing app with an explicit `--apps` value. The manager must match the installed version. The `both` profile remains available to automation and recovery for existing deployments.

## Add an app

For a standalone offline Python service, start with [examples/summary.py](examples/summary.py). Test the sample without installation using `sh setup.sh --demo-wizard 3`.

1. Copy the example to `apps/summary.py`. Use the Python 3.9 standard library. Support `--check settings.json` for validation and `settings.json` for normal startup.
2. In [compat.py](compat.py), set `LOCAL_SERVICES = (SAMPLE_SERVICE,)` in a development copy. For a new service use a permanent ID that matches its filename. Supply the app card, questions and defaults. Set `advanced=True` to hide optional questions.
3. Update the catalog count and table, run the [checks](TESTING.md) and test the selection, configuration and recovery paths. The packager includes only registered files.

The catalog uses each app’s stable ID for installation, settings and removal. Local services get a settings view from their declared questions. A network integration registers its setup in `STEPS` and its own menu in `APP_ACTIONS` in [wizard.py](wizard.py). Keep actions that affect the whole installation under Store.

The [service unit](gateway/local.service) runs with a temporary unprivileged user, private networking, 64 MiB of memory, 10% of one CPU and eight tasks. It requires systemd 247 or later. Settings live in `/data/ucg-fiber/apps/<id>.json`. A service needing network access, persistent app data, privileged operations or another binary requires a dedicated integration and tests. The single-app wizard offers independently installable services. Registry requirements and conflicts also apply to combined profiles.

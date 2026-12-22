# Optional stable channel

The [GitHub quick start](../README.md#quick-start) works independently. The optional Cloudflare Worker serves a waiting message until a stable release is available. The project keeps pre-releases out of automatic public distribution.

## Deploy the matching Worker

Build the script with `python3 -IB channel/build.py` from the repository root. Deploy its output to the Worker with a KV binding named `VERSIONS`. The English workflow uses `.github/workflows/channel.yml`, English endpoints and an exact GitHub identity check. Deploy the matching Worker before testing a private preview or promoting a stable version. A previous standby response can be recognized by the workflow, but a mismatched publisher cannot activate a release.

## Verify and publish

- Follow the [distribution checklist](../DISTRIBUTION.md). Only validated releases with the expected tag, checksum, release notes and checks are eligible.
- For a private 15-minute test use [Run workflow](https://github.com/jcastro/unifi-app-store/actions/workflows/channel.yml) from `main` with the preview tag. The preview expires without changing the public version.
- When hardware testing is complete, promoting the release on GitHub enables stable distribution. The workflow rechecks after release validation and once a day. It refuses to replace a newer release with an older one.
- Check the [active version](https://unifi.jonatancastro.com/version.json) after publication. Only the reduced installer archive and launch metadata are required. The Worker verifies the workflow’s short-lived GitHub identity. It does not need repository credentials.

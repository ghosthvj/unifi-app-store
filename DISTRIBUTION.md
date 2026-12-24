# Release checklist

The [quick start](README.md#quick-start) points to a specific GitHub tag. Anyone can download the installer without a GitHub account.

## Verify the download

Download both assets from the [release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.6.0) into the same folder. On macOS run

```sh
shasum -a 256 -c UniFi-App-Store-1.6.0.zip.sha256
```

On Linux use `sha256sum -c UniFi-App-Store-1.6.0.zip.sha256`. Compare the digest with the release notes before extracting. A checksum detects damaged files. Trust in the source still depends on GitHub and the publisher.

## Publish from a clean checkout

1. Update the version in the manager, launcher, command generator and guides. Add a dated English entry to the [changelog](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md).
2. Run [all checks](TESTING.md#local-checks) and validate the changes before tagging. Push the reviewed commit to main, then push its matching version tag.
3. GitHub Actions tests the tag and publishes a stable release with the ZIP, checksum and changelog notes. Gateways with automatic manager updates enabled can now install it.
4. Check the publishing job and the [public download](https://github.com/jcastro/unifi-app-store/releases/latest). Rerunning the job verifies the existing release without replacing it.

Keep temporary signed URLs from `command.py` or `Copy-Command.command` private.

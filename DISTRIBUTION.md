# Release checklist

The public [quick start](README.md#quick-start) points to a specific GitHub tag. Users need no GitHub account. A pre-release remains a pre-release until the maintainer promotes it.

## Verify the download

Download both assets from the [release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.5.2) into the same folder. On macOS run

```sh
shasum -a 256 -c UniFi-App-Store-1.5.2.zip.sha256
```

On Linux use `sha256sum -c UniFi-App-Store-1.5.2.zip.sha256`. Compare the digest with the release notes before extracting. A checksum detects damaged files. Trust in the source still depends on GitHub and the publisher.

## Publish from a clean checkout

1. Update the version in the manager, launcher, command generator and guides. Add a dated English entry to the [changelog](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md).
2. Run [all checks](TESTING.md#local-checks). Push the reviewed commit to main, then push its matching version tag.
3. GitHub Actions tests the tag, builds the ZIP and publishes a pre-release with notes and a checksum. A rerun verifies existing files without replacing them.
4. Check the publishing job and public download. Promote to stable only after hardware validation.

Keep temporary signed URLs from `command.py` or `Copy-Command.command` private.

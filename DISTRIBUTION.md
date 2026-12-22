# Release checklist

The public [quick start](README.md#quick-start) points to a specific GitHub tag. Users need no GitHub account. A pre-release remains a pre-release until the maintainer promotes it.

## Verify the download

Download both assets from the [release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.24) into the same folder. On macOS run

```sh
shasum -a 256 -c UniFi-App-Store-1.4.24.zip.sha256
```

On Linux use `sha256sum -c UniFi-App-Store-1.4.24.zip.sha256`. Compare the digest with the release notes before extracting. A checksum detects damaged files. Trust in the source still depends on GitHub and the publisher.

## Publish from a clean checkout

1. For every new version, add a dated English entry at the top of [CHANGELOG.md](https://github.com/jcastro/unifi-app-store/blob/main/CHANGELOG.md). Summarize user-visible changes, fixes and upgrade precautions. Update the version in the manager, command generator, launcher and guides.
2. Run [all checks](TESTING.md). Push the reviewed commit to main, then push its matching version tag (for example, `v1.5.0`). Ordinary commits never publish releases.
3. GitHub Actions checks the changelog, builds the ZIP and tests the tagged code on Linux and macOS. A passing tag automatically creates a **pre-release** with the changelog entry, quick start, ZIP and SHA-256 checksum. A missing or empty entry blocks publication.
4. Check the publishing job. It verifies the uploaded files and notes against the tag. A rerun verifies an existing release without overwriting it. Test the public download before announcing it.
5. Promote only after hardware validation. The [optional stable channel](https://github.com/jcastro/unifi-app-store/blob/main/channel/README.md) is separate from the direct GitHub command.

The optional `command.py` and macOS `Copy-Command.command` tools generate a time-limited command for a release asset. Treat a signed download URL as private. Never publish it in the README.

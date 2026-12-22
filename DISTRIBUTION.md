# Release checklist

The public [quick start](README.md#quick-start) points to a specific GitHub tag. Users need no GitHub account. A pre-release remains a pre-release until the maintainer promotes it.

## Verify the download

Download both assets from the [release](https://github.com/jcastro/unifi-app-store/releases/tag/v1.4.12) into the same folder. On macOS run

```sh
shasum -a 256 -c UniFi-App-Store-1.4.12.zip.sha256
```

On Linux use `sha256sum -c UniFi-App-Store-1.4.12.zip.sha256`. Compare the digest with the release notes before extracting. A checksum detects damaged files. Trust in the source still depends on GitHub and the publisher.

## Publish from a clean checkout

1. Update the version in the manager, command generator, launcher, guides and changelog. Keep the Git tag, archive name and installer URL aligned.
2. Run [all checks](TESTING.md). Push the reviewed commit and inspect the Actions run. Use the generated ZIP, checksum and `notes.md` together.
3. Create a pre-release at the tested commit. Use the generated notes and attach exactly the ZIP and its checksum. Keep published files immutable.
4. Check the release workflow and download both assets and the launcher without credentials. Verify the contents against the tag. Run the extracted wizard in preview mode.
5. Promote only after hardware validation. The [optional stable channel](https://github.com/jcastro/unifi-app-store/blob/main/channel/README.md) is separate from the direct GitHub command.

The optional `command.py` and macOS `Copy-Command.command` tools generate a time-limited command for a release asset. Treat a signed download URL as private. Never publish it in the README.

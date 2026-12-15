# PipeWire Routes for KDE Plasma 6

[![Test and deliver](https://github.com/cortezbuilds/plasma-pipewire-routes/actions/workflows/package.yml/badge.svg?branch=main)](https://github.com/cortezbuilds/plasma-pipewire-routes/actions/workflows/package.yml)
[Download a release](https://github.com/cortezbuilds/plasma-pipewire-routes/releases/latest)

See where each app sends audio. The panel counts active playback streams. The
popup follows the links through filters and virtual outputs to the device and
shows your system default separately.

<p><img src="docs/routes.png" width="420" alt="The music player goes through Studio EQ to a USB DAC while the default is Built-in Speakers"></p>

*Simulated playback in the actual Plasma popup.* The music player bypasses the
default speakers. The green path shows an active PipeWire link. Only listening
can confirm sound at the speakers.

## Install

Choose one method. A per-user installation takes precedence over a system
package. The original widget ID `com.cortezbuilds.hdmihealth` keeps existing
panel placements when upgrading from HDMI Audio Health.

### Portable widget

On a Plasma 6 desktop, install the Plasma 5 Support QML module with its executable
data engine, Kirigami, Python 3.9 or newer, `kpackagetool6` and the PipeWire
utilities including `pw-dump`. The Python helper uses only the standard library.
Download `plasma-pipewire-routes.plasmoid` from
[Releases](https://github.com/cortezbuilds/plasma-pipewire-routes/releases/latest),
[verify the download](#check-a-download), then install it as your desktop user.

```sh
kpackagetool6 -t Plasma/Applet -i plasma-pipewire-routes.plasmoid
```

For an existing per-user copy, use `-u` in place of `-i`. The widget contains its
helper and runs independently of the checkout.

### Arch Linux and CachyOS

On a Plasma 6 desktop, download the release's `-any.pkg.tar.zst` package and
[verify it](#check-a-download). In a directory containing one version, run

```sh
sudo pacman -U ./plasma-pipewire-routes-*-any.pkg.tar.zst
```

This is a third-party package. GitHub provides a build attestation. If your
pacman policy requires a trusted package signature, build locally from a
reviewed checkout instead. With `git` and `base-devel` installed, run

```sh
git clone https://github.com/cortezbuilds/plasma-pipewire-routes.git
cd plasma-pipewire-routes
less PKGBUILD
makepkg -si
```

### Add or remove the widget

Right-click the Plasma panel or desktop, select **Add Widgets**, search for
**PipeWire Routes** and add it. Log out and back in if Plasma caches a previous
version. To uninstall, remove it from the panel first. For a per-user copy run
`kpackagetool6 -t Plasma/Applet -r com.cortezbuilds.hdmihealth`. For the system
package use `sudo pacman -R plasma-pipewire-routes`.

### Check a download

Download `SHA256SUMS` alongside one or both packages. From that directory, check
the file hashes and verify the build provenance with a recent GitHub CLI.
Use the name of the package you downloaded in the second command.

```sh
sha256sum --check --ignore-missing SHA256SUMS
gh attestation verify plasma-pipewire-routes.plasmoid --repo cortezbuilds/plasma-pipewire-routes
```

## Read the graph

- **Routes** follows playback links, collapses duplicate channel links and
  shows one representative path per destination and activity state. One stream
  can reach multiple outputs. When there are no app streams the default route
  appears as a reference.
- **Outputs** lists physical and virtual sinks. Select a row for its node
  name, port, profile, availability and mute state. A missing rate means no
  negotiated format was observed. An unused disconnected port is normal.
- **Details** shows observations, the default node, stream count and sample
  time. **Check** flags conditions such as a muted active path, a routing loop
  or a missing default. **Error** means PipeWire explicitly reported a playback
  node or link error. **?** means data is unavailable or stale.

The widget samples `pw-dump` every five seconds in the panel and every two
seconds while open. It follows visible links and `node.link-group` filter pairs.
Private DSP or network hops may be invisible. It never records audio, uploads
data, changes routes or runs a repair. App and device names are local. Review
screenshots before sharing.

Optional buttons open installed tools. **Mixer** opens pavucontrol or KDE Sound.
**Routing** opens Sonusmix (native or Flatpak). **Graph** opens qpwgraph or Helvum.

## Troubleshooting

Run `pw-dump` in your desktop session. From the checkout, run
`python3 -I package/contents/code/routes.py` to see the widget's report. If
only the widget fails, check Plasma's PATH and the Plasma 5 Support module.
Reports older than 15 seconds are discarded. Include the Plasma and PipeWire
versions and a minimal anonymized route in bug reports. Keep raw dumps private.

## Development and releases

Run commands from the repository root. Qt tools should come from Qt 6. Override
`QT_BINS` if `qmake6 -query QT_INSTALL_BINS` points elsewhere.

| Command | Result |
| --- | --- |
| `make test` | Offline Python graph and archive tests |
| `make preview` | Qt Quick interaction tests and a synthetic screenshot at `dist/routes.png` |
| `make check` | Both test suites and strict Qt 6 QML lint |
| `make package` | Reproducible, allowlisted `dist/plasma-pipewire-routes.plasmoid` |
| `make verify` | Full checks, build and an isolated KPackage install, comparison and removal |
| `make arch` | Arch package in `dist/` using the local PKGBUILD |
| `bash tools/verify-arch.sh` | Both builds in a clean Arch checkout, payload comparison and SHA-256 manifest |

For interactive testing use Plasma SDK's
`plasmoidviewer -a com.cortezbuilds.hdmihealth -f application -s 440x560`
after installing. The automated test renderer uses synthetic data and launches
no audio tools.

[GitHub Actions](.github/workflows/package.yml) checks pull requests and
`main` on Python 3.9 and in an Arch Linux container. A successful build
provides both packages and `SHA256SUMS` in one artifact. Builds on `main`
and release tags also produce GitHub build attestations.

To release, update `KPlugin.Version` and `pkgver` together, reset `pkgrel` to
1 for a new version, and merge by pull request. On the tested `main` commit,
create and push a signed tag matching the version, such as `v2.0.1`. The
workflow checks tag and branch ancestry, reruns the tests, attests the
artifacts and publishes those same bytes to GitHub Releases. Only the release
job has repository write permission.

[MIT license](LICENSE) · Cortez Builds

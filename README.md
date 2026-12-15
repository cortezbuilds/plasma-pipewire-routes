# PipeWire Routes

A read-only KDE Plasma 6 widget that answers **where is this app sending audio?**
The panel counts active playback streams. Open it to see each path, including
virtual outputs and filters. The system default is shown separately: it need not
be the device actually playing a stream.

## Install

You need Plasma 6 with the Plasma 5 Support QML module and executable data engine,
Python 3.9+ (standard library only), and `pw-dump` from the PipeWire utilities.
No daemon, browser, root access, PulseAudio compatibility layer or particular
sound card is required. Review the widget and bundled Python code before installing.

From the repository root, with Make and `kpackagetool6` installed:

```sh
make package
kpackagetool6 -t Plasma/Applet -i dist/plasma-pipewire-routes.plasmoid
```

If you already have the archive, just install that file. Choose **Add Widgets →
PipeWire Routes**. The installation includes its own helper; you can remove or
move the checkout. To upgrade, use `-u` instead of `-i`. Log out and back in if
Plasma still shows an old version. Remove the widget from your panel and run
`kpackagetool6 -t Plasma/Applet -r com.cortezbuilds.hdmihealth` to uninstall.
The original HDMI Audio Health ID is intentional: upgrades keep panel placements.

## Reading the widget

- **Routes** follows links from playback streams. Parallel channel links count
  once. A stream can have several destinations. With no application streams,
  the widget shows the default path as a reference, not as live playback.
- **Outputs** lists physical and virtual sinks. Select a row to inspect its node
  name, port, profile, availability and mute state. A missing rate means no
  negotiated format was observed. A disconnected spare HDMI port is not a fault.
- **Details** explains observations and shows the default node, stream count
  and sample time. Idle or suspended is normal. **Check** means a route needs
  attention (for example a muted active path or a missing default). **Error**
  means PipeWire explicitly reported a playback node or link error. **?** means
  the data is missing or stale, not that sound has failed.

The widget samples `pw-dump` every five seconds in the panel and every two while
open. It follows visible links and `node.link-group` filter pairs. A private DSP
or network hop might not be visible. An active link does **not** prove audible
sound. The widget never records audio, uploads data, changes routes or runs a
repair. App and device names are local; check screenshots before sharing them.

Optional buttons open installed tools: **Mixer** (pavucontrol or KDE Sound),
**Routing** (Sonusmix, native or Flatpak) and **Graph** (qpwgraph or Helvum).
Hardware-specific recovery and logs belong to the separate host tools.

## Troubleshooting and contributing

Run `pw-dump` and `python3 -I package/contents/code/routes.py` in your desktop
session. If only the widget fails, check Plasma's PATH and the Plasma 5 Support
module. A report older than 15 seconds is discarded. When reporting a problem,
include Plasma and PipeWire versions and a minimal anonymized route, not a full
system dump.

`make check` runs offline unit and packaging tests and Qt 6 `qmllint` (located
via `qmake6`; override `QMLLINT` if necessary). After installing, preview with
`plasmoidviewer -a com.cortezbuilds.hdmihealth -f application -s 440x560` from
Plasma SDK. Test idle, active and unavailable states before submitting changes.

[MIT license](LICENSE) · Cortez Builds

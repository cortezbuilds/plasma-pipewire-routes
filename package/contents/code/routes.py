"""Read one PipeWire snapshot. Never infer a stream's destination from the default."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict, deque
from pathlib import Path

SINKS = {"Audio/Sink", "Audio/Duplex", "Audio/Sink/Virtual"}
PLAYBACK = "Stream/Output/Audio"


def first(params, key):
    return next(iter(params.get(key) or []), {})


def default_output(objects):
    for obj in objects:
        if obj.get("props", {}).get("metadata.name") != "default":
            continue
        for entry in obj.get("metadata", []):
            if entry.get("subject") != 0 or entry.get("key") != "default.audio.sink":
                continue
            value = entry.get("value")
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError:
                    return ""
            if isinstance(value, dict):
                return str(value.get("name") or "")
    return ""


def device_route(props, devices):
    """Use the selected route or a unique matching profile port, never the first GPU."""
    device = devices.get(str(props.get("device.id")), {})
    profile = props.get("card.profile.device")
    if profile is None:
        return {}
    ports = device.get("EnumRoute", [])
    for route in device.get("Route", []):
        if str(route.get("device")) == str(profile):
            # Some devices put static port details only in EnumRoute. The
            # selected route's device is a profile ID, not the port index.
            if route.get("index") is not None:
                for port in ports:
                    if str(port.get("index")) == str(route["index"]):
                        return {**port, **route}
            return route
    matches = [r for r in ports if str(profile) in map(str, r.get("devices", []))]
    return matches[0] if len(matches) == 1 else {}


def describe(node_id, info, devices, default):
    p = info["props"]
    params = info.get("params") or {}
    controls = first(params, "Props")
    fmt = first(params, "Format")
    route = device_route(p, devices)
    name = str(p.get("node.name") or f"#{node_id}")
    label = p.get("node.description") or p.get("node.nick") or name
    if p.get("media.class") == PLAYBACK:
        label = p.get("application.name") or label
    port = route.get("description") or route.get("name") or ""
    profile = p.get("device.profile.description") or p.get("device.profile.name") or ""
    group = name.startswith("sonusmix.group.") and p.get("media.class") in SINKS
    virtual = (
        group
        or p.get("node.virtual") in (True, "true")
        or p.get("media.class") == "Audio/Sink/Virtual"
    )
    kind = "Virtual" if virtual else "Output"
    if (
        p.get("media.class") == "Audio/Filter"
        or p.get("media.category") == "Filter"
        or p.get("media.role") == "DSP"
    ):
        kind = "Filter"
    signature = f"{name} {label} {profile} {port} {p.get('api.alsa.path', '')}".lower()
    if kind == "Output":
        if "hdmi" in signature or "displayport" in signature:
            kind = "HDMI / DP"
        elif "bluez" in signature or p.get("device.api") == "bluez5":
            kind = "Bluetooth"
        elif p.get("device.bus") == "usb" or "alsa_output.usb" in signature:
            kind = "USB"
    volumes = controls.get("channelVolumes") or []
    channels = fmt.get("channels") or p.get("audio.channels") or len(volumes) or None
    return {
        "id": node_id,
        "name": name,
        "label": str(label),
        "kind": kind,
        "needsOutput": group or name == "jamesdsp_sink",
        "default": name == default,
        "state": info.get("state") or "unknown",
        "error": info.get("error") or "",
        "available": route.get("available", "unknown"),
        "muted": controls.get("mute"),
        "zero": bool(volumes) and not any(volumes),
        "channels": channels,
        "rate": fmt.get("rate"),
        "profile": profile,
        "port": port,
    }


def walk(start, nodes, edges, bridges, sink_ids):
    """One path per reachable node and activity state; collapse parallel channel links."""
    queue = deque([(start, [], True)])
    seen = set()
    paths = []
    while queue:
        current, path, active = queue.popleft()
        if (current, active) in seen:
            continue
        seen.add((current, active))
        path = [*path, current]
        # A filter sink and its output stream are separate nodes in a link group.
        # Show the sink once, not the paired playback stream as another app.
        hops = [
            (target, states)
            for source in bridges.get(current, [current])
            for target, states in edges.get(source, {}).items()
        ]
        forward = [(n, states) for n, states in hops if n in nodes and n not in path]
        cycle = any(n in path for n, _ in hops)
        if cycle:
            paths.append({"hops": path, "active": False, "cycle": True})
        elif not forward:
            # A paired sink with no onward link is an incomplete filter.
            paths.append(
                {
                    "hops": path,
                    "active": active
                    and len(path) > 1
                    and current in sink_ids
                    and current not in bridges
                    and not nodes[current]["needsOutput"],
                    "cycle": False,
                }
            )
        for target, states in forward:
            queue.append((target, path, active and "active" in states))
    return paths


def snapshot(objects):
    if not isinstance(objects, list) or not any(
        o.get("type", "").endswith(":Core") for o in objects
    ):
        raise ValueError("No PipeWire core in snapshot")
    default = default_output(objects)
    devices = {
        str(o["id"]): (o.get("info") or {}).get("params") or {}
        for o in objects
        if o["type"].endswith(":Device")
    }
    nodes = {}
    outputs = []
    streams = []
    groups = defaultdict(list)
    sink_groups = {}
    edges = defaultdict(lambda: defaultdict(set))
    issues = []
    for obj in objects:
        info = obj.get("info") or {}
        props = info.get("props") or {}
        media = props.get("media.class", "")
        if obj["type"].endswith(":Link"):
            src, dst = info.get("output-node-id"), info.get("input-node-id")
            if src is not None and dst is not None:
                edges[src][dst].add(info.get("state", "unknown"))
            continue
        if not obj["type"].endswith(":Node") or (
            "Audio" not in media and props.get("media.type") != "Audio"
        ):
            continue
        key = obj["id"]
        node = nodes[key] = describe(key, info, devices, default)
        group = props.get("node.link-group")
        if media in SINKS:
            outputs.append(node)
            if group:
                sink_groups[key] = group
        elif media == PLAYBACK:
            streams.append(key)
            if group:
                groups[group].append(key)
        elif node["kind"] != "Filter":
            del nodes[key]
            continue
        if node["state"] == "error":
            issues.append(f"{node['label']}: {node['error'] or 'PipeWire node error'}")
    bridges = {
        key: groups[group] for key, group in sink_groups.items() if group in groups
    }
    internal = {key for group in bridges.values() for key in group}
    sink_ids = {o["id"] for o in outputs}
    # Do not mistake screen recording / hardware monitor links for playback.
    for key in sink_ids:
        if nodes[key]["kind"] != "Virtual":
            edges.pop(key, None)
    for src, targets in edges.items():
        for dst, states in targets.items():
            if "error" in states and src in nodes and dst in nodes:
                issues.append(
                    f"Link error: {nodes[src]['label']} → {nodes[dst]['label']}"
                )
    outputs.sort(
        key=lambda o: (
            not o["default"],
            o["available"] == "no",
            o["state"] != "running",
            o["label"].casefold(),
        )
    )
    selected = next((o for o in outputs if o["default"]), None)
    routes = []
    notes = []
    for key in streams:
        if key in internal:
            continue
        stream = nodes[key]
        paths = walk(key, nodes, edges, bridges, sink_ids)
        active = any(p["active"] for p in paths)
        if stream["state"] == "running" and not active:
            notes.append(
                f"{stream['label']}: running, but no active route to an output was observed."
            )
        routes.append({"id": key, "paths": paths, "active": active})
    routes.sort(key=lambda r: not r["active"])
    if not outputs:
        notes.append(
            "No audio outputs reported. Check your connection or audio profile."
        )
    elif default and not selected:
        notes.append(f"The default output {default} is not in this graph.")
    elif not default:
        notes.append("No default output reported. Apps may still have explicit routes.")
    elif selected and selected["available"] == "no":
        notes.append(
            "The default port is disconnected. Check the output selected in Sound settings."
        )
    for output in outputs:
        if (
            output["needsOutput"]
            and not edges.get(output["id"])
            and (
                output["default"]
                or any(
                    path["hops"][-1] == output["id"]
                    for r in routes
                    for path in r["paths"]
                )
            )
        ):
            notes.append(f"{output['label']}: no onward link from this virtual output.")
    for route in routes:
        for path in route["paths"]:
            if path["cycle"]:
                notes.append(
                    f"Loop in route from {nodes[route['id']]['label']}. Check the patchbay."
                )
            if path["active"]:
                # The UI collapses a filter pair. Check the hidden output
                # as well, but only if it feeds this particular destination.
                hops = path["hops"]
                paired = [
                    source
                    for current, target in zip(hops, hops[1:])
                    for source in bridges.get(current, ())
                    if "active" in edges.get(source, {}).get(target, ())
                ]
                for key in hops + paired:
                    node = nodes[key]
                    if node["available"] == "no":
                        notes.append(
                            f"{node['label']} reports a disconnected port on an active route."
                        )
                    if node["muted"] or node["zero"]:
                        problem = "muted" if node["muted"] else "at zero volume"
                        notes.append(
                            f"{node['label']} is {problem} on an active route."
                        )
    notes = list(dict.fromkeys(notes))
    active = sum(r["active"] for r in routes)
    state = "error" if issues else "notice" if notes else "active" if active else "idle"
    return {
        "state": state,
        "active": active,
        "defaultName": default,
        "defaultId": selected["id"] if selected else None,
        "nodes": nodes,
        "hdmi": hdmi_ports(objects),
        "outputs": [o["id"] for o in outputs],
        "routes": routes,
        "defaultPaths": walk(selected["id"], nodes, edges, bridges, sink_ids)
        if selected
        else [],
        "issues": issues,
        "notes": notes,
    }


def hdmi_ports(objects):
    """Offer only connected ACP HDMI ports and their output-only profiles."""
    ports = []
    labels = {"stereo": "Stereo", "surround": "5.1", "surround71": "7.1"}
    for obj in objects:
        if not obj["type"].endswith(":Device"):
            continue
        info = obj.get("info") or {}
        props = info.get("props") or {}
        serial = props.get("object.serial")
        card = props.get("device.name", "")
        if not str(serial).isdigit() or not card.startswith("alsa_card."):
            continue
        params = info.get("params") or {}
        current = first(params, "Profile").get("index")
        for port in params.get("EnumRoute", []):
            if port.get("available") != "yes" or not port.get("name", "").startswith(
                "hdmi-output-"
            ):
                continue
            raw = port.get("info") or []
            details = raw if isinstance(raw, dict) else dict(zip(raw[1::2], raw[2::2]))
            options = []
            for profile in params.get("EnumProfile", []):
                idx = profile.get("index")
                if (
                    idx not in port.get("profiles", [])
                    or profile.get("available") == "no"
                    or type(idx) is not int
                ):
                    continue
                match = re.fullmatch(
                    r"output:hdmi-(stereo|surround|surround71)(?:-extra[0-9]+)?",
                    profile.get("name", ""),
                )
                if match:
                    options.append(
                        {
                            "index": idx,
                            "name": profile["name"],
                            "label": labels[match[1]],
                            "selected": idx == current,
                        }
                    )
            if options:
                ports.append(
                    {
                        "serial": str(serial),
                        "card": card,
                        "label": details.get("device.product.name")
                        or port.get("description")
                        or port["name"],
                        "channels": details.get("audio.channels.detected", ""),
                        "options": options,
                    }
                )
    return ports


def dump():
    return json.loads(
        subprocess.run(["pw-dump"], capture_output=True, check=True, timeout=3).stdout
    )


def find_profile(serial, index):
    for port in hdmi_ports(dump()):
        if port["serial"] == serial:
            for option in port["options"]:
                if str(option["index"]) == index:
                    return port["card"], option
    raise ValueError("HDMI profile no longer available. Refresh Outputs.")


def set_profile(serial, index):
    card, option = find_profile(serial, index)
    if option["selected"]:
        return
    subprocess.run(
        ["pactl", "set-card-profile", card, option["name"]], check=True, timeout=4
    )
    for _ in range(5):
        time.sleep(0.2)
        _, current = find_profile(serial, index)
        if current["selected"] and current["name"] == option["name"]:
            return
    raise ValueError("The HDMI profile change was not confirmed.")


SONUSMIX = "org.sonusmix.Sonusmix"


def sonusmix_state(model):
    """Build an unlocked 0.1.1 matrix. IDs are valid only for this launch."""
    endpoints = []

    def endpoint(key, kind):
        desc = f"EphemeralNode({int(key)}, {kind})"
        label = model["nodes"][key]["label"]
        title = json.dumps(
            "".join(c if c.isprintable() else " " for c in label)[:128],
            ensure_ascii=False,
        )
        endpoints.append(
            f'{desc}: (descriptor: {desc}, is_placeholder: false, display_name: {title}, custom_name: None, icon_name: "", details: [], volume: 1.0, volume_mixed: true, volume_locked_muted: UnmutedUnlocked)'
        )
        return desc

    sources = [endpoint(r["id"], "source") for r in model["routes"]]
    sinks = [
        endpoint(key, "sink")
        for key in model["outputs"]
        if model["nodes"][key]["available"] != "no"
        and not model["nodes"][key]["name"].startswith("sonusmix.group.")
    ]
    return (
        '(version: "0.1.1", state: ('
        f"active_sources: [{', '.join(sources)}], active_sinks: [{', '.join(sinks)}], "
        f"endpoints: {{{', '.join(endpoints)}}}, "
        "links: [], persistent_nodes: {}, applications: {}, devices: {}, group_nodes: {}))"
    )


def open_sonusmix():
    # Keep private file formats version-gated. Other versions open normally.
    info = subprocess.run(
        ["flatpak", "info", SONUSMIX],
        env={**os.environ, "LC_ALL": "C"},
        capture_output=True,
        timeout=5,
        text=True,
        check=True,
    )
    # The upstream 0.1.1 export has no AppStream version. Match that build by digest.
    known = "dec920206e1cb276ccfd97255a26c4c539156ff2fc4d640a9eeb1e4d79c577bd"
    if known not in info.stdout and not re.search(
        r"(?m)^\s*Version:\s*0\.1\.1\s*$", info.stdout
    ):
        return subprocess.call(["flatpak", "run", SONUSMIX])
    cache = Path.home() / ".var/app" / SONUSMIX / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pipewire-routes-", dir=cache) as session:
        data = Path(session) / SONUSMIX
        data.mkdir()
        (data / "state.ron").write_text(
            sonusmix_state(snapshot(dump())), encoding="utf-8"
        )
        return subprocess.call(
            ["flatpak", "run", f"--env=SONUSMIX_DATA_DIR={session}", SONUSMIX]
        )


def tools():
    """Only expose fixed, installed launchers; no device data becomes a command."""
    commands = {
        "mixer": ["pavucontrol"],
        "graph": ["qpwgraph"],
        "sonusmix": ["sonusmix"],
        "jamesdsp": ["jamesdsp"],
    }
    if not shutil.which("pavucontrol"):
        commands["mixer"] = ["systemsettings", "kcm_pulseaudio"]
    if not shutil.which("qpwgraph"):
        commands["graph"] = ["helvum"]
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    for tool, app in (
        ("sonusmix", "org.sonusmix.Sonusmix"),
        ("jamesdsp", "me.timschneeberger.jdsp4linux"),
    ):
        if not shutil.which(tool) and any(
            (p / "app" / app / "current/active").exists()
            for p in (data / "flatpak", Path("/var/lib/flatpak"))
        ):
            commands[tool] = ["flatpak", "run", app]
    if shutil.which("pactl"):
        commands["profile"] = ["pactl"]
    if shutil.which("qdbus6") and shutil.which(commands["jamesdsp"][0]):
        commands["jamesdsp"] = [
            "qdbus6",
            "me.timschneeberger.jdsp4linux",
            "/jdsp4linux/gui",
            "me.timschneeberger.jdsp4linux.Gui.raiseWindow",
            "||",
            *commands["jamesdsp"],
        ]
    return {
        key: " ".join(argv) for key, argv in commands.items() if shutil.which(argv[0])
    }


def read_graph():
    try:
        return snapshot(dump())
    except FileNotFoundError:
        reason = "Install the PipeWire utilities (pw-dump)."
    except subprocess.TimeoutExpired:
        reason = "PipeWire did not respond within 3 seconds."
    except (OSError, subprocess.CalledProcessError):
        reason = "Could not run pw-dump. Check your PipeWire user session."
    except (ValueError, KeyError, TypeError, AttributeError):
        reason = "Unreadable graph. Check the output of pw-dump."
    return {"state": "unknown", "reason": reason}


if __name__ == "__main__":
    if sys.argv[1:] == ["--sonusmix"]:
        sys.exit(open_sonusmix())
    if len(sys.argv) > 1:
        if len(sys.argv) != 4 or sys.argv[1] != "--set-profile":
            sys.exit("Expected --set-profile SERIAL INDEX")
        try:
            set_profile(*sys.argv[2:])
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            sys.exit(str(error))
        sys.exit(0)
    print(
        json.dumps(
            {**read_graph(), "tools": tools(), "checked": int(time.time() * 1000)}
        )
    )

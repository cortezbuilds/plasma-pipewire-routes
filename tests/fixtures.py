"""Generate test inputs for Qt Quick using the real graph parser."""

import json

from tests.test_routes import graph, hdmi_card, link, node, routes


def demo():
    stereo = {"Format": [{"channels": 2, "rate": 48000}]}
    return graph(
        hdmi_card(),
        node(1, "speakers", props={"node.description": "Built-in Speakers"}),
        node(2, "Music Player", routes.PLAYBACK, "running", stereo),
        node(3, "Studio EQ", "Audio/Filter", "running", stereo),
        node(
            4,
            "alsa_output.usb.demo",
            state="running",
            params=stereo,
            props={"node.description": "USB Audio DAC"},
        ),
        link(2, 3),
        link(3, 4),
    )


if __name__ == "__main__":
    reports = {
        "active": dict(
            demo(),
            tools={
                "mixer": "pavucontrol",
                "sonusmix": "sonusmix",
                "jamesdsp": "jamesdsp",
                "profile": "pactl",
                "graph": "qpwgraph",
            },
        ),
        "idle": graph(node(1, "speakers")),
        "error": graph(node(1, "speakers", state="error")),
        "notice": graph(),
        "unknown": {"state": "unknown", "reason": "PipeWire unavailable"},
    }
    print("var reports = " + json.dumps(reports))

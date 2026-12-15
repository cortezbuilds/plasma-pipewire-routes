import json
import subprocess
import unittest
from unittest.mock import patch

from package.contents.code import routes


def obj(kind, key, **info):
    return {"type": "PipeWire:Interface:" + kind, "id": key, "info": info}


def node(key, name, media="Audio/Sink", state="suspended", params=None, props=None):
    props = {"node.name": name, "media.class": media, **(props or {})}
    return obj("Node", key, state=state, props=props, params=params or {})


def link(src, dst, state="active"):
    return obj(
        "Link", 100, **{"output-node-id": src, "input-node-id": dst, "state": state}
    )


def graph(*items, default="speakers"):
    meta = obj("Metadata", 20)
    meta.update(
        props={"metadata.name": "default"},
        metadata=[
            {"subject": 0, "key": "default.audio.sink", "value": {"name": default}}
        ],
    )
    return routes.snapshot([obj("Core", 0), meta, *items])


class RoutesTest(unittest.TestCase):
    def test_idle_without_hdmi_or_recovery_service(self):
        model = graph(node(1, "speakers"))
        self.assertEqual(model["state"], "idle")
        self.assertEqual(model["routes"], [])
        self.assertIsNone(model["nodes"][1]["muted"])

    def test_actual_dsp_path_is_not_the_default(self):
        model = graph(
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK, "running"),
            node(3, "bus", props={"node.virtual": True}),
            node(
                4, "eq", "", props={"media.type": "Audio", "media.category": "Filter"}
            ),
            node(5, "usb"),
            link(2, 3),
            link(2, 3),
            link(3, 4),
            link(4, 5),
        )
        self.assertEqual(model["defaultId"], 1)
        self.assertEqual(model["active"], 1)
        self.assertEqual(
            model["routes"][0]["paths"],
            [{"hops": [2, 3, 4, 5], "active": True, "cycle": False}],
        )

    def test_filter_pair_is_not_an_app(self):
        group = {"node.link-group": "filter", "node.virtual": True}
        model = graph(
            node(1, "speakers", props=group),
            node(2, "playback", routes.PLAYBACK, props=group),
            node(3, "device"),
            link(2, 3, "paused"),
        )
        self.assertEqual(model["defaultPaths"][0]["hops"], [1, 3])
        self.assertEqual(model["state"], "idle")
        self.assertFalse(model["routes"])

    def test_fanout_and_mute(self):
        model = graph(
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK, "running"),
            node(3, "usb", params={"Props": [{"mute": True}]}),
            link(2, 1),
            link(2, 3),
        )
        self.assertEqual(len(model["routes"][0]["paths"]), 2)
        self.assertEqual(model["active"], 1)
        self.assertEqual(model["state"], "notice")
        self.assertIn("muted", model["notes"][0])

    def test_running_without_link_is_not_proof_of_failure(self):
        model = graph(
            node(1, "speakers"), node(2, "player", routes.PLAYBACK, "running")
        )
        self.assertEqual(model["state"], "notice")
        self.assertEqual(model["active"], 0)

    def test_errors_are_evidence(self):
        self.assertEqual(graph(node(1, "speakers", state="error"))["state"], "error")
        model = graph(
            node(1, "speakers"), node(2, "player", routes.PLAYBACK), link(2, 1, "error")
        )
        self.assertIn("Link error", model["issues"][0])

    def test_disconnected_secondary_port_is_neutral(self):
        device = obj(
            "Device",
            9,
            params={
                "EnumRoute": [
                    {"devices": [4], "available": "yes"},
                    {"devices": [0], "available": "no"},
                ]
            },
        )
        hdmi = node(
            2,
            "hdmi",
            props={"device.id": "9", "card.profile.device": 0, "audio.channels": 6},
        )
        model = graph(node(1, "speakers"), hdmi, device)
        self.assertEqual(model["nodes"][2]["available"], "no")
        self.assertEqual(model["nodes"][2]["channels"], 6)
        self.assertEqual(model["state"], "idle")

    def test_no_default_and_no_output_are_not_healthy(self):
        for args in ([], [node(1, "other")]):
            self.assertEqual(graph(*args)["state"], "notice")

    def test_loop_is_bounded(self):
        model = graph(
            node(1, "speakers", props={"node.virtual": True}),
            node(2, "player", routes.PLAYBACK),
            link(2, 1),
            link(1, 2),
        )
        self.assertTrue(model["routes"][0]["paths"][0]["cycle"])

    def test_paused_channel_is_not_playback(self):
        model = graph(
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK),
            link(2, 1, "paused"),
        )
        self.assertEqual(model["state"], "idle")
        self.assertEqual(model["active"], 0)

    def test_partial_filter_route_is_not_active_playback(self):
        model = graph(
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK, "running"),
            node(3, "EQ", "Audio/Filter"),
            link(2, 3),
        )
        self.assertEqual(model["state"], "notice")
        self.assertFalse(model["routes"][0]["paths"][0]["active"])

    def test_recording_is_not_a_playback_destination(self):
        model = graph(
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK, "running"),
            node(3, "capture", "Stream/Input/Audio"),
            link(2, 1),
            link(1, 3),
        )
        self.assertEqual(model["routes"][0]["paths"][0]["hops"], [2, 1])
        self.assertNotIn(3, model["nodes"])

    def test_unavailable_graph_does_not_invent_health(self):
        for failure in (FileNotFoundError(), subprocess.TimeoutExpired("pw-dump", 3)):
            with patch.object(subprocess, "run", side_effect=failure):
                self.assertEqual(routes.read_graph()["state"], "unknown")
        for raw in (b"bad input", json.dumps([]), json.dumps([None])):
            with patch.object(
                subprocess, "run", return_value=subprocess.CompletedProcess([], 0, raw)
            ):
                self.assertEqual(routes.read_graph()["state"], "unknown")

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

    def test_paired_filter_without_egress_is_incomplete(self):
        group = {"node.link-group": "eq", "node.virtual": True}
        model = graph(
            node(1, "speakers", props=group),
            node(2, "playback", routes.PLAYBACK, props=group),
            node(3, "player", routes.PLAYBACK, "running"),
            link(3, 1),
        )
        self.assertEqual(model["active"], 0)
        self.assertEqual(model["state"], "notice")
        self.assertEqual(model["routes"][0]["paths"][0]["hops"], [3, 1])

    def test_muted_filter_egress_is_reported_only_on_its_active_path(self):
        group = {"node.link-group": "eq", "node.virtual": True}
        muted = {"Props": [{"mute": True}]}
        items = [
            node(1, "speakers"),
            node(2, "eq", props=group),
            node(3, "eq playback", routes.PLAYBACK, props=group, params=muted),
            node(4, "player", routes.PLAYBACK, "running"),
            node(5, "other playback", routes.PLAYBACK, props=group),
            node(6, "headset"),
            link(4, 2),
            link(5, 6),
        ]
        live = graph(*items, link(3, 1))
        self.assertEqual(live["active"], 1)
        self.assertEqual(len(live["routes"]), 1)
        self.assertIn("eq playback is muted", live["notes"][0])
        self.assertEqual(graph(*items, link(3, 1, "paused"))["notes"], [])

    def test_cycle_does_not_hide_a_working_branch(self):
        model = graph(
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK, "running"),
            node(3, "eq", "Audio/Filter"),
            link(2, 3),
            link(3, 3),
            link(3, 1),
        )
        self.assertEqual(model["active"], 1)
        self.assertTrue(any("Loop" in note for note in model["notes"]))
        self.assertTrue(
            any(p["cycle"] and not p["active"] for p in model["routes"][0]["paths"])
        )

    def test_selected_port_uses_matching_route_info_only(self):
        device = obj(
            "Device",
            9,
            params={
                "Route": [{"index": 2, "device": 0}],
                "EnumRoute": [
                    {
                        "index": 1,
                        "devices": [0],
                        "description": "HDMI",
                        "available": "yes",
                    },
                    {
                        "index": 2,
                        "devices": [0],
                        "description": "Headphones",
                        "available": "no",
                    },
                ],
            },
        )
        sink = node(1, "speakers", props={"device.id": 9, "card.profile.device": "0"})
        model = graph(sink, device)
        self.assertEqual(model["nodes"][1]["port"], "Headphones")
        self.assertEqual(model["state"], "notice")
        device["info"]["params"]["Route"] = []
        self.assertEqual(graph(sink, device)["nodes"][1]["available"], "unknown")

    def test_numeric_node_labels_do_not_break_output_sorting(self):
        model = graph(node(1, "speakers", props={"node.description": 123}))
        self.assertEqual(model["nodes"][1]["label"], "123")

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

    def test_sonusmix_group_requires_onward_link(self):
        items = [
            node(1, "speakers"),
            node(2, "player", routes.PLAYBACK, "running"),
            node(
                3,
                "sonusmix.group.X",
                "Audio/Duplex",
                props={"node.description": "HDMI TV"},
            ),
            link(2, 3),
        ]
        disconnected = graph(*items)
        self.assertEqual(disconnected["nodes"][3]["kind"], "Virtual")
        self.assertEqual(disconnected["state"], "notice")
        self.assertEqual(disconnected["active"], 0)
        self.assertIn("HDMI TV", str(disconnected["notes"]))
        self.assertEqual(
            graph(*items, link(3, 1))["routes"][0]["paths"],
            [{"hops": [2, 3, 1], "active": True, "cycle": False}],
        )
        self.assertEqual(
            graph(
                node(1, "jamesdsp_sink", props={"node.virtual": True}),
                *items[1:2],
                link(2, 1),
            )["active"],
            0,
        )

    def test_hdmi_profiles_and_action(self):
        device = hdmi_card()
        ports = graph(node(1, "speakers"), device)["hdmi"]
        self.assertEqual(
            [opt["label"] for opt in ports[0]["options"]], ["Stereo", "5.1", "7.1"]
        )
        self.assertEqual(ports[0]["channels"], "6")
        self.assertTrue(ports[0]["options"][1]["selected"])
        with (
            patch.object(routes, "dump", return_value=[device]),
            patch.object(subprocess, "run") as call,
        ):
            for args in [("50", "4"), ("51", "3"), ("50", "2;echo"), ("50", "0")]:
                with self.assertRaises(ValueError):
                    routes.set_profile(*args)
            call.assert_not_called()
            with patch.object(routes, "dump", side_effect=[[device], [hdmi_card(3)]]):
                routes.set_profile("50", "3")
            self.assertEqual(
                call.call_args.args[0],
                [
                    "pactl",
                    "set-card-profile",
                    "alsa_card.demo",
                    "output:hdmi-surround71-extra1",
                ],
            )


def hdmi_card(selected=2):
    return obj(
        "Device",
        9,
        props={"object.serial": 50, "device.name": "alsa_card.demo"},
        params={
            "Profile": [{"index": selected}],
            "EnumProfile": [
                {
                    "index": i,
                    "available": "yes",
                    "name": "output:hdmi-" + mode + "-extra1",
                }
                for i, mode in enumerate(
                    ("invalid", "stereo", "surround", "surround71", "stereo")
                )
            ],
            "EnumRoute": [
                {
                    "name": "hdmi-output-1",
                    "available": "yes",
                    "profiles": [0, 1, 2, 3],
                    "info": [
                        2,
                        "device.product.name",
                        "TV",
                        "audio.channels.detected",
                        "6",
                    ],
                },
                {"name": "hdmi-output-2", "available": "no", "profiles": [4]},
            ],
        },
    )


class MatrixTest(unittest.TestCase):
    def test_only_live_endpoints_without_links_or_injected_syntax(self):
        matrix = routes.sonusmix_state(
            graph(
                node(1, "speakers"),
                node(2, 'weird "name"', routes.PLAYBACK, "running"),
                node(3, "sonusmix.group.X", "Audio/Duplex"),
                link(2, 1),
            )
        )
        self.assertIn("active_sinks: [EphemeralNode(1, sink)]", matrix)
        self.assertIn("active_sources: [EphemeralNode(2, source)]", matrix)
        self.assertNotIn("EphemeralNode(3", matrix)
        self.assertIn(json.dumps('weird "name"'), matrix)
        self.assertIn("links: []", matrix)

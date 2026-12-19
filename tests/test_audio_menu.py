"""Exercise audio actions with fake PipeWire graphs (no sound hardware)."""
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


class AudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script_dir = str(Path(__file__).resolve().parents[1] / "scripts/polybar")
        sys.path.insert(0, cls.script_dir)
        cls.audio = importlib.import_module("audio_menu")
        cls.integrations = importlib.import_module("integrations")

    @classmethod
    def tearDownClass(cls):
        sys.path.remove(cls.script_dir)

    def setUp(self):
        self.graph = [
            self.node(10, 100, "alsa_output.pci.analog", "Speakers"),
            self.node(20, 200, "bluez_output.test", "BT | Headset!"),
            self.node(30, 300, "mic", "Microphone", "Audio/Source"),
            self.node(40, 400, "sink.monitor", "Monitor", "Audio/Source"),
        ]
        self.json_run = Mock(side_effect=lambda *_: self.graph)
        self.run = Mock(return_value="id 10, type PipeWire:Interface:Node")
        self.change = Mock(return_value=True)
        self.speaker, self.headset = self.audio.devices(self.json_run, "volume")

    @staticmethod
    def node(ident, serial, name, description, kind="Audio/Sink", state="idle"):
        return {"id": ident, "type": "PipeWire:Interface:Node", "info": {
            "state": state, "props": {"media.class": kind, "object.serial": serial,
                                      "node.name": name, "node.description": description}}}

    def act(self, chosen, operation, value=None):
        return self.audio.action(self.run, self.json_run, "volume", self.speaker,
                                 chosen, operation, value, change=self.change)

    def test_device_classes_and_sanitized_label(self):
        self.assertEqual(self.headset.option, "20: BT Headset")
        self.assertEqual([d.ident for d in self.audio.devices(self.json_run, "mic")], [30])

    def test_switch_preserves_level_and_mute(self):
        self.assertIsNone(self.act(self.headset, "switch", 99))
        self.change.assert_called_once_with("wpctl", "set-default", "20")

    def test_gain_changes_only_current_node(self):
        self.assertIsNone(self.act(self.speaker, "gain", 35))
        self.change.assert_called_once_with("wpctl", "set-volume", "-l", "1.0", "10", "35%")

    def test_gain_does_not_change_other_device(self):
        self.assertIsNotNone(self.act(self.headset, "gain", 35))
        self.change.assert_not_called()

    def test_default_changed_externally(self):
        self.run.return_value = "id 20, type PipeWire:Interface:Node"
        self.assertIsNotNone(self.act(self.speaker, "mute"))
        self.change.assert_not_called()

    def test_disconnected_device(self):
        self.graph.pop(1)
        self.assertIsNotNone(self.act(self.headset, "switch"))
        self.change.assert_not_called()

    def test_reused_id_not_accepted(self):
        self.graph[1]["info"]["props"]["object.serial"] = 201
        self.assertIsNotNone(self.act(self.headset, "switch"))
        self.change.assert_not_called()

    def test_failed_command_reported(self):
        self.change.return_value = False
        self.assertIsNotNone(self.act(self.headset, "switch"))

    def test_explicit_mute_only_current(self):
        self.assertIsNone(self.act(self.speaker, "mute"))
        self.change.assert_called_once_with("wpctl", "set-mute", "10", "toggle")

    def test_invalid_volume_rejected(self):
        for value in (-1, 101, None):
            self.assertIsNotNone(self.act(self.speaker, "gain", value))
        self.change.assert_not_called()

    def test_device_icons_and_mute_display(self):
        self.assertEqual(self.audio.output_icon('node.name = "bluez_output.test"'), "󰥰")
        self.assertEqual(self.audio.output_icon('node.name = "alsa_output.hdmi" Headphones'), "󰍹")
        self.assertEqual(self.audio.output_icon('node.name = "alsa_output.pci.analog"'), "󰓃")
        for props, icon in (
            ('node.name = "bluez_output.test"', "󰥰"),
            ('node.name = "alsa_output.hdmi"', "󰍹"),
            ('node.name = "alsa_output.pci.analog"', "󰓃"),
        ):
            with self.subTest(device=props):
                self.assertEqual(self.audio.label(props, 45, True),
                                 "%{F#5C6370}" + icon + "%{F-}")
                self.assertEqual(self.audio.label(props, 45, False), icon + " 45%")

    def test_parse_volume(self):
        self.assertEqual(self.audio.parse_volume("Volume: 0.47 [MUTED]"), (47, True))
        self.assertEqual(self.audio.parse_volume("Volume: 0.00"), (0, False))
        for raw in ("", "Volume: NaN", "Volume: 0.5.5", "Volume: -1"):
            self.assertIsNone(self.audio.parse_volume(raw))

    def test_default_missing_fallback(self):
        self.run.return_value = ""
        launch = Mock()
        self.audio.show_menu(self.run, self.json_run, "mic", launch)
        launch.assert_called_once_with("pavucontrol", "--tab=4")

    def test_switch_refreshes_menu_with_existing_device_level(self):
        current = 10
        def run(*args):
            if args[:2] == ("wpctl", "inspect"):
                return f"id {current}, type PipeWire:Interface:Node"
            if args[:2] == ("wpctl", "get-volume"):
                return "Volume: 0.25" if args[2] == "10" else "Volume: 0.72"
            return ""
        def switch(*args, **kwargs):
            nonlocal current
            self.assertEqual(args[0], ("wpctl", "set-default", "20"))
            current = 20
            return Mock(returncode=0)
        forms = []
        def subprocess_run(args, **kwargs):
            if args[0] == "wpctl":
                return switch(args, **kwargs)
            forms.append(args)
            if len(forms) == 1:
                return Mock(returncode=12, stdout="25|20: BT Headset|\n")
            return Mock(returncode=1, stdout="")
        with patch.object(self.audio.subprocess, "run", side_effect=subprocess_run):
            self.audio.show_menu(run, self.json_run, "volume", Mock())
        self.assertEqual(len(forms), 2)
        self.assertIn("25", forms[0])
        self.assertIn("72", forms[1])
        self.assertTrue(any("^20: BT Headset" in arg for arg in forms[1]))

    def test_capture_connection_not_hidden_by_default_mute(self):
        self.graph.append(self.node(50, 500, "record", "Recording",
                                    "Stream/Input/Audio", "running"))
        self.graph.append({"type": "PipeWire:Interface:Link", "info": {
            "output-node-id": 30, "input-node-id": 50, "state": "active"}})
        muted = self.integrations.microphone(self.run, self.json_run, True)
        self.assertIn("#E06C75", muted)
        self.assertIn("󰍭!", muted)
        self.assertIn("#E06C75", self.integrations.microphone(self.run, self.json_run, False))

    def test_unknown_capture_state(self):
        self.json_run.return_value = []
        self.json_run.side_effect = None
        self.assertIn("?", self.integrations.microphone(self.run, self.json_run, True))


if __name__ == "__main__":
    unittest.main()

"""Exercise the launcher against scripted Niri replies without touching a desktop."""

import json
import unittest
from unittest.mock import Mock

from desktop.noctalia.astral import niri


def workspace(uid, number, output, active=None, focused=False):
    return dict(id=uid, idx=number, name=None, output=output,
                active_window_id=active, is_focused=focused)


def window(uid, ws, title):
    return dict(id=uid, workspace_id=ws, app_id="foot", title=title)


class AstralPluginTests(unittest.TestCase):
    def setUp(self):
        # Both monitors have a workspace 2. Only one is focused.
        self.spaces = [
            workspace(41, 2, "HDMI-A-1", 9),
            workspace(83, 2, "eDP-1", 8, True),
            workspace(72, 1, "eDP-1"),
        ]
        self.windows = [window(8, 83, "Editor"), window(9, 41, "Server")]
        self.stream = Mock()

    def run_action(self, mode, selection, *replies):
        self.stream.readline.side_effect = [
            json.dumps({"Ok": reply}).encode() + b"\n"
            for reply in ({"Workspaces": self.spaces}, {"Windows": self.windows}, *replies)
        ]
        result = niri.run(self.stream, mode, selection)
        sent = [json.loads(call.args[0]) for call in self.stream.write.call_args_list]
        self.assertEqual(sent[:2], ["Workspaces", "Windows"])
        return result, sent[2:]

    def test_bring_uses_ids_then_focuses_only_the_moved_window(self):
        self.windows[1]["title"] = 'a "quoted" title $(echo hello)\nline two'
        row, = niri.choices("bring", self.spaces, self.windows)["rows"]
        self.assertIn("HDMI-A-1", row["subtitle"])
        self.assertEqual(row["title"], self.windows[1]["title"])
        result, calls = self.run_action("bring", row["id"], "Handled",
                                       {"Windows": [window(9, 83, "renamed")]}, "Handled")
        self.assertTrue(result["ok"])
        self.assertEqual(calls, [
            {"Action": {"MoveWindowToWorkspace": {
                "window_id": 9, "reference": {"Id": 83}, "focus": False,
            }}},
            "Windows",
            {"Action": {"FocusWindow": {"id": 9}}},
        ])

    def test_send_lists_local_destinations_first_and_leaves_focus(self):
        local, remote = niri.choices("send", self.spaces, self.windows)["rows"]
        self.assertIn("Empty", local["subtitle"])
        self.assertIn("Server", remote["subtitle"])
        self.assertEqual(remote["number"], "2")
        self.spaces[0]["idx"] = 3  # Still the same workspace after renumbering.
        result, calls = self.run_action("send", remote["id"], "Handled",
                                       {"Windows": [window(8, 41, "Editor")]})
        self.assertTrue(result["ok"])
        self.assertEqual(calls, [
            {"Action": {"MoveWindowToWorkspace": {
                "window_id": 8, "reference": {"Id": 41}, "focus": False,
            }}},
            "Windows",
        ])

    def test_changing_active_window_cancels_send(self):
        target = niri.choices("send", self.spaces, self.windows)["rows"][0]
        self.windows.append(window(10, 83, "New window"))
        self.spaces[1]["active_window_id"] = 10
        result, calls = self.run_action("send", target["id"])
        self.assertIn("error", result)
        self.assertEqual(calls, [])

    def test_workspace_recreated_with_same_number_cancels_send(self):
        target = niri.choices("send", self.spaces, self.windows)["rows"][0]
        self.spaces[2]["id"] = 102
        result, calls = self.run_action("send", target["id"])
        self.assertIn("error", result)
        self.assertEqual(calls, [])

    def test_closed_window_cancels_bring(self):
        row, = niri.choices("bring", self.spaces, self.windows)["rows"]
        self.windows.pop()
        result, calls = self.run_action("bring", row["id"])
        self.assertIn("error", result)
        self.assertEqual(calls, [])

    def test_ignored_move_does_not_jump_to_original_workspace(self):
        row, = niri.choices("bring", self.spaces, self.windows)["rows"]
        result, calls = self.run_action("bring", row["id"], "Handled", {"Windows": self.windows})
        self.assertIn("error", result)
        self.assertEqual(calls[-1], "Windows")

    def test_empty_workspace_can_receive_but_cannot_send(self):
        self.spaces[1]["active_window_id"] = None
        self.windows.pop(0)
        self.assertIn("error", niri.choices("send", self.spaces, self.windows))
        self.assertEqual(len(niri.choices("bring", self.spaces, self.windows)["rows"]), 1)

    def test_disconnected_outputs_and_unassigned_windows_are_excluded(self):
        self.spaces[0]["output"] = None
        self.windows.append(window(10, None, "Unassigned"))
        self.assertEqual(niri.choices("bring", self.spaces, self.windows)["rows"], [])
        self.spaces[1]["is_focused"] = False
        self.assertIn("error", niri.choices("bring", self.spaces, self.windows))

    def test_bar_focus_uses_global_id_for_same_number_on_another_screen(self):
        self.stream.readline.return_value = b'{"Ok":"Handled"}\n'
        self.assertTrue(niri.run(self.stream, "focus", "41")["ok"])
        self.assertEqual(json.loads(self.stream.write.call_args.args[0]), {
            "Action": {"FocusWorkspace": {"reference": {"Id": 41}}},
        })

    def test_column_action_is_cancelled_when_focus_has_changed(self):
        self.stream.readline.return_value = json.dumps({"Ok": {"Workspaces": self.spaces}}).encode()
        self.assertIn("error", niri.run(self.stream, "left", "9"))
        self.assertEqual([json.loads(call.args[0]) for call in self.stream.write.call_args_list], ["Workspaces"])

    def test_column_action_on_the_original_active_window(self):
        self.stream.readline.side_effect = [
            json.dumps({"Ok": {"Workspaces": self.spaces}}).encode(), b'{"Ok":"Handled"}\n',
        ]
        self.assertTrue(niri.run(self.stream, "maximize", "8")["ok"])
        self.assertEqual(json.loads(self.stream.write.call_args.args[0]), {
            "Action": {"MaximizeColumn": {}},
        })

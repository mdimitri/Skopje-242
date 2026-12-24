"""Regression tests for release changelog collection in src/updater.py."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import updater

OLD_SHA = "1" * 40
NEW_SHA = "2" * 40


def _changelog(current, active_groups, archive_groups=(("7.9", ("Стара ставка.",)),)):
    lines = ["## Тековно ажурирање", *current, "", "## Промени од верзијата 8.0 до тековната", ""]
    for heading, items in active_groups:
        lines.extend((f"### {heading}", *items, ""))
    lines.extend(("## Архива на големите изданија", ""))
    for heading, items in archive_groups:
        lines.extend((f"### {heading}", *items, ""))
    return "\n".join(lines) + "\n"


def _run(remote_text, base_text, ver="8.56"):
    def fake_raw(sha, rel):
        if rel == "src/version.txt":
            return ver
        if sha == NEW_SHA:
            return remote_text
        if sha == OLD_SHA:
            return base_text
        return ""

    with mock.patch.object(updater, "_raw", side_effect=fake_raw):
        return updater.release_info(NEW_SHA, OLD_SHA)


class ReleaseInfoTests(unittest.TestCase):
    def test_single_release_update(self):
        base = _changelog(["Ставка 1."], [("8.5", ["Ставка 1."])])
        remote = _changelog(["Ставка 2."], [("8.5", ["Ставка 2.", "Ставка 1."])])
        ver, notes, _ = _run(remote, base)
        self.assertEqual(ver, "8.56")
        self.assertEqual(notes, ["Ставка 2."])

    def test_multi_release_jump_collects_all_new_active_entries(self):
        base = _changelog(["Ставка 1."], [("8.5", ["Ставка 1."]), ("8.4", ["Ставка 0."])])
        remote = _changelog(
            ["Ставка 3."],
            [("8.5", ["Ставка 3.", "Ставка 2.", "Ставка 1."]), ("8.4", ["Ставка 0."])],
        )
        _, notes, _ = _run(remote, base)
        self.assertEqual(notes, ["Ставка 3.", "Ставка 2."])

    def test_build_bump_only_falls_back_to_current_entries(self):
        same = _changelog(["Ставка 2."], [("8.5", ["Ставка 2.", "Ставка 1."])])
        _, notes, _ = _run(same, same)
        self.assertEqual(notes, ["Ставка 2."])

    def test_archive_backfill_is_ignored(self):
        base = _changelog(
            ["Ставка 2."],
            [("8.5", ["Ставка 2.", "Ставка 1."])],
            archive_groups=(("7.9", ("Стара ставка.",)),),
        )
        remote = _changelog(
            ["Ставка 2."],
            [("8.5", ["Ставка 2.", "Ставка 1."])],
            archive_groups=(("7.9", ("Нова архивска ставка.", "Стара ставка.")),),
        )
        _, notes, _ = _run(remote, base)
        self.assertEqual(notes, ["Ставка 2."])

    def test_empty_current_and_no_new_active_entries_returns_empty_list(self):
        same = _changelog([], [("8.5", ["Ставка 1."])])
        _, notes, _ = _run(same, same)
        self.assertEqual(notes, [])

    def test_remote_unavailable_returns_none(self):
        base = _changelog(["Ставка 1."], [("8.5", ["Ставка 1."])])
        _, notes, _ = _run(None, base)
        self.assertIsNone(notes)

    def test_base_unavailable_falls_back_to_remote_current(self):
        remote = _changelog(["Ставка 2."], [("8.5", ["Ставка 2.", "Ставка 1."])])
        _, notes, _ = _run(remote, None)
        self.assertEqual(notes, ["Ставка 2."])


if __name__ == "__main__":
    unittest.main()

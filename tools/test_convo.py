"""Checks for story selection, language tiers and conversation navigation."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import convo
import convo_lines
from convo_wild import STORIES


class ConversationTests(unittest.TestCase):
    def test_story_coverage_and_levels(self):
        self.assertEqual(len(STORIES), 10)
        for style, stories in STORIES.items():
            self.assertEqual(len(stories), 10, style)
            self.assertEqual(len(set(stories)), 10, style)
            for i, story in enumerate(stories):
                self.assertEqual(len(story), 3)
                self.assertTrue(all(story))
                tid = f'wild_{style}_{i}'
                self.assertEqual(convo_lines.TREES[tid]['styles'], (style,))
                self.assertEqual(convo_lines.TREES[tid]['min_lang'], 0 if style == 'kid' else 1 + (i >= 5))

    def test_selection_respects_style_and_language(self):
        rng = random.Random(42)
        for style in STORIES:
            for lang in range(3):
                picks = {convo.pick(style, rng, lang) for _ in range(1000)}
                for tid in picks:
                    self.assertTrue(convo.allowed(tid, lang), (style, lang, tid))
                    if lang > 0 or style == 'kid':
                        self.assertIn(style, convo_lines.TREES[tid]['styles'])
                if style == 'kid':
                    self.assertFalse(any(convo_lines.TREES[t].get('min_lang', 0) > 0 for t in picks))
                if lang == 2:
                    self.assertTrue(all(f'wild_{style}_{i}' in picks for i in range(10)))

    def test_every_story_can_be_played_and_references_are_valid(self):
        for tid, tree in convo_lines.TREES.items():
            for name, (lines, choices) in {**tree['nodes'], **convo_lines.SHARED}.items():
                self.assertTrue(lines and all(lines), (tid, name))
                self.assertTrue(0 < len(choices) <= 4, (tid, name))
                for label, target, mood, money, level in choices:
                    self.assertTrue(label and (target == '!fight' or target in tree['nodes'] or target in convo_lines.SHARED), (tid, name, target))
                    self.assertIn(level, (0, 1, 2))
            c = convo.Convo(None, tid, random.Random(1))
            for step in range(2 if tid.startswith('wild_') else 1):
                self.assertIsNotNone(c.choose(0, 1000, 2), tid)
                line, _ = c.answer()
                self.assertTrue(line, tid)


if __name__ == '__main__':
    unittest.main()

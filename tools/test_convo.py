"""Checks for story selection, language tiers and conversation navigation."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import convo
import convo_lines
from convo_wild import BRANCHES, SCAMS, STORIES
from convo_routes import LEADS, ROUTES


class ConversationTests(unittest.TestCase):
    def test_hub_choices_stay_stable_and_respect_language(self):
        self.assertEqual(len(convo_lines.HUB_CHOICES), 64)
        self.assertEqual(sum(choice[4] == 0 for choice in convo_lines.HUB_CHOICES), 40)
        for tid in ('wild_old_0', 'wild_kid_0'):
            c = convo.Convo(None, tid, random.Random(5))
            seen = set()
            for _ in range(500):
                c._enter('g_hub')
                for lang in range(3):
                    rows = c.rows(0, lang)
                    self.assertEqual(len(rows), 5)
                    self.assertEqual(rows, c.rows(0, lang))
                    self.assertIn(c._visible(lang)[0][1], convo_lines.LONG_TOPICS)
                    for i, choice in enumerate(c._visible(lang)):
                        self.assertLessEqual(choice[4], 0 if tid == 'wild_kid_0' else lang)
                        self.assertEqual(c.choose(i, 0, lang), rows[i][0])
                        seen.add(choice[1])
                    self.assertEqual(c.choose(4, 0, lang), rows[4][0])
            expected = {choice[1] for choice in convo_lines.HUB_CHOICES
                        if choice[4] == 0 or tid == 'wild_old_0'}
            self.assertEqual(seen, expected)

    def test_long_topics_support_both_reply_paths_and_language_changes(self):
        for (lang, index), (label, intro, steps) in ROUTES.items():
            tid = f'g_topic_{lang}_{index}'
            for side in range(2):
                c = convo.Convo(None, 'wild_old_0', random.Random(9))
                c._enter('g_hub')
                choice = next(choice for choice in convo_lines.HUB_CHOICES if choice[1] == tid)
                c.choices.remove(choice)
                c.choices.insert(0, choice)
                self.assertEqual(c.choose(0, 0, lang), choice[0])
                if lang:
                    self.assertFalse(c.allowed(lang - 1))
                c.answer()
                c.choose(0, 0, lang)
                c.answer()
                self.assertEqual(c.choose(0, 0, lang), label)
                self.assertEqual(c.answer(), (intro, 0))
                for i, (question, reply) in enumerate(LEADS[lang, index]):
                    self.assertIsNotNone(c.choose(1 + i // 3, 0, lang))
                    c.answer()
                    self.assertEqual(c.choose(i % 3, 0, lang), question)
                    self.assertEqual(c.answer(), (reply, 0))
                    c.choose(1, 0, lang)
                    self.assertEqual(c.answer()[1], 0)
                    self.assertEqual(c.node, f'{tid}_route_return')
                c.choose(0, 0, lang)
                self.assertEqual(c.answer()[1], 0)
                self.assertEqual(c.node, f'{tid}_route_intro')
                for pair in steps:
                    player, npc = pair[side]
                    self.assertEqual(c.allowed(lang), True)
                    if lang:
                        self.assertFalse(c.allowed(lang - 1))
                    self.assertEqual(c.choose(side, 0, lang), player)
                    self.assertEqual(c.answer(), (npc, 0))
                c.choose(0, 0, lang)
                c.answer()
                self.assertEqual(c.node, 'g_hub')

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
                self.assertEqual(convo_lines.TREES[tid]['min_lang'], 0 if style == 'kid' or i < 2 else 1 if i < 5 else 2)

    def test_suggestions_branch_and_follow_the_story_tier(self):
        for style in STORIES:
            indices = [i for s, i in BRANCHES if s == style]
            self.assertGreaterEqual(len(indices), 5, style)
            if style != 'kid':
                self.assertTrue(any(i < 2 for i in indices), style)
                self.assertTrue(any(2 <= i < 5 for i in indices), style)
                self.assertTrue(any(i >= 5 for i in indices), style)
        for (style, i), (suggestion, reaction) in BRANCHES.items():
            tid = f'wild_{style}_{i}'
            tree = convo_lines.TREES[tid]
            lang = tree['min_lang']
            if lang:
                self.assertFalse(convo.allowed(tid, lang - 1))
            c = convo.Convo(None, tid, random.Random(1))
            self.assertIsNotNone(c.choose(0, 1000, lang))
            c.answer()
            labels = [label for label, _ in c.rows(1000, lang)]
            self.assertIn(suggestion, labels)
            self.assertEqual(c.choose(labels.index(suggestion), 1000, lang), suggestion)
            self.assertEqual(c.answer()[0], reaction)
            self.assertEqual(c.node, 'wild')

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

    def test_scams_pay_only_on_the_convincing_path(self):
        self.assertEqual({style for style, _ in SCAMS}, set(STORIES) - {'kid'})
        for (style, i), (pitch, hesitation, convincing, success, blunder, failure, payout) in SCAMS.items():
            self.assertIn((style, i), BRANCHES)
            self.assertGreater(payout, 0)
            tid = f'wild_{style}_{i}'
            lang = convo_lines.TREES[tid]['min_lang']
            if lang:
                self.assertFalse(convo.allowed(tid, lang - 1))
            for answer, expected, cash in ((convincing, success, payout), (blunder, failure, 0)):
                c = convo.Convo(None, tid, random.Random(1))
                for label in (None, BRANCHES[style, i][0], pitch):
                    idx = 0 if label is None else next(j for j, choice in enumerate(c._visible(lang)) if choice[0] == label)
                    self.assertIsNotNone(c.choose(idx, 0, lang))
                    line, amount = c.answer()
                    self.assertEqual(amount, 0)
                self.assertEqual(line, hesitation)
                idx = next(j for j, choice in enumerate(c._visible(lang)) if choice[0] == answer)
                self.assertEqual(c.choose(idx, 0, lang), answer)
                self.assertEqual(c.answer(), (expected, cash))
                self.assertIsNotNone(c.choose(0, 0, lang))
                self.assertEqual(c.answer()[1], 0)
                self.assertEqual(c.node, 'g_hub')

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

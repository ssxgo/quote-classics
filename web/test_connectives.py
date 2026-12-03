import unittest
from unittest.mock import patch

from connectives import ASSETS, rank_connectives


class ConnectivesTest(unittest.TestCase):
    def test_ranked_result_keeps_both_texts_verbatim(self):
        raw = '遇到难题该从哪里下手？'
        quote = '天下大事必作于细。'

        def score_candidates(candidates):
            return [-index / 10 for index, _ in enumerate(candidates)]

        with patch('connectives.masked_scores', side_effect=score_candidates):
            options = rank_connectives(raw, '《道德经》', quote)
        self.assertEqual(len(options), 3)
        self.assertEqual([option['score'] for option in options], [0, -.1, -.2])
        for option in options:
            self.assertEqual(option['text'], f'{raw}{option["phrase"]}：“{quote}”')
        self.assertIn('想一想', options[0]['phrase'])

    @unittest.skipUnless(all(path.is_file() for path in ASSETS), 'RoBERTa is not cached')
    def test_real_model_scores_connectives_and_changes_scores_with_context(self):
        quote = '天下大事必作于细。'
        first = rank_connectives('做大事要从小处着手。', '《道德经》', quote)
        second = rank_connectives('一个人想干出一番事业，需要先做好手上的小事。', '《道德经》', quote)
        self.assertEqual(len(first), 3)
        self.assertEqual(len(second), 3)
        for options in (first, second):
            scores = [option['score'] for option in options]
            self.assertEqual(scores, sorted(scores, reverse=True))
            self.assertTrue(all(score < 0 for score in scores))
        self.assertNotEqual([row['score'] for row in first], [row['score'] for row in second])
        question = rank_connectives('事情太多，我该从哪儿下手？', '《道德经》', quote)
        self.assertNotEqual(first[0]['phrase'], question[0]['phrase'])

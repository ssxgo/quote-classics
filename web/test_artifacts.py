import unittest
from collections import Counter
from unittest.mock import patch

from artifacts import ARTIFACTS, PUBLIC, STYLES, artifact_intent, search_artifacts


class ArtifactsTest(unittest.TestCase):
    def test_catalog_and_offline_images(self):
        self.assertEqual(len(ARTIFACTS), 48)
        self.assertEqual(Counter(item['category'] for item in ARTIFACTS),
                         {'陶瓷器': 16, '玉器': 16, '銅器': 16})
        self.assertEqual(len({item['accession'] for item in ARTIFACTS}), 48)
        self.assertTrue(all(item['description'] and item['evidence']
                            and item['source'].startswith('https://digitalarchive.npm.gov.tw/')
                            and item['image_source'].startswith('https://digitalarchive.npm.gov.tw/')
                            and (PUBLIC / item['image'].lstrip('/')).is_file() for item in ARTIFACTS))

    def test_query_intent_and_featured_rotation(self):
        self.assertEqual(artifact_intent('我想看一件好看的文物'), ('featured', ''))
        self.assertEqual(artifact_intent('给我推荐一件好看的文物'), ('featured', ''))
        self.assertEqual(artifact_intent('清雅一点'), ('style', '清雅'))
        self.assertEqual(artifact_intent('请给我推荐一件雅致的文物'), ('style', '雅致'))
        self.assertEqual(artifact_intent('好看的青瓷瓶'), ('search', '好看的青瓷瓶'))
        first = search_artifacts('', 0)
        second = search_artifacts('', first['next_page'])
        self.assertEqual(first['mode'], 'featured')
        self.assertEqual({hit['style'] for hit in first['results']}, set(STYLES))
        self.assertFalse({hit['id'] for hit in first['results']} & {hit['id'] for hit in second['results']})

    def test_style_and_exact_accession(self):
        result = search_artifacts('我想看偏華麗的文物')
        self.assertEqual(result['mode'], 'style')
        self.assertTrue(all(hit['style'] == '华丽' for hit in result['results']))
        front = search_artifacts('故玉002103N000000000')['results'][0]
        self.assertEqual(front['title'], '翠玉白菜')

    def test_ranked_descriptions_match_reference_objects(self):
        cases = [
            ('npm-34', '一件北宋的天青色浅盆，椭圆的，有四只像云的脚，釉面看不到裂纹'),
            ('npm-1267', '浅口圆盘，淡青里泛白，盘边一圈米黄色，盘底有五个烧造痕'),
            ('npm-33698', '白釉的碗外面画了一群小孩在庭院里嬉笑玩耍'),
            ('npm-26957', '我想找一只黄底花瓶，瓶上彩色花草之间飞着几只蝴蝶'),
            ('npm-3', '一塊一半綠一半白的玉，雕成蔬菜，頂上趴著兩隻小蟲'),
            ('npm-235', '史前祭祀用的厚重方柱形玉器，中间有圆孔，表面简单'),
            ('npm-24190', '一只卧着的鸭子叼着荷叶，翅膀上的羽毛是一刀刀刻出来的'),
            ('npm-50348', '玉雕，一匹站着的马背上趴了一只小猴'),
            ('npm-1438', '西周的铜鼎，两个宽耳三条腿，鼎里面密密刻了五百个字'),
            ('npm-2855', '古时候的香炉，炉盖像连绵的山，山上有仙人和异兽'),
            ('npm-3280', '圆鼓鼓的古代铜壶，上面镶红铜，分好几层排着凤鸟、龙和鹿'),
            ('npm-3506', '古代三足青铜酒杯，前面有长嘴，后面像尾巴，肚子像鸡蛋'),
        ]
        matched = 0
        for target, query in cases:
            with self.subTest(query=query):
                result = search_artifacts(query)
                self.assertEqual(result['mode'], 'search')
                hits = result['results']
                self.assertEqual(len(hits), 6)
                scores = [hit['similarity'] for hit in hits]
                self.assertEqual(scores, sorted(scores, reverse=True))
                matched += target in {hit['id'] for hit in hits[:3]}
        self.assertGreaterEqual(matched, 9)

    def test_model_failure_keeps_keyword_search_and_style_browsing(self):
        with patch('artifacts.read_vectors', side_effect=OSError('offline test')):
            with self.assertLogs('artifacts', level='WARNING'):
                literal = search_artifacts('翠玉白菜')
                styles = search_artifacts('古朴')
        self.assertEqual(literal['mode'], 'literal')
        self.assertIn('npm-3', {hit['id'] for hit in literal['results']})
        self.assertTrue(styles['results'])
        self.assertTrue(all(hit['style'] == '古朴' for hit in styles['results']))

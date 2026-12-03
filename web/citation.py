import re
from functools import lru_cache

from search_vectors import encode_passage


SPEECH = re.compile(r'“([^“”]+)”')
CONFUCIUS = re.compile(r'(?<![\u3400-\u9fff])(?:孔子|子)曰：\s*$')
SENTENCES = re.compile(r'[^。！？；]+[。！？]?')


def excerpts(work, original):
    if work == 'analects':
        blocks = (
            (match[1], bool(CONFUCIUS.search(original[:match.start()])))
            for match in SPEECH.finditer(original)
        )
    else:
        blocks = [(original, False)]
    for block, confucius in blocks:
        for sentence in SENTENCES.findall(block):
            quote = sentence.strip()
            if 5 <= len(quote.rstrip('。！？')) <= 60 and quote.count('‘') == quote.count('’'):
                yield quote, confucius


@lru_cache(maxsize=4096)
def quote_vector(quote):
    return encode_passage(quote)


def compose(raw, work, quote, confucius):
    separator = '' if raw.endswith(('。', '！', '？', '!', '?', '.', '…')) else '。'
    if confucius:
        introduction = '这让人想起孔子的一句话'
    elif work == 'analects':
        introduction = '这让人想起《论语》中的一句话'
    else:
        introduction = '这让人想起《道德经》中的一句话'
    ending = '' if quote.endswith(('。', '！', '？')) else '。'
    return f'{raw}{separator}{introduction}：“{quote}”{ending}'

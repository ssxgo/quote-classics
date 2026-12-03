"""Local semantic search and style browsing for the museum collection."""

import hashlib
import json
import logging
import os
import re
import tempfile
import unicodedata
from functools import cache

import numpy as np

from ranking import character_mapping
from search_vectors import DATA, DIMENSION, INDEX, MODEL, WEB, embed, encode_passage


PUBLIC = WEB / 'public'
CATALOG = DATA / 'artifacts.json'
VECTORS = INDEX.with_name('artifacts.npz')
STYLES = {
    '清雅': '清雅、素雅、淡雅、雅致、简洁、简约、温润、含蓄、素净',
    '华丽': '华丽、富丽、绚丽、繁复、色彩鲜艳、装饰丰富',
    '古朴': '古朴、质朴、朴素、厚重、庄重、沉稳、古拙',
    '灵动': '灵动、活泼、俏皮、生动、可爱、轻盈、有趣',
}
FILLER = r'(?:我)?(?:想|要|能不能|能否|可以|请)?(?:给我|帮我)?(?:看一看|看看|欣赏|看|推荐|找)?(?:给我|一下)?(?:一些|几个|几件|一件|一个|个|件)?'
LOOKS = r'(?:好看|漂亮|精美|精致|精选)(?:的(?:那种)?)?'
OBJECT = r'(?:文物|藏品|展品|古董|器物|东西)'
FEATURED = re.compile(rf'{FILLER}(?:{LOOKS})?(?:{OBJECT})?(?:吧|呢|吗)?')
STYLE_ONLY = re.compile(rf'{FILLER}(?:偏|比较|更)?([^的]+?)(?:一点|一些|点)?(?:的)?(?:{OBJECT})?(?:吧|呢|吗)?')
LOGGER = logging.getLogger(__name__)


@cache
def character_map():
    return str.maketrans(character_mapping())


def normalized(text):
    return unicodedata.normalize('NFKC', text).translate(character_map()).lower().strip()


def folded(text):
    return ''.join(char for char in normalized(text) if char.isalnum())


def artifact_intent(query):
    query = query.strip()
    compact = folded(query)
    if FEATURED.fullmatch(compact):
        return 'featured', ''
    match = STYLE_ONLY.fullmatch(compact)
    if match and any(match[1] in aliases.split('、') for aliases in STYLES.values()):
        return 'style', match[1]
    return 'search', query


def profile_for(label):
    return next(style for style, labels in STYLES.items() if label in labels.split('、'))


def search_text(item):
    return '。'.join((item['title'], item['category'], item['era'], item['evidence'], item['description']))


def style_text(item):
    return '。'.join((STYLES[item['style']], item['evidence']))


ARTIFACTS = json.loads(CATALOG.read_text(encoding='utf-8'))


def signature():
    metadata = MODEL.stat()
    profile = json.dumps(STYLES, ensure_ascii=False).encode('utf-8')
    version = f'artifacts-v1:{metadata.st_size}:{metadata.st_mtime_ns}'.encode()
    return hashlib.sha256(CATALOG.read_bytes() + profile + version).hexdigest()


@cache
def read_vectors(current_signature, _modified):
    with np.load(VECTORS, allow_pickle=False) as archive:
        if archive['signature'].item() != current_signature:
            raise ValueError('Artifact index is out of date')
        search, style = archive['search'], archive['style']
        for vectors in (search, style):
            if vectors.shape != (len(ARTIFACTS), DIMENSION) or not np.isfinite(vectors).all():
                raise ValueError('Invalid artifact vectors')
        return search, style


def build_index():
    current_signature = signature()
    try:
        read_vectors(current_signature, VECTORS.stat().st_mtime_ns)
        print('BGE artifact index is up to date.')
        return
    except (OSError, ValueError, KeyError, EOFError):
        pass
    search = np.stack([encode_passage(normalized(search_text(item))) for item in ARTIFACTS])
    style = np.stack([encode_passage(normalized(style_text(item))) for item in ARTIFACTS])
    VECTORS.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=VECTORS.parent, suffix='.npz', delete=False) as file:
        temporary = file.name
    try:
        np.savez(temporary, signature=current_signature, search=search, style=style)
        os.replace(temporary, VECTORS)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    print(f'BGE artifact index: {len(ARTIFACTS)} items')


def featured(page):
    groups = [[item for item in ARTIFACTS if item['style'] == style] for style in STYLES]
    pages = max(map(len, groups))
    selected = page % pages
    return {
        'mode': 'featured', 'next_page': (selected + 1) % pages,
        'results': [group[selected % len(group)] for group in groups if group],
    }


def search_artifacts(query, page=0):
    mode, prompt = artifact_intent(query)
    if mode == 'featured':
        return featured(page)

    profile = profile_for(prompt) if mode == 'style' else None
    candidates = [(index, item) for index, item in enumerate(ARTIFACTS) if not profile or item['style'] == profile]
    text = folded(prompt)
    exact = {index for index, item in candidates if text in (folded(item['title']), folded(item['accession']))}
    try:
        search, style = read_vectors(signature(), VECTORS.stat().st_mtime_ns)
        vectors = style if profile else search
        scores = np.clip(vectors @ embed(normalized(prompt)), -1, 1)
    except Exception:
        LOGGER.warning('Artifact search vectors unavailable', exc_info=True)
        results = [item for index, item in candidates if profile or text in folded(search_text(item)) or index in exact]
        return {'mode': 'literal', 'style': profile, 'results': results[:6]}

    ranked = sorted(candidates, key=lambda pair: (pair[0] not in exact, -scores[pair[0]], pair[1]['id']))
    results = [
        {**item, 'similarity': float(scores[index]), 'exact': index in exact}
        for index, item in ranked[:6]
    ]
    return {'mode': mode, 'style': profile, 'results': results}


if __name__ == '__main__':
    build_index()

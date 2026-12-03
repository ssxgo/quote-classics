"""Score only the connective between a fixed utterance and a fixed citation."""

import hashlib
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from http.client import HTTPException
from pathlib import Path
from threading import Lock
from urllib.request import Request, urlopen

import numpy as np
import onnxruntime
from tokenizers import Tokenizer

from search_vectors import INDEX


MODEL_NAME = 'Chinese RoBERTa-wwm-ext (INT8)'
MODEL_PATH = ('/onnx-community/chinese-roberta-wwm-ext-ONNX/'
              'resolve/73482df8efce718393544578cf4a6ce1b30fdf89/')
MODEL_HOSTS = ('https://huggingface.co', 'https://hf-mirror.com')
CACHE = INDEX.parent / 'connector-roberta'
FILES = {
    'tokenizer.json': (439124, '7dfbf1966ebf99d471c3796e9b457329d2b2182b817e144f1e904b957745c839'),
    'onnx/model_int8.onnx': (103551774, '231bfd71483eaa0485aa8142f086f6d5bd1fe53a7e36395d05d88893a1b9642a'),
}
ASSETS = tuple(CACHE / Path(name).name for name in FILES)
LOAD_LOCK = Lock()
CHUNK_SIZE = 1024 * 1024
QUESTION = re.compile(r'(?:[？?]|(?:怎么办|怎么做|如何是好|从哪里下手|从哪儿下手|吗)[。.!！]?)$')
QUESTIONS = (
    '不妨借{source}的一句话想一想',
    '这个问题，可以从{source}的一句话说起',
    '不妨先看看{source}怎么说',
    '对这个问题，{source}的一句话可供参考',
    '或许{source}的一句话能提供些思路',
    '可以从{source}的话里找一点启发',
)
STATEMENTS = (
    '这和{source}的一句话颇有相通之处',
    '说起这件事，可以借用{source}的一句话',
    '从这个角度看，{source}的一句话值得一读',
    '这也让人想起{source}的话',
    '说到这里，不妨读读{source}的一句话',
    '关于这一点，{source}有一句话',
)


def checksum(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def download_chunk(remote, total, bounds=None):
    headers = {}
    size = total
    if bounds:
        start, end = bounds
        size = end - start + 1
        headers['Range'] = f'bytes={start}-{end}'
    expected_range = f'bytes {start}-{end}/{total}' if bounds else None
    urls = [host + MODEL_PATH + remote for host in MODEL_HOSTS]
    if bounds:
        urls.insert(1, f'{urls[0]}?range={start}')
    for url in urls:
        try:
            with urlopen(Request(url, headers=headers), timeout=24) as response:
                if bounds and response.headers.get('Content-Range') != expected_range:
                    raise OSError('Unexpected download range')
                chunk = response.read(size + 1)
                if len(chunk) != size:
                    raise OSError('Incomplete model download')
                return chunk
        except (OSError, HTTPException) as error:
            failure = error
    raise OSError(f'Could not download {remote} ({bounds or "whole file"})') from failure


def download_asset(remote, size, expected, path):
    with tempfile.NamedTemporaryFile(dir=CACHE, suffix='.download', delete=False) as file:
        temporary = Path(file.name)
        try:
            if size <= CHUNK_SIZE:
                file.write(download_chunk(remote, size))
            else:
                ranges = [(start, min(start + CHUNK_SIZE, size) - 1) for start in range(0, size, CHUNK_SIZE)]
                with ThreadPoolExecutor(max_workers=12) as pool:
                    try:
                        for chunk in pool.map(lambda bounds: download_chunk(remote, size, bounds), ranges):
                            file.write(chunk)
                    except OSError:
                        pool.shutdown(cancel_futures=True)
                        raise
            file.close()
            if checksum(temporary) != expected:
                raise ValueError(f'Invalid SHA-256 for {remote}')
            temporary.replace(path)
        finally:
            file.close()
            temporary.unlink(missing_ok=True)


def prepare_assets():
    CACHE.mkdir(parents=True, exist_ok=True)
    for (remote, (size, expected)), path in zip(FILES.items(), ASSETS, strict=True):
        if not path.is_file() or checksum(path) != expected:
            download_asset(remote, size, expected, path)


@cache
def load_model():
    prepare_assets()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = onnxruntime.InferenceSession(str(ASSETS[1]), options, providers=['CPUExecutionProvider'])
    return Tokenizer.from_file(str(ASSETS[0])), session


def masked_scores(candidates):
    with LOAD_LOCK:
        tokenizer, session = load_model()
    mask = tokenizer.token_to_id('[MASK]')
    scores = []
    for text, spans in candidates:
        encoded = tokenizer.encode(text)
        positions = [
            index for index, (start, end) in enumerate(encoded.offsets)
            if end > start and any(start >= left and end <= right for left, right in spans)
        ]
        if not positions:
            raise ValueError('No connective tokens to score')
        log_probabilities = []
        tokens = np.asarray(encoded.ids, dtype=np.int64)
        for start in range(0, len(positions), 4):
            batch = positions[start:start + 4]
            rows = np.arange(len(batch))
            masked = np.tile(tokens, (len(batch), 1))
            masked[rows, batch] = mask
            inputs = {
                'input_ids': masked,
                'attention_mask': np.tile(encoded.attention_mask, (len(batch), 1)).astype(np.int64),
                'token_type_ids': np.tile(encoded.type_ids, (len(batch), 1)).astype(np.int64),
            }
            logits = session.run(['logits'], inputs)[0][rows, batch].astype(np.float64)
            log_probabilities.extend(logits[rows, tokens[batch]] - np.logaddexp.reduce(logits, axis=1))
        scores.append(float(np.mean(log_probabilities)))
    if not np.isfinite(scores).all():
        raise ValueError('Invalid connective scores')
    return scores


def rank_connectives(raw, source, quote):
    opening = raw if raw.endswith(('。', '！', '？', '!', '?', '.', '…')) else raw + '。'
    ending = '' if quote.endswith(('。', '！', '？')) else '。'
    templates = QUESTIONS if QUESTION.search(raw) else STATEMENTS
    options, inputs = [], []
    for template in templates:
        left, right = template.split('{source}')
        phrase = left + source + right
        text = f'{opening}{phrase}：“{quote}”{ending}'
        start = len(opening)
        source_start = start + len(left)
        source_end = source_start + len(source)
        spans = ((start, source_start), (source_end, start + len(phrase)))
        options.append({'phrase': phrase, 'text': text})
        inputs.append((text, spans))
    for option, score in zip(options, masked_scores(inputs), strict=True):
        option['score'] = score
    return sorted(options, key=lambda option: -option['score'])[:3]


if __name__ == '__main__':
    prepare_assets()
    print(f'{MODEL_NAME} is ready.')

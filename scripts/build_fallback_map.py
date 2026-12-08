#!/usr/bin/env python3
"""自前配信カードのフォールバック画像URL対応表を生成する。

生成器（generate_site.mjs）は、リポジトリに .b64 が無い自前配信
カードを、この対応表のリモートURLで代替表示する。候補の作り方と
優先順は collect.py の selfhost と同一（公式サイト → PRICE BASE）
で、各候補は HEAD で実在確認（200）したものだけを採用する。

出力: data/fallback_images.json（{cards.code: URL}）
使い方: python3 scripts/build_fallback_map.py [raw_pricebase.html]
"""
import concurrent.futures
import json
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import collect  # noqa: E402

OUT_PATH = os.path.join(BASE, "data", "fallback_images.json")

_status_cache = {}
_cache_lock = __import__("threading").Lock()


def url_ok(url):
    """HEAD で 200 を確認する。接続失敗（None）は1回だけ再試行し、
    それでも不明なら不採用（安全側）とする。結果はキャッシュする。"""
    with _cache_lock:
        if url in _status_cache:
            return _status_cache[url]
    st = collect._url_status(url)
    if st is None:
        st = collect._url_status(url)
    ok = st == 200
    with _cache_lock:
        _status_cache[url] = ok
    return ok


def resolve(row, pb_index):
    code, card_code = row
    key = card_code or code
    cands = [(u, "official") for u in collect.official_image_candidates(key)]
    pb_url = pb_index.get(key)
    if pb_url:
        cands.append((pb_url, "pb"))
        full = collect.pb_full_image_url(pb_url)
        if full != pb_url:
            cands.append((full, "pb"))
    seen = set()
    for url, src in cands:
        if not url or url in seen:
            continue
        seen.add(url)
        if url_ok(url):
            return code, url, src
    return code, None, None


def main():
    raw_path = (sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        BASE, "data", "raw", "2026-12-08", "pricebase.html"))
    with open(raw_path, encoding="utf-8") as f:
        pb_index = collect.pb_image_index(f.read())
    print("pb index: %d entries" % len(pb_index))

    conn = sqlite3.connect(os.path.join(BASE, "data", "kansoku.db"))
    rows = conn.execute(
        "SELECT code, card_code FROM cards"
        " WHERE image_url LIKE '/assets/%' ORDER BY code").fetchall()
    print("selfhost cards: %d" % len(rows))

    result = {}
    stats = {"official": 0, "pb": 0, "unresolved": 0}
    unresolved = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for code, url, src in ex.map(lambda r: resolve(r, pb_index), rows):
            if url:
                result[code] = url
                stats[src] += 1
            else:
                stats["unresolved"] += 1
                unresolved.append(code)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("wrote %s: %d entries (official=%d, pb=%d, unresolved=%d)"
          % (OUT_PATH, len(result), stats["official"], stats["pb"],
             stats["unresolved"]))
    if unresolved:
        print("unresolved: %s" % ", ".join(unresolved))
    return 0


if __name__ == "__main__":
    sys.exit(main())

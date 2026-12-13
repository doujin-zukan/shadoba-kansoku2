#!/usr/bin/env python3
"""シャドバ（Shadowverse EVOLVE）買取＆相場観測所 収集器。

データ源:
  - pricebase: PRICE BASE シャドウバースエボルヴ買取目安表
    (1ページ) を直接取得。金額が明示された行の価格を記録する
    （「買取中！」のみの行は価格なし。ただしカードマスターには
    型番・名前・画像を載せる）。
    型番は meta（"UR BP12-U05"）から取る。最新弾（CP05/BP22）は
    meta が無く、タイトル末尾の（SSP）等がレアリティで、型番は
    画像ファイル名（bp22-ssp01 / pb-cp05-ssp02a-<hash>）から取る。
    「高額カード」セクションは他セクションとの重複掲載のため
    最後に処理し、パックセクションを正とする。
  - clabo: カードラボ販売 (c-labo-online.jp) のシャドウバース
    エボルヴ各パックカテゴリ一覧 (num=120, 全ページ) を直接取得。
    商品名形式は「【SV】名前【レアリティ】型番」。取得は素のUA
    "Mozilla/5.0"・ページ間隔7秒（ラブカで実証済みの条件）。
    カードラボ買取 (c-labo-kaitori.jp) は SVE の取扱が無い
    （2026-12-08 実測: ジャンルナビに無く、バナーはコメント
    アウト）ため、実買取価格ソースは存在しない。買取表示は
    PRICE BASE の買取目安のみになる。
  - furima: Yahoo!フリマ (paypayfleamarket.yahoo.co.jp) の出品中
    価格の統計（平均・中央値・出品数）。対象は現在価格
    ¥10,000 以上のカード（ラブカと同ルール）。フリマの出品
    タイトルには型番がほぼ載らないため、クエリは
    「カード名（〔〕除去）＋レアリティ」とし、タイトル内の
    名前・レアリティ一致で絞り込む。他ゲーム（ヴァイス等）の
    混入はタイトル内のマーカーで除外する。

同定キー (cards.code): 型番そのもの（例 BP22-SSP01 /
CP05-SSP02A）。PB 全行で型番の衝突（同一型番・別カード）が
無いことを 2026-12-08 に実測確認済み。
series は型番プレフィックス（BP22 / CP05 等）、series_name は
弾名（PACK_NAMES、無ければカテゴリ名/セクション名）。

価格記録は「変化した日だけ記録」方式。同一 (code, source) で
(price, stock) が前回記録と同一なら新規行を作らない。
furima_stats も (mean, median, count) が同一なら記録しない。
カードラボは在庫0にダミー価格を付けるため、在庫0のときは
価格なし（None）として「販売なし」への状態変化を記録する
（値ではなく在庫で判定。ラブカと同ルール）。

カード画像は selfhost ステップで公式サイト
(shadowverse-evolve.com) のカード画像を第一候補に自前配信へ
切り替える（assets/card-img/<slug>.jpg.b64）。公式に無い
カードは PRICE BASE 画像で補完する。image_url が '/assets/%'
のものは store_master の COALESCE により収集側では絶対に
上書きされない。
"""
import argparse
import binascii
import datetime
import html as html_mod
import os
import re
import sqlite3
import statistics
import sys
import time
import unicodedata
import urllib.request
import urllib.error
import urllib.parse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE, "data", "kansoku.db")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

PRICEBASE_URL = "https://price-base.com/useful/shadowverse-kaitorilist"
CLABO_PAGE155 = "https://www.c-labo-online.jp/page/155"
CLABO_LIST_BASE = "https://www.c-labo-online.jp/product-list/%d/0/normal"
FURIMA_SEARCH = "https://paypayfleamarket.yahoo.co.jp/search/"
OFFICIAL_IMG_BASE = ("https://shadowverse-evolve.com/wordpress/"
                     "wp-content/images/cardlist")

# フリマ検索のリクエスト間隔（秒）と 429 バックオフ（ラブカと同値）
FURIMA_INTERVAL = 6.0
FURIMA_BACKOFFS = (60, 180, 420)
# フリマ対象の下限（現在価格）
FURIMA_MIN_PRICE = 10000

# 弾コード → 弾名（series_name の正データ）
PACK_NAMES = {
    "BP01": "創世の夜明け",
    "BP02": "黒銀のバハムート",
    "BP03": "FLAME OF LAEVATEINN / フレイム・オブ・レーヴァテイン",
    "BP04": "天星神話",
    "BP05": "永劫なる絶傑",
    "BP06": "絶対なる覇者",
    "BP07": "森羅鋼鉄",
    "BP08": "次元混沌",
    "BP09": "光影の二重奏",
    "BP10": "Gods of the Arcana",
    "BP11": "宿命の弾丸",
    "BP12": "黒鉄の侵略者",
    "BP13": "暗黒降誕",
    "BP14": "夢幻の饗宴",
    "BP15": "絶傑の試練",
    "BP16": "新たなる創世",
    "BP17": "Convergent Destinies/コンヴァージェント・ディスティニー",
    "BP18": "新約都市・透京",
    "BP19": "天魔八虐",
    "BP20": "絶傑を継ぐ者",
    "BP21": "Academy Royale/アカデミー・ロワイヤル",
    "BP22": "Over the Calamity/オーバー・ザ・カラミティ",
    "CP01": "ウマ娘 プリティーダービー",
    "CP02": "アイドルマスター シンデレラガールズ",
    "CP03": "カードファイト!! ヴァンガード",
    "CP05": "グランブルーファンタジー",
    "ECP01": "ウマ娘 プリティーダービー（EXコラボ）",
    "ECP02": "アイドルマスター シンデレラガールズ（EXコラボ）",
    "SP01": "シーサイド・メモリーズ",
    "PR": "プロモーションカード",
}
# カードラボの SVE カテゴリ（page/155 から動的抽出できない場合の
# フォールバック。2026-12-08 実測の31カテゴリ＋PR/グッズ）
CLABO_FALLBACK_CATS = [
    2326, 2350, 2432, 2470, 2471, 2531, 2580, 2627, 2669, 2703,
    2704, 2709, 2736, 2769, 2821, 2859, 2873, 2907, 2939, 2965,
    3002, 3039, 3128, 3162, 3192, 3233, 3291, 3333, 3390, 3456,
    3521, 2345,
]

CODE_RE = re.compile(r"^[A-Z]+\d+-[A-Z]*\d+[A-Z]?$")
CLABO_EXCLUDE = ("プレイ用特価品",)


def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "ja,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="ignore")


def fetch_curl(url):
    """curl経由の取得。カードラボは素のUA "Mozilla/5.0" のみ・
    追加ヘッダなし・ページ間隔7秒で全ページ200を確認済み
    (2026-12-05 ラブカ)。Chrome完全UAや urllib は403。"""
    import subprocess
    proc = subprocess.run(
        ["curl", "-s", "--max-time", "60",
         "-A", "Mozilla/5.0",
         "-w", "\n%{http_code}", url],
        capture_output=True, text=True)
    body, _, code = proc.stdout.rpartition("\n")
    code = int(code) if code.strip().isdigit() else 0
    if code != 200:
        raise urllib.error.HTTPError(url, code or 0,
                                     "curl http_code=%d" % code,
                                     None, None)
    return body


def norm(s):
    return unicodedata.normalize("NFKC", s or "").strip()


def pack_of(code):
    return code.split("-")[0] if code and "-" in code else (code or "")


def pack_name(code, fallback=""):
    return PACK_NAMES.get(pack_of(code), fallback or pack_of(code))


# ---------- PRICE BASE ----------
def pb_full_image_url(url):
    """PRICE BASE 画像URLのサムネイル接尾辞（-215x300 等）を外し、
    原寸URLを返す（他観測所と同方式）。"""
    if not url:
        return url
    return re.sub(r"-\d+x\d+(?=\.[a-z]+$)", "", url)


# プレースホルダ画像の判定（PDCA 2026-12-09、アイカツ観測所から
# の横展開）。PRICE BASE は画像未掲載カードに coming-soon.jpg を
# 差し込む。このURLは HTTP 200 で返るため、保存すると「画像あり」
# と誤判定されプレースホルダのまま表示される。収集時点で弾く。
PLACEHOLDER_IMAGE_MARKERS = ("coming-soon", "coming_soon", "noimage",
                             "no-image", "no_image", "placeholder")


def is_placeholder_image(url):
    if not url:
        return False
    u = url.lower()
    return any(m in u for m in PLACEHOLDER_IMAGE_MARKERS)


def code_from_img(url):
    """PB の画像ファイル名から型番を取り出す。

    例: bp22-ssp01-215x300.png → BP22-SSP01
        pb-cp05-ssp02a-64233c773a01.png → CP05-SSP02A
        96525-BP15_SP02-215x300.png → BP15-SP02
        bp22-sl01-1-215x300.png → BP22-SL01（末尾の -1 は
        アップロード重複サフィックス）
    """
    if not url:
        return None
    fn = url.rsplit("/", 1)[-1]
    fn = re.sub(r"-\d+x\d+(?=\.[a-z]+$)", "", fn)
    fn = re.sub(r"\.[a-z]+$", "", fn)
    parts = fn.split("-")
    while parts and (parts[0].isdigit() or parts[0].lower() == "pb"):
        parts = parts[1:]
    if not parts:
        return None
    if len(parts) > 1 and re.fullmatch(r"[0-9a-f]{10,}", parts[-1]):
        parts = parts[:-1]
    s = "-".join(parts).replace("_", "-").upper()
    if CODE_RE.match(s):
        return s
    # 末尾の1桁数字（重複アップロードの連番）を落として再試行
    if len(parts) > 2 and re.fullmatch(r"\d", parts[-1]):
        s2 = "-".join(parts[:-1]).replace("_", "-").upper()
        if CODE_RE.match(s2):
            return s2
    return None


def rarity_from_code(code):
    """型番のレアリティセグメント（BP22-SSP01 → SSP、
    CP05-107 → None、BP22-117 → None）"""
    if not code or "-" not in code:
        return None
    seg = code.split("-", 1)[1]
    m = re.match(r"^([A-Z]+)\d", seg)
    return m.group(1) if m else None


def parse_pricebase(page_html):
    """全セクションを走査し、行リストを返す（高額カードは最後）。

    各行: {pack(section表示名), card_code, rarity, name,
    price（金額明示が無ければ None）, image_url}
    """
    raw = {}
    order = []
    sections = re.split(
        r'<div[^>]*class="pack-section"[^>]*data-pack="([^"]*)"[^>]*>',
        page_html)
    for i in range(1, len(sections) - 1, 2):
        name = html_mod.unescape(sections[i]).strip()
        raw[name] = sections[i + 1]
        order.append(name)
    sec_order = [s for s in order if s != "高額カード"]
    if "高額カード" in raw:
        sec_order.append("高額カード")
    rows = []
    for sec_name in sec_order:
        body = raw[sec_name]
        for li in re.findall(r"<li>(.*?)</li>", body, re.S):
            title_m = re.search(
                r'class="price-list-title"[^>]*>(.*?)</p>', li, re.S)
            if not title_m:
                continue
            title = html_mod.unescape(
                re.sub(r"<[^>]+>", "", title_m.group(1))).strip()
            meta_m = re.search(
                r'class="price-list-meta"[^>]*>(.*?)</p>', li, re.S)
            price_m = re.search(
                r'class="price-list-price"[^>]*>(.*?)</p>', li, re.S)
            img_m = re.search(r'<img[^>]*src="([^"]+)"', li)
            img_url = pb_full_image_url(
                html_mod.unescape(img_m.group(1))) if img_m else None
            if is_placeholder_image(img_url):
                img_url = None
            code = rarity = None
            if meta_m:
                meta = html_mod.unescape(
                    re.sub(r"<[^>]+>", "", meta_m.group(1))).strip()
                parts = meta.split()
                if len(parts) >= 2 and CODE_RE.match(parts[-1].upper()):
                    rarity, code = parts[0], parts[-1].upper()
            name = title
            rm = re.search(r"（([A-Za-z][A-Za-z()]*)）\s*$", title)
            if code is None:
                if rm:
                    rarity = rm.group(1)
                code = code_from_img(img_url)
            if rm and rarity and rm.group(1) == rarity:
                name = title[:rm.start()].strip()
            if code is None:
                continue  # 型番が取れない行は対象外
            if not rarity:
                rarity = rarity_from_code(code)
            price = None
            if price_m:
                ptxt = re.sub(r"<[^>]+>", "", price_m.group(1))
                pm = re.search(r"[\d,]+", ptxt)
                if pm:
                    price = int(pm.group(0).replace(",", ""))
            rows.append({
                "pack": sec_name, "card_code": code,
                "rarity": rarity, "name": name, "price": price,
                "image_url": img_url,
            })
    return rows


# ---------- カードラボ販売 ----------
SOLD_OUT_HEX = "534f4c44204f5554"  # "SOLD OUT" を hex 化したもの
_image_exists_cache = {}


def _image_url_exists(url):
    if url in _image_exists_cache:
        return _image_exists_cache[url]
    import subprocess
    proc = subprocess.run(
        ["curl", "-sI", "-o", os.devnull, "--max-time", "30",
         "-A", "Mozilla/5.0", "-w", "%{http_code}", url],
        capture_output=True, text=True)
    ok = proc.stdout.strip() == "200"
    _image_exists_cache[url] = ok
    return ok


def decoded_image_name(url):
    """カードラボ系URLの hex 部先頭要素（実ファイル名）を返す。"""
    if not url:
        return None
    m = re.search(r"/_/([0-9a-f]+)\.jpg", url)
    if not m:
        return None
    try:
        raw = binascii.unhexlify(m.group(1)).decode("utf-8", "replace")
    except Exception:
        return None
    return raw.split("\x00")[0]


def is_generic_image_url(url):
    """裏面汎用画像・NO IMAGE プレースホルダのURLなら True
    （ファイル名が空＝NO IMAGE。ラブカの実画像監査で確定した
    パターンのうち SVE でも共通のもの）。"""
    name = decoded_image_name(url)
    if name is None:
        return False
    return name == ""


def normalize_image_url(url):
    """売り切れ商品の画像URLから SOLD OUT スタンプ指定を取り除く
    （ラブカで実証済みの方式。除去後の実在確認が取れたときだけ
    除去する）。"""
    if not url or SOLD_OUT_HEX not in url:
        return url
    stripped = url.replace(SOLD_OUT_HEX, "")
    if _image_url_exists(stripped):
        return stripped
    print("WARNING: stripped image URL not found, keep stamped: %s"
          % stripped, file=sys.stderr)
    return url


def upgraded_image_url(url):
    """一覧サムネイル（/_/ の 160px バリアント）の大きい版URLを
    返す（ラブカで実証済みの方式）。"""
    if not url or "/_/" not in url:
        return None
    name = decoded_image_name(url)
    if not name:
        return None
    direct = "https://www.c-labo-online.jp/data/c-labo/" + name
    if _image_url_exists(direct):
        return direct
    raw = "%s\x00600\x00\x00t\x00fit_height" % name
    big = ("https://www.c-labo-online.jp/data/c-labo/_/"
           + binascii.hexlify(raw.encode()).decode() + ".jpg")
    if _image_url_exists(big):
        return big
    return None


IMG_RE = re.compile(r'class="global_photo[^"]*"[^>]*data-src="([^"]+)"')
CLABO_ROW_RE = re.compile(
    r"【SV】(.+?)【([^】]+)】\s*([A-Za-z0-9Ⓢ\-]+)\s+"
    r"([\d,]+)円\s*\(税込\)\s*(在庫数(\d+)枚?|在庫なし)")


def parse_clabo_html(page_html):
    """商品ブロック単位でパースし、行リストを返す。

    各行: {card_code, name, rarity, price（在庫0は None）, stock,
    image_url}
    """
    rows = []
    for block in re.split(r'<li class="list_item_cell', page_html)[1:]:
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", block,
                      flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = html_mod.unescape(text)
        text = re.sub(r"\s+", " ", text).strip()
        text = text.replace(" 円", "円")
        if "【SV】" not in text:
            continue
        m = CLABO_ROW_RE.search(text)
        if not m:
            continue
        name, rarity_label, raw_code, price_s, _st, stock_s = m.groups()
        name = name.strip()
        if any(k in name for k in CLABO_EXCLUDE):
            continue
        code = raw_code.upper()
        if not CODE_RE.match(code):
            continue
        stock = int(stock_s) if stock_s else 0
        price = int(price_s.replace(",", ""))
        # 在庫0は販売価格として収集しない（ダミー価格対策。
        # 値ではなく在庫で判定する）
        if stock == 0:
            price = None
        img = None
        im = IMG_RE.search(block)
        if im:
            cand = normalize_image_url(html_mod.unescape(im.group(1)))
            img = None if is_generic_image_url(cand) else cand
        rows.append({
            "card_code": code, "name": name,
            "rarity": rarity_label.strip(), "price": price,
            "stock": stock, "image_url": img,
        })
    return rows


class ClaboBlocked(Exception):
    def __init__(self, page, code, rows):
        super().__init__("HTTP %d at page %d" % (code, page))
        self.page = page
        self.code = code
        self.rows = rows


def iter_list_pages(url_base, raw_dir, page_key):
    """一覧の全ページを (ページ番号, HTML) で順に yield する
    （ラブカの実証済み方式：ページャの最大値を上限とし、
    巻き戻し/同一内容で停止）。"""
    os.makedirs(raw_dir, exist_ok=True)
    try:
        first = fetch_curl(url_base + "?num=120&page=1")
    except urllib.error.HTTPError as e:
        raise ClaboBlocked(1, e.code, [])
    with open(os.path.join(raw_dir, "page-01.html"), "w",
              encoding="utf-8") as f:
        f.write(first)
    yield 1, first
    page_nums = [int(x) for x in
                 re.findall(r'href="[^"]*[?&;]page=(\d+)', first)]
    max_page = max(page_nums) if page_nums else None
    first_key = page_key(first)
    p = 2
    while p <= 80:
        if max_page is not None and p > max_page:
            break
        time.sleep(7)  # 実証済みの間隔。詰めると403になる
        try:
            page_html = fetch_curl(url_base + "?num=120&page=" + str(p))
        except urllib.error.HTTPError as e:
            raise ClaboBlocked(p, e.code, [])
        if page_html == first:
            break
        if first_key is not None and page_key(page_html) == first_key:
            break
        if not parse_clabo_html(page_html):
            break
        with open(os.path.join(raw_dir, "page-%02d.html" % p), "w",
                  encoding="utf-8") as f:
            f.write(page_html)
        yield p, page_html
        p += 1


def clabo_categories():
    """page/155 から SVE カテゴリ (id, 表示名) を動的抽出する。
    失敗したらフォールバック一覧を使う。"""
    try:
        h = fetch_curl(CLABO_PAGE155)
    except Exception as e:
        print("clabo: page/155 fetch failed (%s), use fallback" % e,
              file=sys.stderr)
        return [(cid, "") for cid in CLABO_FALLBACK_CATS]
    cats = {}
    for m in re.finditer(
            r'href="https://www\.c-labo-online\.jp/product-list/(\d+)'
            r'[^"]*"[^>]*>([^<]{1,80})</a>', h):
        cid, name = int(m.group(1)), m.group(2).strip()
        if not name:
            continue
        if re.search(r"\[(BP|CP|ECP|SP|SD|ETD)\d+", name) \
                or "プロモーションカード" in name:
            cats[cid] = name
    if len(cats) < 20:
        print("clabo: dynamic categories too few (%d), use fallback"
              % len(cats), file=sys.stderr)
        return [(cid, "") for cid in CLABO_FALLBACK_CATS]
    return sorted(cats.items())


def collect_clabo(today):
    """全カテゴリを巡回し、行リストを返す（同一型番は先勝ち）。"""
    cats = clabo_categories()
    print("clabo: %d categories" % len(cats), flush=True)
    all_rows = {}
    total_pages = 0
    for cid, cname in cats:
        raw_dir = os.path.join(BASE, "data", "raw", "clabo", today,
                               str(cid))
        url_base = CLABO_LIST_BASE % cid
        rows = []
        try:
            for p, page_html in iter_list_pages(
                    url_base, raw_dir,
                    page_key=lambda h: (parse_clabo_html(h) or
                                        [{}])[0].get("card_code")):
                rows += parse_clabo_html(page_html)
                total_pages = p
        except ClaboBlocked as e:
            print("clabo: cat %d BLOCKED at page %d (HTTP %d), "
                  "keep %d rows" % (cid, e.page, e.code, len(rows)),
                  file=sys.stderr, flush=True)
            if e.code in (403, 429):
                raise
        new = 0
        for r in rows:
            if r["card_code"] not in all_rows:
                all_rows[r["card_code"]] = r
                new += 1
        print("clabo: cat %d (%s) rows=%d new=%d cum=%d"
              % (cid, cname, len(rows), new, len(all_rows)),
              flush=True)
        time.sleep(7)
    return list(all_rows.values()), total_pages


# ---------- キー解決（2源の和集合マスタ） ----------
def resolve_master(clabo_rows, pb_rows):
    """販売・買取2源の行からマスタを返す。

    戻り値: {code: card_dict}, {code: {"clabo": (price, stock),
    "pricebase": price}}
    カードラボを先に処理し（名前の (EVOLVE) 表記など販売側の
    正式名称を優先）、PRICE BASE は未収録カードの追加と
    画像・レアリティの補完に使う。
    """
    cards = {}
    prices = {}
    for r in clabo_rows:
        code = r["card_code"]
        if code not in cards:
            cards[code] = {
                "code": code, "name": r["name"],
                "rarity": r.get("rarity"),
                "series": pack_of(code),
                "series_name": pack_name(code),
                "card_code": code, "part": None, "parallel": 0,
                "variant": "", "image_url": r.get("image_url"),
            }
            prices[code] = {}
        if "clabo" not in prices[code]:
            prices[code]["clabo"] = (r["price"], r.get("stock"))
    for r in pb_rows:
        code = r["card_code"]
        if code not in cards:
            cards[code] = {
                "code": code, "name": r["name"],
                "rarity": r.get("rarity"),
                "series": pack_of(code),
                "series_name": pack_name(code, r["pack"]),
                "card_code": code, "part": None, "parallel": 0,
                "variant": "", "image_url": r.get("image_url"),
            }
            prices[code] = {}
        else:
            c = cards[code]
            if not c.get("image_url") and r.get("image_url"):
                c["image_url"] = r["image_url"]
            if not c.get("rarity") and r.get("rarity"):
                c["rarity"] = r["rarity"]
        if r["price"] is not None:
            prices[code].setdefault("pricebase", r["price"])
    return cards, prices


# ---------- Yahoo!フリマ ----------
def furima_search(keyword, backoff_idx=0):
    """検索1ページ目（最大100件）の出品 [(id, title, price)]。

    ヒット0件は HTTP 404 で返るため、出品なしとして [] を返す。
    429 はバックオフして自動リトライする（ラブカと同方式）。
    """
    url = FURIMA_SEARCH + urllib.parse.quote(keyword)
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept-Language": "ja"})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            h = r.read().decode("utf-8", errors="ignore")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return []
        if e.code == 429 and backoff_idx < len(FURIMA_BACKOFFS):
            wait = FURIMA_BACKOFFS[backoff_idx]
            print("furima: 429, backoff %ds" % wait, flush=True)
            time.sleep(wait)
            return furima_search(keyword, backoff_idx + 1)
        raise
    items = {}
    for im in re.finditer(
            r'\{"id":"(z\d+)","title":"((?:[^"\\]|\\.)*)","price":(\d+)',
            h):
        title = im.group(2)
        if "\\u" in title:
            title = title.encode().decode("unicode_escape",
                                           errors="ignore")
        items[im.group(1)] = (title, int(im.group(3)))
    return [(i, t, p) for i, (t, p) in items.items()]


SET_WORDS = ("セット", "一式", "コンプリート", "まとめ売り", "まとめ")
# 他ゲームの出品マーカー（ウマ娘コラボ等で他TCGの同名カードが
# 混入するため）
OTHER_GAME_WORDS = ("ヴァイス", "WS】", "【WS", "ポケカ", "【ポケモン",
                    "遊戯王", "ワンピースカード", "デュエマ",
                    "ホロライブ", "hololive")


def furima_name_key(name):
    """照合用の名前キー: 〔〕・(EVOLVE) と空白を除いた文字列。"""
    s = norm(name)
    s = s.replace("〔", "").replace("〕", "")
    s = re.sub(r"\(EVOLVE\)", "", s, flags=re.I)
    s = re.sub(r"[\s　]", "", s)
    return s


def furima_stats_for(items, card):
    """出品リストから対象カード分を絞り、統計を返す。

    絞り込み: タイトル（空白除去）に名前キーが含まれ、レアリティ
    表記が一致するもの。他ゲームマーカー・セット売りは除外。
    (EVOLVE) 版はタイトルに EVOLVE を含むものだけを対象にする
    （同名ツインの分離。通常版側は、タイトルにゲーム名の英字
    表記 "Shadowverse EVOLVE" が入るケースがあるため EVOLVE
    の有無では絞らない）。
    戻り値: (mean, median, count) / 出品なしは None。
    """
    nkey = furima_name_key(card["name"])
    rar = (card["rarity"] or "").upper()
    is_evolve = "(EVOLVE)" in norm(card["name"]).upper()
    sel = []
    for _id, title, price in items:
        t = norm(title)
        tflat = re.sub(r"[\s　]", "", t)
        if any(w in t for w in SET_WORDS):
            continue
        if any(w in t for w in OTHER_GAME_WORDS):
            continue
        if nkey and nkey not in tflat:
            continue
        if rar and rar not in t.upper():
            continue
        if is_evolve and "EVOLVE" not in t.upper():
            continue
        sel.append(price)
    if not sel:
        return None
    return (round(statistics.mean(sel)), int(statistics.median(sel)),
            len(sel))


def furima_query(card):
    """検索クエリ: 〔〕を外したカード名＋レアリティ。
    フリマのタイトルには型番がほぼ載らないため名前で引く。"""
    name = norm(card["name"]).replace("〔", "").replace("〕", "")
    name = re.sub(r"\(EVOLVE\)", " EVOLVE", name, flags=re.I)
    if card["rarity"]:
        return "%s %s" % (name, card["rarity"])
    return name


# ---------- DB ----------
SCHEMA = """
CREATE TABLE IF NOT EXISTS cards (
  code TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  rarity TEXT,
  series TEXT,
  series_name TEXT,
  card_code TEXT,
  part TEXT,
  parallel INTEGER NOT NULL DEFAULT 0,
  variant TEXT,
  first_seen TEXT NOT NULL,
  last_seen TEXT NOT NULL,
  image_url TEXT
);
CREATE TABLE IF NOT EXISTS prices (
  code TEXT NOT NULL,
  source TEXT NOT NULL,
  date TEXT NOT NULL,
  price INTEGER,
  stock INTEGER,
  PRIMARY KEY (code, source, date)
);
CREATE TABLE IF NOT EXISTS furima_stats (
  code TEXT NOT NULL,
  date TEXT NOT NULL,
  mean INTEGER,
  median INTEGER,
  count INTEGER NOT NULL,
  PRIMARY KEY (code, date)
);
CREATE TABLE IF NOT EXISTS runs (
  date TEXT NOT NULL,
  source TEXT NOT NULL,
  fetched INTEGER NOT NULL,
  stored INTEGER NOT NULL,
  note TEXT,
  PRIMARY KEY (date, source)
);
"""


def record_run(conn, today, source, fetched, stored, note=""):
    prev = conn.execute(
        "SELECT fetched FROM runs WHERE source = ? AND date < ? "
        "ORDER BY date DESC LIMIT 1", (source, today)).fetchone()
    if prev and prev[0] and fetched < prev[0] * 0.5:
        note = (note + " WARN_FETCHED_DROP prev=%d" % prev[0]).strip()
        print("WARNING: %s fetched dropped sharply: prev=%d now=%d"
              % (source, prev[0], fetched), file=sys.stderr)
    conn.execute(
        """INSERT INTO runs (date, source, fetched, stored, note)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(date, source) DO UPDATE SET
             fetched = excluded.fetched,
             stored = MAX(runs.stored, excluded.stored),
             note = excluded.note""",
        (today, source, fetched, stored, note))
    conn.commit()


def store_master(conn, cards, today):
    for c in cards.values():
        conn.execute(
            """INSERT INTO cards (code, name, rarity, series,
                                  series_name, card_code, part,
                                  parallel, variant, first_seen,
                                  last_seen, image_url)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(code) DO UPDATE SET
                 name = excluded.name,
                 rarity = COALESCE(excluded.rarity, cards.rarity),
                 part = COALESCE(excluded.part, cards.part),
                 last_seen = excluded.last_seen,
                 image_url = COALESCE(cards.image_url,
                                      excluded.image_url)""",
            (c["code"], c["name"], c["rarity"], c["series"],
             c["series_name"], c["card_code"], c["part"], c["parallel"],
             c["variant"], today, today, c["image_url"]))
    conn.commit()


def store_price(conn, code, source, today, price, stock=None):
    """変化した日だけ記録。記録したら True。

    price=None は「その価格ソースで価格なし（売り切れ等）」への
    状態変化として記録する（前回が数値価格のときだけ意味を持つ）。
    """
    prev = conn.execute(
        """SELECT price, stock FROM prices
           WHERE code = ? AND source = ? ORDER BY date DESC LIMIT 1""",
        (code, source)).fetchone()
    if prev and prev[0] == price and prev[1] == stock:
        return False
    if price is None and prev is None:
        return False  # 一度も価格が付いたことのないものは記録しない
    conn.execute(
        """INSERT OR REPLACE INTO prices (code, source, date, price,
           stock) VALUES (?, ?, ?, ?, ?)""",
        (code, source, today, price, stock))
    return True


def collect_buy(today, conn):
    """販売・買取2源を取得し、マスタと価格を保存する。
    マスタを返す。"""
    raw_dir = os.path.join(BASE, "data", "raw", today)
    os.makedirs(raw_dir, exist_ok=True)
    pb_html = fetch(PRICEBASE_URL)
    with open(os.path.join(raw_dir, "pricebase.html"), "w",
              encoding="utf-8") as f:
        f.write(pb_html)
    pb_rows = parse_pricebase(pb_html)
    pb_priced = [r for r in pb_rows if r["price"] is not None]
    print("pricebase: rows=%d priced=%d" % (len(pb_rows), len(pb_priced)),
          flush=True)
    clabo_rows, _pages = collect_clabo(today)
    print("clabo: rows=%d" % len(clabo_rows), flush=True)

    cards, prices = resolve_master(clabo_rows, pb_rows)
    store_master(conn, cards, today)
    stored = {"clabo": 0, "pricebase": 0}
    fetched = {"clabo": 0, "pricebase": 0}
    for key, srcs in prices.items():
        if "clabo" in srcs:
            price, stock = srcs["clabo"]
            fetched["clabo"] += 1
            if store_price(conn, key, "clabo", today, price, stock):
                stored["clabo"] += 1
        if "pricebase" in srcs:
            fetched["pricebase"] += 1
            if store_price(conn, key, "pricebase", today,
                           srcs["pricebase"]):
                stored["pricebase"] += 1
    conn.commit()
    record_run(conn, today, "pricebase", fetched["pricebase"],
               stored["pricebase"], "rows=%d" % len(pb_rows))
    record_run(conn, today, "clabo", fetched["clabo"],
               stored["clabo"], "")
    print("master: %d cards" % len(cards), flush=True)
    return cards


def current_price(conn, code):
    """フリマ対象判定用の現在価格（販売/買取目安/フリマ中央値の
    最大値）。価格が無ければ None。"""
    vals = []
    for src in ("clabo", "pricebase", "furima"):
        row = conn.execute(
            """SELECT price FROM prices WHERE code = ? AND source = ?
               ORDER BY date DESC LIMIT 1""", (code, src)).fetchone()
        if row and row[0] is not None:
            vals.append(row[0])
    return max(vals) if vals else None


def collect_furima(today, conn, cards, limit=None,
                   interval=FURIMA_INTERVAL):
    """現在価格 ¥10,000 以上のカードについてフリマ相場を記録する。

    同一クエリ（同名・同レアリティ）は1リクエストにまとめる。
    """
    targets = {}
    for c in cards.values():
        p = current_price(conn, c["code"])
        if p is not None and p >= FURIMA_MIN_PRICE:
            targets[c["code"]] = c
    groups = {}
    for c in targets.values():
        groups.setdefault(furima_query(c), []).append(c)
    queries = sorted(groups)
    if limit:
        queries = queries[:limit]
    print("furima: %d target cards, %d unique queries (interval %.1fs)"
          % (len(targets), len(queries), interval), flush=True)
    stored = 0
    with_price = 0
    errors = 0
    for i, q in enumerate(queries):
        try:
            items = furima_search(q)
        except Exception as e:
            print("furima: query %r FAILED %s" % (q, e),
                  file=sys.stderr, flush=True)
            errors += 1
            items = []
            time.sleep(10)
        for c in groups[q]:
            st = furima_stats_for(items, c) if items else None
            if st is None:
                mean = median = None
                count = 0
            else:
                mean, median, count = st
                with_price += 1
            prev = conn.execute(
                """SELECT mean, median, count FROM furima_stats
                   WHERE code = ? ORDER BY date DESC LIMIT 1""",
                (c["code"],)).fetchone()
            if prev and tuple(prev) == (mean, median, count):
                continue
            conn.execute(
                """INSERT OR REPLACE INTO furima_stats
                   (code, date, mean, median, count)
                   VALUES (?, ?, ?, ?, ?)""",
                (c["code"], today, mean, median, count))
            stored += 1
            if count > 0:
                store_price(conn, c["code"], "furima", today, median,
                            count)
        conn.commit()
        if (i + 1) % 25 == 0:
            print("furima: %d/%d queries done (with_price=%d stored=%d "
                  "errors=%d)" % (i + 1, len(queries), with_price,
                                  stored, errors), flush=True)
        if i + 1 < len(queries):
            time.sleep(interval)
    record_run(conn, today, "furima", len(queries), stored,
               "cards_with_price=%d errors=%d interval=%.1fs"
               % (with_price, errors, interval))
    print("furima: done queries=%d cards_with_price=%d stored=%d "
          "errors=%d" % (len(queries), with_price, stored, errors),
          flush=True)
    return with_price


# ---------- 画像の自前配信 (selfhost) ----------
# 公式サイトのカード画像を第一候補とし、無ければ PRICE BASE
# 画像を使う。JPG 化して assets/card-img/<slug>.jpg.b64 に
# 保存し、生成器が dist/assets/card-img/ へ復元して配信する。
# Pillow が無い環境では何もせずスキップする（他観測所と同方式）。

CARD_IMG_DIR = os.path.join(BASE, "assets", "card-img")
# GitHub連携の1ファイル上限の目安。b64 がこれを超える画像は
# 品質・サイズを落として収める（push 不能になるため）。
B64_LIMIT = 87000


def image_slug(code):
    return re.sub(r"[^a-z0-9-]", "_", code.lower())


def fetch_bytes(url):
    """curl でバイナリ取得し (HTTPステータス, バイト列) を返す。
    通信自体の失敗は (0, b"")。"""
    import subprocess
    try:
        proc = subprocess.run(
            ["curl", "-s", "--max-time", "60", "-A", "Mozilla/5.0",
             "-w", "\n%{http_code}", url],
            capture_output=True, timeout=90)
    except Exception:
        return 0, b""
    body, _, code = proc.stdout.rpartition(b"\n")
    try:
        status = int(code.strip())
    except ValueError:
        return 0, b""
    return status, body


def _encode_jpg_b64(im, quality):
    import base64
    import io
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality)
    return base64.encodebytes(buf.getvalue())


def _save_selfhost(code, data):
    """画像バイト列を JPG 化して assets/card-img/<slug>.jpg.b64 に
    保存し、自前配信パスを返す。"""
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.load()
    if im.width < 50 or im.height < 50:
        raise ValueError("image too small: %sx%s"
                         % (im.width, im.height))
    if im.mode != "RGB":
        im = im.convert("RGB")
    b64 = _encode_jpg_b64(im, 82)
    if len(b64) > B64_LIMIT:
        for q in (78, 72, 66, 60):
            b64 = _encode_jpg_b64(im, q)
            if len(b64) <= B64_LIMIT:
                break
    if len(b64) > B64_LIMIT:
        w, h = im.size
        for scale in (0.9, 0.8, 0.7, 0.6, 0.5):
            small = im.resize((int(w * scale), int(h * scale)),
                              Image.LANCZOS)
            b64 = _encode_jpg_b64(small, 66)
            if len(b64) <= B64_LIMIT:
                break
    os.makedirs(CARD_IMG_DIR, exist_ok=True)
    path = os.path.join(CARD_IMG_DIR, image_slug(code) + ".jpg.b64")
    with open(path, "wb") as f:
        f.write(b64)
    return "/assets/card-img/%s.jpg" % image_slug(code)


def official_image_candidates(code):
    """公式サイトのカード画像URL候補。

    パターン: /cardlist/<弾>/<型番小文字>.png。BP01 のみ
    アンダースコア形式（bp01_001.png）のため両形式を試す。
    """
    pack = pack_of(code)
    low = code.lower()
    out = []
    for fn in (low, low.replace("-", "_")):
        out.append("%s/%s/%s.png" % (OFFICIAL_IMG_BASE, pack, fn))
    return out


def _fetch_working(candidates):
    """候補URLを順に取得し、最初に 200 で画像として開けたものの
    (URL, バイト列) を返す。"""
    for url in candidates:
        if not url:
            continue
        status, data = fetch_bytes(url)
        if status != 200 or not data:
            continue
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(data))
            im.load()
            if im.width < 50 or im.height < 50:
                continue
        except Exception:
            continue
        return url, data
    return None, None


def _url_status(url):
    """URL の HTTP ステータス。接続自体に失敗したら None。"""
    import subprocess
    out = subprocess.run(
        ["curl", "-sI", "-A", "Mozilla/5.0", "--max-time", "12",
         "-o", "/dev/null", "-w", "%{http_code}", url],
        capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() and out != "000" else None


# selfhost のチェック済みコード一覧。リポジトリ管理下に置き、
# Actions でも前回までのチェック結果を引き継ぐ（未チェック分だけ処理）。
# ローカルで分割実行した結果もこのファイルへ追記される。
CHECKED_PATH = os.path.join(BASE, "data", "selfhost_checked.txt")


def pb_image_index(pb_html):
    """PRICE BASE ページの全行から 型番 → 画像URL の索引を作る。"""
    index = {}
    for row in parse_pricebase(pb_html):
        if row.get("image_url") and row.get("card_code"):
            index.setdefault(row["card_code"], row["image_url"])
    return index


def selfhost_images(conn, today, pb_html=None, limit=None):
    """画像が NULL のカードと、リモートURLが死んでいるカードを
    自前配信へ切り替える。候補は公式サイト → PRICE BASE の順。"""
    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        print("selfhost: Pillow not available, skipped",
              file=sys.stderr)
        return 0
    if pb_html is None:
        raw_path = os.path.join(BASE, "data", "raw", today,
                                "pricebase.html")
        if os.path.exists(raw_path):
            with open(raw_path, encoding="utf-8") as f:
                pb_html = f.read()
        else:
            pb_html = fetch(PRICEBASE_URL)
    pb_index = pb_image_index(pb_html)
    stats = {"saved": 0, "alive": 0, "unresolved": 0, "error": 0}
    checked = set()
    if os.path.exists(CHECKED_PATH):
        with open(CHECKED_PATH, encoding="utf-8") as f:
            checked = set(f.read().split())
    checked_f = open(CHECKED_PATH, "a", encoding="utf-8")

    def mark(code_):
        if code_ not in checked:
            checked.add(code_)
            checked_f.write(code_ + "\n")
            checked_f.flush()

    rows = conn.execute(
        "SELECT code, card_code, name, rarity, parallel, image_url"
        " FROM cards").fetchall()
    for code, card_code, name, rarity, parallel, url in rows:
        if code in checked:
            continue
        if limit is not None and (stats["saved"] + stats["alive"]
                                  + stats["unresolved"]
                                  + stats["error"]) >= limit:
            print("selfhost: limit %d reached, stop" % limit,
                  flush=True)
            break
        # 前回実行が途中で止まって .b64 だけ残っている場合は、
        # ダウンロードし直さず DB 参照だけを付け替えて復旧する
        if url and not url.startswith("/assets/") and os.path.exists(
                os.path.join(CARD_IMG_DIR,
                             image_slug(code) + ".jpg.b64")):
            conn.execute(
                "UPDATE cards SET image_url = ? WHERE code = ?",
                ("/assets/card-img/%s.jpg" % image_slug(code), code))
            stats["saved"] += 1
            if stats["saved"] % 50 == 0:
                conn.commit()
            mark(code)
            continue
        if url and url.startswith("/assets/"):
            if os.path.exists(os.path.join(
                    CARD_IMG_DIR, image_slug(code) + ".jpg.b64")):
                mark(code)
                continue
        elif url and SOLD_OUT_HEX not in url:
            st = _url_status(url)
            if st is None or st == 200:
                stats["alive"] += 1
                mark(code)
                continue
        cands = official_image_candidates(card_code or code)
        pb_url = pb_index.get(card_code or code)
        if pb_url:
            cands += [pb_url, pb_full_image_url(pb_url)]
        got_url, data = _fetch_working(cands)
        if got_url is None:
            stats["unresolved"] += 1
            print("selfhost: no image found for %s (%s)"
                  % (code, card_code), file=sys.stderr)
            mark(code)
            continue
        try:
            new_path = _save_selfhost(code, data)
        except Exception as e:
            print("selfhost: save failed %s (%s)" % (code, e),
                  file=sys.stderr)
            stats["error"] += 1
            mark(code)
            continue
        conn.execute("UPDATE cards SET image_url = ? WHERE code = ?",
                     (new_path, code))
        stats["saved"] += 1
        if stats["saved"] % 50 == 0:
            conn.commit()  # 長時間実行が途中で止まっても進捗を残す
        mark(code)
    conn.commit()
    checked_f.close()
    print("selfhost: saved=%d alive=%d unresolved=%d error=%d"
          % (stats["saved"], stats["alive"], stats["unresolved"],
             stats["error"]), flush=True)
    return stats["saved"]


def upgrade_image_urls(conn, today):
    """DB内のカードラボ /_/ サムネイルURLを大きい版へ付け替える
    （自前配信できなかったカードの表示品質確保。ラブカと同方式）。"""
    done = 0
    rows = conn.execute(
        "SELECT code, image_url FROM cards "
        "WHERE image_url LIKE '%/_/%'").fetchall()
    for code, url in rows:
        new_url = upgraded_image_url(url)
        if new_url and new_url != url:
            conn.execute(
                "UPDATE cards SET image_url = ? WHERE code = ?",
                (new_url, code))
            done += 1
            if done % 50 == 0:
                conn.commit()
    conn.commit()
    record_run(conn, today, "images", done, done,
               "thumbnail->original upgraded")
    print("images: upgraded=%d" % done)
    return done


# ---------- 画像の全件自前配信 (selfhost_all, 2026-12-13) ----------
# ラブカ・ホロカ・アイカツ・アイプリと同方式を横展開する (2026-12-13)。
# リモート画像を全件、自前サーバー配信へ切り替える。
# - 同定は複合キー: 型番単独では扱わない。保存ファイル名 slug は
#   シリーズ|型番|レアリティ|パラレル|バリアント を含み、同一URL・同一画像ハッシュを別名義
#   (名前・レアリティ・パラレル・バリアント違い) が共有する場合は
#   混線の疑いとして載せず未取得に倒す。汎用画像・プレースホルダ・
#   SOLD OUTスタンプも除外する。
# - 取得元URLは収集時に商品行 (商品名+型番+レアリティ等) と紐付けて
#   DBへ保存されたものを第一候補とする。取得元商品名とカード名が
#   一致しない疑いのある画像は使わない (上記共有・重複ハッシュ検査)。
# - 解像度は落とさない。WebP quality=88 で圧縮のみ行う
#   (巨大原画のみ長辺1200px上限。原画がWebPで十分小さい場合は
#   原画バイト列をそのまま使う)。
# - 保存は assets/card-img/<slug>.webp (バイナリ)。生成器が dist へ複写。
#   既存の <slug>.jpg.b64 自前画像はそのまま維持する。
# - 取得できないものは image_url を変えず未取得として件数・コードを
#   記録する (壊れたURLや他カード画像で埋めない)。
# - GitHub Actions では保存した画像をその場で commit/push する
#   (ワークフローの git add 対象外でも翌日消えないため。
#   失敗しても収集・生成・デプロイは止めない)。
# - 取得は curl (fetch_bytes) で行う。フルアヘッド等は urllib だと
#   IncompleteRead が頻発するため (2026-12-13 実測)。

SELFHOST_KIND = "shadoba"
_CARD_IMG_DIR_ALL = os.path.join(BASE, "assets", "card-img")
_GENERIC_MARKERS = ("coming-soon", "coming_soon", "noimage", "no-image",
                    "no_image", "placeholder", "llocg0000")
_SLUG_WORDS = (("プレミアム", "premium"), ("金サイン", "gold-sign"),
               ("ピンクサイン", "pink-sign"), ("青サイン", "blue-sign"),
               ("サイン", "sign"), ("パラレル", "parallel"),
               ("★", "star"), ("・", "-"))


def _slug_all(text):
    s = str(text or "")
    for jp, en in _SLUG_WORDS:
        s = s.replace(jp, en)
    s = re.sub(r"[^a-z0-9-]", "_", s.lower())
    s = re.sub(r"_+", "_", s)
    return s.strip("_-")


def _selfhost_slug(row):
    code, name, rarity, series, card_code, parallel, variant, url = row
    if SELFHOST_KIND == "aipri":
        # code 自体が「シリーズ|型番|レアリティ|パラレル|バリアント」
        return _slug_all(code)
    # シャドバ: code=型番 (衝突なし実測済み) にレアリティを足して
    # 複合キー化する (例 bp01-003-lg / bp01-003-gr-premium)
    parts = [code]
    if rarity and rarity != "-":
        parts.append(rarity)
    if parallel:
        parts.append("parallel")
    if variant:
        parts.append(variant)
    return _slug_all("-".join(parts))


def _ensure_pillow():
    try:
        from PIL import Image  # noqa: F401
        return True
    except ImportError:
        pass
    import subprocess
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet",
                        "pillow"], timeout=300, check=True)
        from PIL import Image  # noqa: F401
        return True
    except Exception as e:
        print("selfhost_all: Pillow unavailable (%s), skipped" % e,
              file=sys.stderr)
        return False


def _selfhost_candidates(row):
    """row=(code,name,rarity,series,card_code,parallel,variant,url)。"""
    code, name, rarity, series, card_code, parallel, variant, url = row
    cands = []
    if SELFHOST_KIND == "shadoba":
        if url and "price-base.com" in url:
            cands.append(pb_full_image_url(url))
        if url:
            cands.append(url)
        # DBのURLで取れない場合のみ公式画像を候補にする。型番は
        # レアリティ接尾辞 (SP/SL等) を含み全件で衝突が無いことを
        # 実測済みで、保存名は型番+レアリティの複合 slug にする。
        cands += official_image_candidates(card_code or code)
    else:  # aipri: 商品行と紐付いたDBのURLのみ (型番からの推測なし)
        if url:
            cands.append(url)
    out = []
    for u in cands:
        if not u or u in out or not u.startswith("http"):
            continue
        low = u.lower()
        if any(m in low for m in _GENERIC_MARKERS):
            continue
        if "534f4c44204f5554" in low:  # SOLD OUT スタンプ入り
            continue
        out.append(u)
    return out


def _fetch_encode(task):
    """1件取得+圧縮。(row, status, payload) を返す。"""
    row, cands = task
    import hashlib
    import io
    last_status = None
    for cand in cands:
        data = None
        for attempt in range(3):
            status, got = fetch_bytes(cand)
            last_status = status
            if status == 200 and got:
                data = got
                break
        if data is None:
            continue
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(data))
            im.load()
        except Exception:
            last_status = "not-image"
            continue
        w, h = im.size
        if w < 150 or h < 150 or not (0.45 <= w / h <= 2.2):
            last_status = "bad-size %dx%d" % (w, h)
            continue
        digest = hashlib.sha256(data).hexdigest()
        if im.format == "WEBP" and len(data) <= 130000:
            return row, "ok", {"ext": "webp", "data": data, "w": w,
                               "h": h, "src": cand, "sha": digest,
                               "orig_bytes": len(data)}
        rgb = im.convert("RGB")
        if max(rgb.size) > 1200:
            r = 1200 / max(rgb.size)
            rgb = rgb.resize((int(rgb.width * r), int(rgb.height * r)),
                             Image.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, "WEBP", quality=88, method=4)
        return row, "ok", {"ext": "webp", "data": buf.getvalue(),
                           "w": w, "h": h, "src": cand, "sha": digest,
                           "orig_bytes": len(data)}
    return row, "unresolved", {"last": last_status, "cands": cands}


def _git_commit_assets():
    """Actions 上で assets/card-img の新規画像を commit/push する。"""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    if os.environ.get("SELFHOST_NO_GIT_COMMIT"):
        return
    import subprocess

    def run(*a):
        return subprocess.run(a, cwd=BASE, capture_output=True,
                              text=True, timeout=1800)
    try:
        run("git", "config", "user.name", "github-actions[bot]")
        run("git", "config", "user.email",
            "41898282+github-actions[bot]@users.noreply.github.com")
        run("git", "add", "assets/card-img")
        if run("git", "diff", "--cached", "--quiet").returncode == 0:
            return
        r = run("git", "commit", "-m", "selfhost card images (auto)")
        if r.returncode != 0:
            print("selfhost_all: git commit failed: %s"
                  % (r.stdout + r.stderr)[-500:], file=sys.stderr)
            return
        run("git", "pull", "--rebase", "origin", "main")
        r = run("git", "push", "origin", "HEAD:main")
        print("selfhost_all: git push assets rc=%d" % r.returncode,
              flush=True)
        if r.returncode != 0:
            print((r.stdout + r.stderr)[-500:], file=sys.stderr)
    except Exception as e:
        print("selfhost_all: git commit/push failed (%s)" % e,
              file=sys.stderr)


def selfhost_all(conn, today, limit=None):
    if not _ensure_pillow():
        return 0
    if limit is None:
        limit = int(os.environ.get("SELFHOST_LIMIT") or 0) or None
    if not limit and os.environ.get("GITHUB_ACTIONS") == "true":
        # 初回一括で日次ジョブをタイムアウトさせないための上限。
        # 残りは翌日以降の実行で続きから取得する (取得済みは kept)。
        limit = 1600
    workers = int(os.environ.get("SELFHOST_WORKERS") or 6)
    rows = conn.execute(
        "SELECT code, name, rarity, series, card_code, parallel,"
        " variant, image_url FROM cards ORDER BY"
        " (SELECT MAX(price) FROM prices WHERE prices.code = cards.code)"
        " DESC").fetchall()
    # 同一URLを別名義で共有するものは混線疑いとして除外
    by_url = {}
    for r in rows:
        if r[7] and r[7].startswith("http"):
            by_url.setdefault(r[7], set()).add(
                (r[1], r[2], r[5], r[6]))
    shared_bad = {u for u, s in by_url.items() if len(s) > 1}
    tasks = []
    kept = 0
    skipped_shared = 0
    for r in rows:
        code, name, rarity, series, card_code, parallel, variant, url = r
        if url and url.startswith("/assets/"):
            fn = os.path.join(_CARD_IMG_DIR_ALL,
                              url.rsplit("/", 1)[-1])
            if os.path.exists(fn) or os.path.exists(fn + ".b64"):
                kept += 1
                continue
            r = (code, name, rarity, series, card_code, parallel,
                 variant, None)
        elif url in shared_bad:
            print("selfhost_all: shared-url skipped %s %s %s"
                  % (code, name, url), file=sys.stderr)
            skipped_shared += 1
            continue
        cands = _selfhost_candidates(r)
        if not cands:
            continue
        tasks.append((r, cands))
    if limit:
        tasks = tasks[:limit]
    print("selfhost_all: targets=%d kept=%d shared_bad=%d"
          % (len(tasks), kept, len(shared_bad)), flush=True)
    os.makedirs(_CARD_IMG_DIR_ALL, exist_ok=True)
    saved = unresolved = dup_hash = 0
    seen_hash = {}
    unresolved_list = []
    from concurrent.futures import ThreadPoolExecutor, as_completed
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(_fetch_encode, t) for t in tasks]
        for fut in as_completed(futs):
            row, status, payload = fut.result()
            code, name, rarity = row[0], row[1], row[2]
            ident = (row[1], row[2], row[5], row[6])
            done += 1
            if status != "ok":
                unresolved += 1
                unresolved_list.append((code, name, rarity,
                                        payload.get("last")))
                continue
            prev = seen_hash.get(payload["sha"])
            if prev and prev != ident:
                dup_hash += 1
                unresolved += 1
                unresolved_list.append(
                    (code, name, rarity, "dup-hash with %s" % (prev,)))
                continue
            seen_hash[payload["sha"]] = ident
            slug = _selfhost_slug(row)
            path = os.path.join(_CARD_IMG_DIR_ALL,
                                slug + "." + payload["ext"])
            with open(path, "wb") as f:
                f.write(payload["data"])
            conn.execute(
                "UPDATE cards SET image_url = ? WHERE code = ?",
                ("/assets/card-img/%s.%s" % (slug, payload["ext"]),
                 code))
            saved += 1
            if saved % 100 == 0:
                conn.commit()
            if done % 500 == 0:
                print("selfhost_all: progress %d/%d saved=%d"
                      " unresolved=%d"
                      % (done, len(tasks), saved, unresolved),
                      flush=True)
    conn.commit()
    for code, name, rarity, why in unresolved_list[:50]:
        print("selfhost_all: unresolved %s %s %s (%s)"
              % (code, name, rarity, why), file=sys.stderr)
    note = ("saved=%d kept=%d unresolved=%d dup_hash=%d shared_bad=%d"
            " skipped_shared=%d"
            % (saved, kept, unresolved, dup_hash, len(shared_bad),
               skipped_shared))
    try:
        conn.execute(
            """INSERT INTO runs (date, source, fetched, stored, note)
               VALUES (?, 'selfhost_all', ?, ?, ?)
               ON CONFLICT(date, source) DO UPDATE SET
                 fetched = excluded.fetched,
                 stored = excluded.stored, note = excluded.note""",
            (today, len(tasks), saved, note))
        conn.commit()
    except Exception:
        pass
    print("selfhost_all: " + note, flush=True)
    if saved:
        _git_commit_assets()
    return saved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source",
                    choices=["pricebase", "clabo", "buy", "furima",
                             "all", "selfhost"])
    ap.add_argument("--date", default=None)
    ap.add_argument("--furima-limit", type=int, default=None,
                    help="フリマ検索クエリ数の上限（テスト用）")
    ap.add_argument("--furima-interval", type=float,
                    default=FURIMA_INTERVAL)
    ap.add_argument("--selfhost-limit", type=int, default=None,
                    help="selfhost で今回処理する未チェック件数の上限")
    args = ap.parse_args()
    today = args.date or datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=9))).strftime(
            "%Y-%m-%d")

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)

    failed = []
    cards = None
    if args.source in ("pricebase", "clabo", "buy", "furima", "all"):
        try:
            cards = collect_buy(today, conn)
        except Exception as e:
            print("buy: FAILED %s" % e, file=sys.stderr)
            failed.append("buy")
    if args.source in ("furima", "all"):
        try:
            if cards is None:
                cards = {r[0]: {"code": r[0], "name": r[1],
                                "rarity": r[2]}
                         for r in conn.execute(
                             "SELECT code, name, rarity FROM cards")}
            collect_furima(today, conn, cards, limit=args.furima_limit,
                           interval=args.furima_interval)
        except Exception as e:
            print("furima: FAILED %s" % e, file=sys.stderr)
            failed.append("furima")
    if args.source in ("buy", "all", "selfhost"):
        try:
            selfhost_all(conn, today, limit=args.selfhost_limit)
        except Exception as e:
            # 画像の自前配信は失敗しても収集全体は止めない
            print("selfhost: FAILED %s" % e, file=sys.stderr)
        try:
            upgrade_image_urls(conn, today)
        except Exception as e:
            print("images: FAILED %s" % e, file=sys.stderr)
    conn.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

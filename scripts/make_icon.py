#!/usr/bin/env python3
"""シャドバ観測所 サイトアイコンの生成スクリプト。

モチーフ: AI生成のグレア（マナリアフレンズ）イラスト。
社長決定（2026-12-08）でアイコンはアリサではなくグレアで確定。
v1 は髪色・髪の長さが全く違うと社長に却下され、icon-ai/v1/ に退避。
v2（淡ラベンダー髪）は公式カード絵（BP16-SL09）と照らして色が
明るすぎたため icon-ai/v2/ に退避。v3 は公式リファレンス準拠で
デザインは確定したが、社長から「もうちょい可愛く」と指示があり
icon-ai/v3/ に退避。v4 はデザイン維持のままアニメ版スクショを
可愛さのリファレンスに追加したが「全然違う」と社長に却下され
icon-ai/v4/ に退避。v5 は社長提供のアニメ版リファレンス2枚を
基準に再生成：顔アップ（最重要リファレンス）と通常光の2ショット
（髪色の基準）。通常光では髪は紫（くすんだ紫〜バイオレット）で、
角は細めの灰色で後方へ反る。夕景の顔アップは照明で茶色く見える
だけ。v5 の仕様：短い紫のボブ（ギザギザの毛先・頬にかかる
サイドロック）、灰色の細い竜角、尖った耳、赤い目（自然な
ハイライト、星型キラキラはなし）、照れ線＋小さな微笑み、
自然な顔立ち（丸顔チビにしない）。なお SVエボルヴのカード絵
（PR-607「結びの紅蓮・グレア」等）は髪が暗い茶色に描かれるが、
社長が「髪色の基準」と明示したのはアニメ版通常光のため v5 は
アニメ版に合わせた。v5 の顔は社長に概ね受け入れられ、追加で
「翼も入れて」と指示があったため、v6 は v5 原画を参照画像に
渡して翼だけを追加した版。翼はアニメ版（背中の翼）とカード絵
PR-607 を参照：濃い茶〜黒の骨格フレームに橙〜赤茶色の膜の
コウモリ型の竜翼で、両肩の後ろから左右下へ広がる構図。
v5 は icon-ai/v5/ に退避済み。v6 は社長に提示後、社長から
「絵柄をカード絵に寄せて、髪色も」と追加指示があり v7 へ。
v7 は SVエボルヴのカード絵2枚（PR-607「結びの紅蓮・グレア」、
BP16-SL09「アン＆グレア」左）を基準に再生成：厚塗りのカード
イラスト調、髪はカード準拠の暗い茶（ほぼ黒茶＋温かい茶の
ハイライト、紫ではない）、大きく節のある暗色の角、橙赤の膜の
大きな翼。さらに社長の追加指示で背景も変更：無地の淡ティール
ではなく、BP16 の背景のような黄〜橙の炎・夕景グラデーション。
背景差し替えは生成編集だとポーズまで変わってしまったため、
承認済みキャラ絵（ティール背景版）の背景だけをプログラムで
合成し直した（キャラはピクセル単位で不変）。頭部背面は少し
深い色にして顔のコントラストを確保。v6 は icon-ai/v6/ に退避。
背景が全面グラデーションで白フチが無いため、v7 では
extend_bg（近白の縁埋め）は使わない。

手順:
  1. 生成画像（1600x1600）からクロップする。通常版は顔中心で
     顔が大きく入る構図（グレアの角も収める）、maskable 版は
     少し引いた構図で顔がセーフゾーン（中央 80%）に収まる
     ようにする。
  2. （v6以前）クロップ端に近白ピクセルが残った場合は、素材自身の
     背景色で埋めて地を連続させる。v7 は全面グラデーションのため不使用。
  3. 角丸マスクは OS 側が付けるので、画像は正方形いっぱいに描く。

v8（2026-12-09）: 社長が v7 を「気に食わない」とし、ドライツェーン
での作り直しを指示。ドライツェーン候補（夜景A／正面B／顔寄せC＋
表情変更2案）は全て却下され、最終的に「マナリアフレンズのグレア」
へ戻すことになった。アニメ版グレア候補3案（顔アップ／翼あり夕景／
表情色っぽめ）から翼あり夕景のB案が選ばれ、さらに「もっと顔アップ」
の指示でクロップ2段階（寄り1=1280px／寄り2=1050px）を提示し、
寄り1が採用された。絵柄はカード絵でなくアニメ版準拠。

出力: assets/icon/ に base64 形式 (*.b64) で置く。
生成画像の原本も icon-ai/grea-icon-source-v7.webp.b64 として
.b64 形式で保管し、このスクリプト単体で再現できるようにする。
再生成: python3 scripts/make_icon.py
"""
import base64
import io
import os
from collections import deque

import numpy as np
from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE, "assets", "icon")
SRC_DIR = os.path.join(BASE, "icon-ai")
SRC_WEBP = os.path.join(
    SRC_DIR, "grea-anime-v1",
    "media-generation-grea-anime-b-0-f9c1e61f-1d7b-4966-ab9a-105af4d15e61.webp")
SRC_B64 = os.path.join(SRC_DIR, "grea-anime-icon-source-v8.webp.b64")

# クロップ範囲（素材 1600x1600 座標、v7 の目視実測）。
# v7 はやや引きのバストアップで、翼が左右端いっぱいに広がる。
# 通常版は角の先端から胸の途中までを取り、顔が大きく入る
# 構図にする。顔（肌）はおよそ x 565-1060 / y 665-1105、
# 角は x 330-1230 / y 30-640、髪は x 390-1250 / y 250-1130。
CROP_NORMAL = (150, 160, 1430, 1440)    # 1280x1280 寄り1（社長決定 2026-12-09）
CROP_MASKABLE = (0, 0, 1600, 1600)      # 全面。顔が中央80%に収まる

L = 1024  # 論理サイズ


def load_source():
    if os.path.exists(SRC_WEBP):
        return Image.open(SRC_WEBP).convert("RGB")
    with open(SRC_B64) as f:
        raw = base64.decodebytes(f.read().encode("ascii"))
    return Image.open(io.BytesIO(raw)).convert("RGB")


def sample_bg(im):
    """素材自身の背景色を上端中央（角の間）から実測する。
    v6 は左端中央に翼が来るため、左端サンプリングは使えない。"""
    return im.getpixel((im.width // 2, 30))


def extend_bg(im, bg):
    """クロップの端に接した近白ピクセルだけを、素材の背景色で
    埋める。キャラ内部の白は端に接していないため保持される。"""
    a = np.asarray(im).astype(int)
    near_white = (a[:, :, 0] > 248) & (a[:, :, 1] > 248) & (a[:, :, 2] > 248)
    h, w = near_white.shape
    mask = np.zeros((h, w), dtype=bool)
    dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if near_white[y, x] and not mask[y, x]:
                mask[y, x] = True
                dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near_white[y, x] and not mask[y, x]:
                mask[y, x] = True
                dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= ny < h and 0 <= nx < w and near_white[ny, nx] \
                    and not mask[ny, nx]:
                mask[ny, nx] = True
                dq.append((ny, nx))
    out = a.copy()
    out[mask] = bg
    return Image.fromarray(out.astype(np.uint8))


def render(src_im, crop, bg=None):
    # v7 は全面グラデーション背景で白フチが無いため extend_bg は使わない
    return src_im.crop(crop).resize((L, L), Image.LANCZOS)


def save_b64(img, name, size=None, fmt="PNG"):
    if size is not None:
        img = img.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    b64 = base64.encodebytes(buf.getvalue()).decode("ascii")
    with open(os.path.join(OUT_DIR, name + ".b64"), "w") as f:
        f.write(b64)
    return len(buf.getvalue())


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    src = load_source()

    if os.path.exists(SRC_WEBP) and not os.path.exists(SRC_B64):
        with open(SRC_WEBP, "rb") as f:
            raw = f.read()
        with open(SRC_B64, "w") as f:
            f.write(base64.encodebytes(raw).decode("ascii"))
        print(f"source archived: {SRC_B64}")

    normal = render(src, CROP_NORMAL)
    maskable = render(src, CROP_MASKABLE)

    preview = os.path.join(SRC_DIR, "icon-preview-512.png")
    normal.resize((512, 512), Image.LANCZOS).save(preview)
    normal.resize((48, 48), Image.LANCZOS).save(
        os.path.join(SRC_DIR, "icon-preview-48.png"))
    maskable.resize((512, 512), Image.LANCZOS).save(
        "/tmp/shadoba-icon-maskable.png")
    maskable.resize((48, 48), Image.LANCZOS).save(
        "/tmp/shadoba-icon-maskable-48.png")

    total = 0
    total += save_b64(normal, "favicon.png", 512)
    total += save_b64(normal, "apple-touch-icon.png", 180)
    total += save_b64(normal, "icon-192.png", 192)
    total += save_b64(normal, "icon-512.png", 512)
    total += save_b64(maskable, "icon-maskable-512.png", 512)

    ico_buf = io.BytesIO()
    normal.resize((256, 256), Image.LANCZOS).save(
        ico_buf, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    with open(os.path.join(OUT_DIR, "favicon.ico.b64"), "w") as f:
        f.write(base64.encodebytes(ico_buf.getvalue()).decode("ascii"))
    total += len(ico_buf.getvalue())

    print(f"icons written to {OUT_DIR} (raw total {total} bytes)")
    print(f"preview: {preview}")


if __name__ == "__main__":
    main()

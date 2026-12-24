"""冥鳴ひまりのPSDから、台本で使う表情PNG（口閉じ/口開き）を書き出す。
使い方: python VideoProduction/tools/export_tachie.py
出力: assets/himari/png/<表情>_<closed|open>.png （透過、Git管理外）
"""
import os
from psd_tools import PSDImage

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PSD = os.path.join(ROOT, "assets", "himari", "冥鳴ひまり.psd")
OUT = os.path.join(ROOT, "assets", "himari", "png")
SCALE = 0.5  # 2048x4096 -> 1024x2048

# 表情プリセット: 体 / 目 / 眉 / 口(閉) / 口(開) / 他(任意)
EXPRESSIONS = {
    "normal":  dict(body="普通体", eye="普通目", brow="普通眉", closed="普通閉じ口", open="普通１"),
    "smile":   dict(body="普通体", eye="ニッコリ目", brow="普通眉", closed="普通閉じ口", open="にへら"),
    "explain": dict(body="人差し指", eye="普通目", brow="普通眉", closed="普通閉じ口", open="普通１"),
    "good":    dict(body="Good", eye="星目", brow="普通眉", closed="普通閉じ口", open="普通１", extra=["星"]),
    "think":   dict(body="頬指", eye="上目", brow="困り繭", closed="ム", open="普通口２"),
    "peace":   dict(body="ピース", eye="ニッコリ目", brow="普通眉", closed="猫閉じ口", open="猫口"),
}

def find(layer, name):
    for l in layer.descendants():
        if l.name == name:
            return l
    raise KeyError(name)

def set_state(psd, spec, mouth):
    for l in psd.descendants():
        if not l.is_group():
            l.visible = False
    for group in ("体", "目", "眉", "口", "他"):
        for l in psd.descendants():
            if l.name == group:
                l.visible = True
    for l in psd.descendants():
        if l.is_group() and l.name in ("閉じた口", "空いた口"):
            l.visible = True
    names = [spec["body"], spec["eye"], spec["brow"], spec[mouth], "頬１", "頬２"] + spec.get("extra", [])
    for n in names:
        find(psd, n).visible = True

def main():
    os.makedirs(OUT, exist_ok=True)
    for key, spec in EXPRESSIONS.items():
        for mouth in ("closed", "open"):
            psd = PSDImage.open(PSD)
            set_state(psd, spec, mouth)
            im = psd.composite(force=True, layer_filter=lambda l: l.visible and l.name not in ("用紙", "レイヤー 2"))
            im = im.resize((int(im.width * SCALE), int(im.height * SCALE)))
            im.save(os.path.join(OUT, f"{key}_{mouth}.png"))
            print("wrote", key, mouth)

if __name__ == "__main__":
    main()

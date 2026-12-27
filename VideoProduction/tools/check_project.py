"""VideoProduction/projects/<名前> のビルド前検証ツール。

project.json・script.txt・assets/・clips/ の存在や解像度、読み辞書適用後に残った未変換英単語を点検する。
"""
import argparse
import json
import os
import re
from PIL import Image

from movie_common import PROJECTS_DIR, parse_script, project_dir

ASCII_WORD_RE = re.compile(r"[A-Za-z]{2,}")
KANJI_RE = re.compile(r"[一-鿿々]")


def estimate_seconds(reading):
    """読みから発話秒数をざっくり見積もる。"""
    pauses = len(re.findall(r"[、,]", reading)) * 0.25 + len(re.findall(r"[。！？!?…]", reading)) * 0.45
    text = re.sub(r"[、,。！？!?…「」『』（）()・\s]", "", reading)
    mora = len(KANJI_RE.findall(text)) * 2
    text = KANJI_RE.sub("", text)
    mora += sum(len(w) * 1.5 for w in ASCII_WORD_RE.findall(text))
    text = ASCII_WORD_RE.sub("", text)
    mora += len(re.sub(r"[ゃゅょャュョぁぃぅぇぉァィゥェォ]", "", text))
    return mora / 7.5 + pauses + 0.55


def _check_image(ip, img_name, errors):
    if not os.path.exists(ip):
        errors.append(f"素材がありません: assets/{img_name}")
        return
    with Image.open(ip) as im:
        if img_name.lower().endswith(".gif"):
            if getattr(im, "n_frames", 1) < 1:
                errors.append(f"GIF のフレーム数が不正です: assets/{img_name}")
        elif im.size != (1920, 1080):
            errors.append(f"PNG 解像度が 1920x1080 ではありません ({im.size}): assets/{img_name}")


def check_one(name, root=PROJECTS_DIR, strict_ascii=False):
    """1 プロジェクトを検証し、(errors, warnings, summary) を返す。"""
    pdir = os.path.join(root, name) if root != PROJECTS_DIR else project_dir(name)
    errors, warnings = [], []

    meta_path = os.path.join(pdir, "project.json")
    if not os.path.exists(meta_path):
        errors.append("project.json がありません")
        meta = {}
    else:
        with open(meta_path, encoding="utf-8-sig") as f:
            meta = json.load(f)
        for key in ("title", "description", "tags", "privacy"):
            if key not in meta or not meta[key]:
                errors.append(f"project.json に必須キー '{key}' がありません")
        if "VOICEVOX:" not in meta.get("description", ""):
            errors.append("project.json の description に 'VOICEVOX:' クレジット表記がありません")

    script_path = os.path.join(pdir, "script.txt")
    if not os.path.exists(script_path):
        errors.append("script.txt がありません")
        return errors, warnings, {}

    events = parse_script(script_path)
    images = [e[1] for e in events if e[0] == "image"]
    clips = [e[1] for e in events if e[0] == "clip"]
    chapters = [e[1] for e in events if e[0] == "chapter"]
    voices = [e for e in events if e[0] == "voice"]
    pauses = [e[1] for e in events if e[0] == "pause"]
    if not images and not clips:
        errors.append("script.txt に [画像: ...] または [クリップ: ...] が 1 つもありません")
    if not voices:
        errors.append("script.txt にセリフが 1 件もありません")

    assets_dir = os.path.join(pdir, "assets")
    clips_dir = os.path.join(pdir, "clips")
    for img_name in images:
        _check_image(os.path.join(assets_dir, img_name), img_name, errors)

    missing_clips = []
    for spec in clips:
        clip_path = os.path.join(clips_dir, spec["file"])
        fb = spec.get("fallback")
        if not os.path.exists(clip_path):
            if fb:
                missing_clips.append(f"{spec['file']} (fallback={fb})")
                _check_image(os.path.join(assets_dir, fb), fb, errors)
            else:
                errors.append(f"クリップが存在せず fallback 画像も未指定です: clips/{spec['file']}")
    if missing_clips:
        warnings.append(f"未撮影クリップがあります（fallback 使用）: {', '.join(missing_clips)}")

    leftover_ascii = []
    est_sec = 2.0 + sum(pauses)
    for idx, (_, _speaker, _shown, reading) in enumerate(voices, 1):
        est_sec += estimate_seconds(reading)
        found = ASCII_WORD_RE.findall(reading)
        if found:
            leftover_ascii.append((idx, found))

    if leftover_ascii:
        sample = ", ".join(f"#{i}:{words}" for i, words in leftover_ascii[:8])
        msg = f"読み未変換の英単語が残っています ({len(leftover_ascii)} 行): {sample}"
        if strict_ascii:
            errors.append(msg)
        else:
            warnings.append(msg)

    summary = {
        "voices": len(voices),
        "images": len(images),
        "clips": len(clips),
        "chapters": len(chapters),
        "est_seconds": est_sec,
    }
    return errors, warnings, summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("projects", nargs="*", help="検証するプロジェクト名")
    ap.add_argument("--all", action="store_true", help="projects/ 配下の全プロジェクトを検証")
    ap.add_argument("--strict-ascii", action="store_true", help="読み未変換の英単語をエラー扱いにする")
    ap.add_argument("--root", default=PROJECTS_DIR, help="projects ルート（テスト用）")
    args = ap.parse_args()

    targets = list(args.projects)
    if args.all:
        targets = sorted(d for d in os.listdir(args.root)
                         if os.path.isdir(os.path.join(args.root, d)))
    if not targets:
        raise SystemExit("プロジェクト名を指定するか --all を付けてください")

    failed = 0
    for name in targets:
        errors, warnings, summary = check_one(name, root=args.root, strict_ascii=args.strict_ascii)
        stat = "FAIL" if errors else ("WARN" if warnings else "OK")
        info = (
            f"セリフ {summary.get('voices', 0)} 件 / 画像 {summary.get('images', 0)} 枚"
            f" / クリップ {summary.get('clips', 0)} 本 / チャプター {summary.get('chapters', 0)} 件"
            f" / 約 {summary.get('est_seconds', 0):.0f} 秒"
        )
        print(f"[{stat}] {name}: {info}")
        for w in warnings:
            print(f"  WARN: {w}")
        for e in errors:
            print(f"  ERR : {e}")
        if errors:
            failed += 1

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

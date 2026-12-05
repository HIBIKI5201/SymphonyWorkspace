"""台本・素材・合成済み音声から MP4 を作る（YMM4 を通さない）。

使い方:  python Docs/Movies/tools/render_video.py <プロジェクト名>
入力:    projects/<名前>/script.txt と assets/、output/<名前>/voices/（synthesize.py の出力）
出力:    output/<名前>/<名前>.mp4
画面:    [画像] の素材を全画面（GIF はループ再生）、下部にキャラ色の縁取り字幕と話者名。
"""
import argparse
import json
import os
import shutil
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from movie_common import SPEAKERS, find_font, output_dir, parse_script, project_dir

W, H, FPS = 1920, 1080, 30
TACHIE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "himari", "png")
BUST_BOX = (240, 200, 940, 1040)   # 全身PNGから上半身を切り出す範囲
TACHIE_H = 600
SAFE_BOTTOM = 880
SLIDE_W, SLIDE_H = 1500, 844
BG_COLOR = (13, 17, 23)


def load_tachie(expr, mouth):
    path = os.path.join(TACHIE_DIR, f"{expr}_{mouth}.png")
    if not os.path.exists(path):
        return None
    im = Image.open(path).convert("RGBA").crop(BUST_BOX)
    return im.resize((int(im.width * TACHIE_H / im.height), TACHIE_H), Image.LANCZOS)
LEAD, GAP, TAIL = 0.5, 0.35, 1.5  # 最初の無音・セリフ間・最後の余白（秒）


def ffmpeg_path():
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("ffmpeg が無い。pip install -r Docs/Movies/tools/requirements.txt を実行する")


def wrap(draw, text, font, max_w):
    rows, cur = [], ""
    for ch in text:
        if cur and draw.textlength(cur + ch, font=font) > max_w:
            rows.append(cur)
            cur = ""
        cur += ch
    rows.append(cur)
    return rows


def subtitle(font_path, name, text):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    font = ImageFont.truetype(font_path, 46)
    rows = wrap(d, text, font, W - 300)
    box_h = 40 + 62 * len(rows)
    top = H - 30 - box_h
    d.rounded_rectangle((90, top, W - 90, H - 30), radius=24, fill=(20, 20, 28, 200))
    col = SPEAKERS[name]["color"]
    tag = ImageFont.truetype(font_path, 34)
    d.rounded_rectangle((120, top - 30, 160 + d.textlength(name, font=tag), top + 22), radius=14, fill=col + (255,))
    d.text((140, top - 24), name, font=tag, fill=(255, 255, 255))
    for i, row in enumerate(rows):
        d.text(((W - d.textlength(row, font=font)) / 2, top + 26 + i * 62), row,
               font=font, fill=(255, 255, 255), stroke_width=5, stroke_fill=col)
    return layer


def load_scene(path):
    im = Image.open(path)
    frames, durs = [], []
    for i in range(getattr(im, "n_frames", 1)):
        im.seek(i)
        f = im.convert("RGB").resize((SLIDE_W, SLIDE_H), Image.LANCZOS)
        canvas = Image.new("RGB", (W, H), BG_COLOR)   # 右の列を立ち絵に空ける
        canvas.paste(f, (0, 30))
        frames.append(canvas)
        durs.append(max(im.info.get("duration", 100), 20) / 1000)
    return frames, durs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    args = ap.parse_args()
    src, out_dir = project_dir(args.project), output_dir(args.project)
    events = parse_script(os.path.join(src, "script.txt"))
    voice_dir = os.path.join(out_dir, "voices")
    index = json.load(open(os.path.join(voice_dir, "index.json"), encoding="utf-8"))
    voices = [e for e in events if e[0] == "voice"]
    if [(e["speaker"], e["reading"]) for e in index] != [(v[1], v[3]) for v in voices]:
        raise SystemExit("音声が台本と合っていない。先に synthesize.py を実行する")

    # タイムライン: セリフを順に並べ、[画像] はその位置のセリフから切り替える
    pcms, rate = [], None
    for e in index:
        with wave.open(os.path.join(voice_dir, e["file"])) as w:
            rate = w.getframerate()
            pcms.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))
    t, lines, scenes, exprs = LEAD, [], [], [(0.0, "normal")]
    for e in events:
        if e[0] == "expr":
            exprs.append((t, e[1]))
        elif e[0] == "image":
            scenes.append((0.0 if not lines and not scenes else t, os.path.join(src, "assets", e[1])))
        elif e[0] == "pause":
            t += e[1]
        else:
            pcm = pcms[len(lines)]
            lines.append((t, t + len(pcm) / rate + GAP, e[1], e[2], pcm))
            t += len(pcm) / rate + GAP
    if not scenes:
        raise SystemExit("台本に [画像: ...] が1つも無い")
    total = t - GAP + TAIL

    audio = np.zeros(int(total * rate) + 1, dtype=np.int16)
    for start, _, _, _, pcm in lines:
        i = int(start * rate)
        audio[i:i + len(pcm)] = pcm
    wav_path = os.path.join(out_dir, "mix.wav")
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(audio.tobytes())

    font_path = find_font()
    scene_data = [load_scene(p) for _, p in scenes]
    subs = {}
    mp4 = os.path.join(out_dir, f"{args.project}.mp4")
    ff = subprocess.Popen([ffmpeg_path(), "-y", "-loglevel", "error",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav_path, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                           "-movflags", "+faststart", mp4], stdin=subprocess.PIPE)
    key, buf = None, None
    tachie_cache = {}
    for fi in range(int(total * FPS)):
        now = fi / FPS
        si = max(i for i, (s, _) in enumerate(scenes) if s <= now)
        frames, durs = scene_data[si]
        local, gi = (now - scenes[si][0]) % sum(durs), 0
        for gi, d in enumerate(durs):
            local -= d
            if local < 0:
                break
        li = next((i for i, (s, e, *_) in enumerate(lines) if s <= now < e), -1)
        expr = [x for tt, x in exprs if tt <= now][-1]
        mouth = "closed"
        if li >= 0 and lines[li][2] == "冥鳴ひまり":
            st, _, _, _, pcm = lines[li]
            a = int((now - st) * rate)
            seg = pcm[a:a + rate // FPS].astype(np.float64)
            if len(seg) and np.sqrt((seg ** 2).mean()) > 1200:
                mouth = "open"
        if (si, gi, li, expr, mouth) != key:
            img = frames[gi].copy()
            tachie = tachie_cache.setdefault((expr, mouth), load_tachie(expr, mouth))
            if tachie is not None:
                img.paste(tachie, (W - tachie.width - 40, SAFE_BOTTOM - TACHIE_H), tachie)
            if li >= 0:
                if li not in subs:
                    subs[li] = subtitle(font_path, lines[li][2], lines[li][3])
                img.paste(subs[li], (0, 0), subs[li])
            key, buf = (si, gi, li, expr, mouth), img.tobytes()
        ff.stdin.write(buf)
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg が失敗した")
    os.remove(wav_path)
    print(f"{mp4}（{total:.1f} 秒、セリフ {len(lines)} 件）")


if __name__ == "__main__":
    main()

"""台本・素材・合成済み音声から MP4 と YouTube チャプター（chapters.txt）を作る。

使い方:
  python VideoProduction/tools/render_video.py <プロジェクト名>
  python VideoProduction/tools/render_video.py <プロジェクト名> --chapters-only
  python VideoProduction/tools/render_video.py <プロジェクト名> --chapters-only --sync-videos-json index --episode "#00-A"
画面:
  [画像] のスライド PNG/GIF、または [クリップ] の実機 MP4（未撮影時は fallback 画像へ自動切替）。
  mode=pip では立ち絵を右下に表示し、mode=clip では映像を全幅（1920x1080）で表示して下部字幕のみ重ねる。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from movie_common import SPEAKERS, find_font, output_dir, parse_script, project_dir, write_chapters

W, H, FPS = 1920, 1080, 30
TACHIE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "himari", "png")
BUST_BOX = (240, 200, 940, 1040)   # 全身PNGから上半身を切り出す範囲
TACHIE_H = 600
SAFE_BOTTOM = 880
SLIDE_W, SLIDE_H = 1500, 844
BG_COLOR = (13, 17, 23)
LEAD, GAP, TAIL = 0.5, 0.35, 1.5  # 最初の無音・セリフ間・最後の余白（秒）

ASCII_WORD_RE = re.compile(r"[A-Za-z]{2,}")
KANJI_RE = re.compile(r"[一-鿿々]")


def estimate_seconds(reading):
    pauses = len(re.findall(r"[、,]", reading)) * 0.25 + len(re.findall(r"[。！？!?…]", reading)) * 0.45
    text = re.sub(r"[、,。！？!?…「」『』（）()・\s]", "", reading)
    mora = len(KANJI_RE.findall(text)) * 2
    text = KANJI_RE.sub("", text)
    mora += sum(len(w) * 1.5 for w in ASCII_WORD_RE.findall(text))
    text = ASCII_WORD_RE.sub("", text)
    mora += len(re.sub(r"[ゃゅょャュョぁぃぅぇぉァィゥェォ]", "", text))
    return mora / 7.5 + pauses + 0.55


def load_tachie(expr, mouth):
    path = os.path.join(TACHIE_DIR, f"{expr}_{mouth}.png")
    if not os.path.exists(path):
        return None
    im = Image.open(path).convert("RGBA").crop(BUST_BOX)
    return im.resize((int(im.width * TACHIE_H / im.height), TACHIE_H), Image.LANCZOS)


def ffmpeg_path():
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise SystemExit("ffmpeg が無い。pip install -r VideoProduction/tools/requirements.txt を実行する")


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


def load_image_scene(path):
    im = Image.open(path)
    frames, durs = [], []
    for i in range(getattr(im, "n_frames", 1)):
        im.seek(i)
        f = im.convert("RGB").resize((SLIDE_W, SLIDE_H), Image.LANCZOS)
        canvas = Image.new("RGB", (W, H), BG_COLOR)   # 右の列を立ち絵に空ける
        canvas.paste(f, (0, 30))
        frames.append(canvas)
        durs.append(max(im.info.get("duration", 100), 20) / 1000)
    return {"kind": "image", "mode": "pip", "frames": frames, "durs": durs}


class ClipStream:
    """ffmpeg 経由で MP4 クリップを指定区間・速度でフレーム読み出しし、終了後は最終フレームで保持する。"""

    def __init__(self, path, start=0.0, end=None, speed=1.0, mode="pip"):
        self.mode = mode
        self.target_w, self.target_h = (W, H) if mode == "clip" else (SLIDE_W, SLIDE_H)
        cmd = [ffmpeg_path(), "-loglevel", "error"]
        if start and start > 0:
            cmd += ["-ss", str(start)]
        cmd += ["-i", path]
        if end is not None and end > start:
            cmd += ["-t", str(end - start)]
        vf_parts = []
        if abs(speed - 1.0) > 1e-3:
            vf_parts.append(f"setpts={1.0 / speed:.4f}*PTS")
        vf_parts.append(f"fps={FPS}")
        vf_parts.append(f"scale={self.target_w}:{self.target_h}:force_original_aspect_ratio=decrease")
        vf_parts.append(f"pad={self.target_w}:{self.target_h}:(ow-iw)/2:(oh-ih)/2:color=#0d1117")
        cmd += ["-vf", ",".join(vf_parts), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
        self.frame_bytes = self.target_w * self.target_h * 3
        self.last_canvas = Image.new("RGB", (W, H), BG_COLOR)
        self.last_idx = -1
        self.eof = False

    def frame_at(self, local_idx):
        while self.last_idx < local_idx and not self.eof:
            raw = self.proc.stdout.read(self.frame_bytes)
            if len(raw) < self.frame_bytes:
                self.eof = True
                break
            im = Image.frombytes("RGB", (self.target_w, self.target_h), raw)
            if self.mode == "clip":
                self.last_canvas = im
            else:
                canvas = Image.new("RGB", (W, H), BG_COLOR)
                canvas.paste(im, (0, 30))
                self.last_canvas = canvas
            self.last_idx += 1
        return self.last_canvas

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()


def build_estimated_chapters(events):
    """音声未生成時に見積もり秒数からチャプター一覧を構築する。"""
    t = LEAD
    chapters = []
    for e in events:
        if e[0] == "chapter":
            chapters.append((0.0 if not chapters and t <= LEAD + 0.01 else t, e[1]))
        elif e[0] == "pause":
            t += e[1]
        elif e[0] == "voice":
            t += estimate_seconds(e[3]) + GAP
    return chapters, t - GAP + TAIL


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--chapters-only", action="store_true", help="MP4 を生成せず chapters.txt のみ出力")
    ap.add_argument("--sync-videos-json", default="", help="videos.json のキーへ chapters を書き出す")
    ap.add_argument("--episode", default="", help="videos.json 配列内の対象 episode（例: #00-A）")
    args = ap.parse_args()
    src, out_dir = project_dir(args.project), output_dir(args.project)
    events = parse_script(os.path.join(src, "script.txt"))

    if args.chapters_only:
        voice_dir = os.path.join(out_dir, "voices")
        idx_path = os.path.join(voice_dir, "index.json")
        used_source = "見積もり"
        if os.path.exists(idx_path):
            index = json.load(open(idx_path, encoding="utf-8"))
            voices = [e for e in events if e[0] == "voice"]
            if [(e["speaker"], e["reading"]) for e in index] == [(v[1], v[3]) for v in voices]:
                t, vi, chapters = LEAD, 0, []
                for e in events:
                    if e[0] == "chapter":
                        chapters.append((0.0 if not chapters and t <= LEAD + 0.01 else t, e[1]))
                    elif e[0] == "pause":
                        t += e[1]
                    elif e[0] == "voice":
                        with wave.open(os.path.join(voice_dir, index[vi]["file"])) as w:
                            t += w.getnframes() / w.getframerate() + GAP
                        vi += 1
                total = t - GAP + TAIL
                used_source = "音声から"
            else:
                chapters, total = build_estimated_chapters(events)
        else:
            chapters, total = build_estimated_chapters(events)
        ch_path = write_chapters(
            chapters,
            out_dir,
            args.project,
            sync_videos_json_key=args.sync_videos_json or None,
            episode=args.episode or None,
        )
        print(f"{ch_path}（チャプター {len(chapters)} 件、約 {total:.1f} 秒、{used_source}）")
        return

    voice_dir = os.path.join(out_dir, "voices")
    index = json.load(open(os.path.join(voice_dir, "index.json"), encoding="utf-8"))
    voices = [e for e in events if e[0] == "voice"]
    if [(e["speaker"], e["reading"]) for e in index] != [(v[1], v[3]) for v in voices]:
        raise SystemExit("音声が台本と合っていない。先に synthesize.py を実行する")

    pcms, rate = [], None
    for e in index:
        with wave.open(os.path.join(voice_dir, e["file"])) as w:
            rate = w.getframerate()
            pcms.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))

    t, lines, scenes, exprs, chapters = LEAD, [], [], [(0.0, "normal")], []
    for e in events:
        if e[0] == "expr":
            exprs.append((t, e[1]))
        elif e[0] == "chapter":
            chapters.append((0.0 if not lines and not chapters else t, e[1]))
        elif e[0] == "image":
            scenes.append((0.0 if not lines and not scenes else t, ("image", os.path.join(src, "assets", e[1]))))
        elif e[0] == "clip":
            spec = e[1]
            clip_path = os.path.join(src, "clips", spec["file"])
            start_at = 0.0 if not lines and not scenes else t
            if os.path.exists(clip_path):
                scenes.append((start_at, ("clip", clip_path, spec)))
            elif spec.get("fallback"):
                scenes.append((start_at, ("image", os.path.join(src, "assets", spec["fallback"]))))
            elif scenes:
                scenes.append((start_at, scenes[-1][1]))
            else:
                raise SystemExit(f"クリップが存在せず fallback もありません: clips/{spec['file']}")
        elif e[0] == "pause":
            t += e[1]
        else:
            pcm = pcms[len(lines)]
            lines.append((t, t + len(pcm) / rate + GAP, e[1], e[2], pcm))
            t += len(pcm) / rate + GAP
    if not scenes:
        raise SystemExit("台本に [画像: ...] または [クリップ: ...] が 1 つも無い")
    total = t - GAP + TAIL

    if chapters:
        ch_path = write_chapters(
            chapters,
            out_dir,
            args.project,
            sync_videos_json_key=args.sync_videos_json or None,
            episode=args.episode or None,
        )
        print(f"チャプター出力: {ch_path}（{len(chapters)} 件）")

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
    scene_data = []
    streams = []
    for _, desc in scenes:
        if desc[0] == "image":
            scene_data.append(load_image_scene(desc[1]))
        else:
            _, clip_path, spec = desc
            stream = ClipStream(
                clip_path,
                start=spec.get("start", 0.0),
                end=spec.get("end"),
                speed=spec.get("speed", 1.0),
                mode=spec.get("mode", "pip"),
            )
            streams.append(stream)
            scene_data.append({"kind": "clip", "mode": spec.get("mode", "pip"), "stream": stream})

    subs = {}
    mp4 = os.path.join(out_dir, f"{args.project}.mp4")
    ff = subprocess.Popen([ffmpeg_path(), "-y", "-loglevel", "error",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", wav_path, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
                           "-movflags", "+faststart", mp4], stdin=subprocess.PIPE)
    key, buf = None, None
    tachie_cache = {}
    try:
        for fi in range(int(total * FPS)):
            now = fi / FPS
            si = max(i for i, (s, _) in enumerate(scenes) if s <= now)
            sdata = scene_data[si]
            li = next((i for i, (s, e, *_) in enumerate(lines) if s <= now < e), -1)
            expr = [x for tt, x in exprs if tt <= now][-1]
            mouth = "closed"
            if li >= 0 and lines[li][2] == "冥鳴ひまり":
                st, _, _, _, pcm = lines[li]
                a = int((now - st) * rate)
                seg = pcm[a:a + rate // FPS].astype(np.float64)
                if len(seg) and np.sqrt((seg ** 2).mean()) > 1200:
                    mouth = "open"

            if sdata["kind"] == "image":
                frames, durs = sdata["frames"], sdata["durs"]
                local, gi = (now - scenes[si][0]) % sum(durs), 0
                for gi, d in enumerate(durs):
                    local -= d
                    if local < 0:
                        break
                cur_key = (si, gi, li, expr, mouth)
                if cur_key != key:
                    img = frames[gi].copy()
                    tachie = tachie_cache.setdefault((expr, mouth), load_tachie(expr, mouth))
                    if tachie is not None:
                        img.paste(tachie, (W - tachie.width - 40, SAFE_BOTTOM - TACHIE_H), tachie)
                    if li >= 0:
                        if li not in subs:
                            subs[li] = subtitle(font_path, lines[li][2], lines[li][3])
                        img.paste(subs[li], (0, 0), subs[li])
                    key, buf = cur_key, img.tobytes()
            else:
                local_idx = int((now - scenes[si][0]) * FPS)
                img = sdata["stream"].frame_at(local_idx).copy()
                if sdata["mode"] == "pip":
                    tachie = tachie_cache.setdefault((expr, mouth), load_tachie(expr, mouth))
                    if tachie is not None:
                        img.paste(tachie, (W - tachie.width - 40, SAFE_BOTTOM - TACHIE_H), tachie)
                if li >= 0:
                    if li not in subs:
                        subs[li] = subtitle(font_path, lines[li][2], lines[li][3])
                    img.paste(subs[li], (0, 0), subs[li])
                key, buf = (si, local_idx, li, expr, mouth), img.tobytes()
            ff.stdin.write(buf)
    finally:
        for stream in streams:
            stream.close()
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg が失敗した")
    os.remove(wav_path)
    print(f"{mp4}（{total:.1f} 秒、セリフ {len(lines)} 件）")


if __name__ == "__main__":
    main()

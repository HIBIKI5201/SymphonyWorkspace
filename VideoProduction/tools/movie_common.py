"""VideoProduction のツールが共通で使う、台本の読み込みとパス・フォント・チャプター出力の解決。"""
import json
import os
import re
import shlex

MOVIES_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
WORKSPACE_ROOT = os.path.abspath(os.path.join(MOVIES_ROOT, ".."))
PROJECTS_DIR = os.path.join(MOVIES_ROOT, "projects")
OUTPUT_DIR = os.path.join(MOVIES_ROOT, "output")
TEMPLATE = os.path.join(MOVIES_ROOT, "template", "base_v457.ymmp")
SECRETS_DIR = os.path.join(MOVIES_ROOT, ".secrets")
COMMON_DIR = os.path.join(MOVIES_ROOT, "common")
GLOSSARY_PATH = os.path.join(os.path.dirname(__file__), "glossary.json")
VIDEOS_JSON_PATH = os.path.join(WORKSPACE_ROOT, "Assets", "SymphonyFramework", "Documentation~", "videos.json")

# VOICEVOX の話者（キャラ名 → スタイル ID）と字幕の色。テンプレートのキャラ設定と合わせる。
SPEAKERS = {
    "冥鳴ひまり": {"style": 14, "color": (171, 125, 248)},  # フレームワークのアクセント紫 #ab7df8
    "ずんだもん": {"style": 3, "color": (51, 166, 94)},
    "四国めたん": {"style": 2, "color": (223, 76, 148)},
}

RUBY = re.compile(r"\{([^|{}]+)\|([^|{}]+)\}")
_ASCII_BOUNDARY = re.compile(r"[A-Za-z0-9_]")

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\BIZ-UDGothicB.ttc",
    r"C:\Windows\Fonts\BIZ-UDPGothicB.ttc",
    r"C:\Windows\Fonts\meiryob.ttc",
    r"C:\Windows\Fonts\YuGothB.ttc",
    r"C:\Windows\Fonts\meiryo.ttc",
    "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
]


def find_font():
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    raise FileNotFoundError("日本語フォントが見つからない。movie_common.FONT_CANDIDATES に追加する")


def project_dir(name):
    path = os.path.join(PROJECTS_DIR, name)
    if not os.path.isdir(path):
        raise FileNotFoundError(f"プロジェクトが無い: {path}")
    return path


def output_dir(name):
    path = os.path.join(OUTPUT_DIR, name)
    os.makedirs(path, exist_ok=True)
    return path


def load_meta(name):
    with open(os.path.join(project_dir(name), "project.json"), encoding="utf-8-sig") as f:
        return json.load(f)


def save_meta(name, meta):
    with open(os.path.join(project_dir(name), "project.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load_glossary(path=GLOSSARY_PATH):
    """共通読み辞書（表記 → 読み）を読み込む。"""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"glossary must be a JSON object: {path}")
    return {str(k): str(v) for k, v in data.items() if k}


def apply_glossary(text, glossary):
    """明示的な {表示|読み} を優先しつつ、残った語へ共通読み辞書を長い順に適用する。"""
    placeholders = {}

    def _stash_ruby(match):
        token = f"\x00P{len(placeholders)}\x00"
        placeholders[token] = match.group(2)
        return token

    work = RUBY.sub(_stash_ruby, text)
    if glossary:
        for term in sorted(glossary, key=len, reverse=True):
            prefix = r"(?<![A-Za-z0-9_])" if _ASCII_BOUNDARY.match(term[0]) else ""
            suffix = r"(?![A-Za-z0-9_])" if _ASCII_BOUNDARY.match(term[-1]) else ""
            pattern = re.compile(prefix + re.escape(term) + suffix)

            def _stash_term(_m, reading=glossary[term]):
                token = f"\x00P{len(placeholders)}\x00"
                placeholders[token] = reading
                return token

            work = pattern.sub(_stash_term, work)

    for token, reading in placeholders.items():
        work = work.replace(token, reading)
    return work


def parse_clip_directive(body):
    """[クリップ: demo.mp4 start=0 end=12 speed=1.0 mode=pip fallback=demo.png] を解釈する。"""
    tokens = shlex.split(body)
    if not tokens:
        raise ValueError(f"クリップ指定にファイル名がありません: {body}")
    spec = {
        "file": tokens[0],
        "start": 0.0,
        "end": None,
        "speed": 1.0,
        "mode": "pip",
        "fallback": None,
    }
    for tok in tokens[1:]:
        key, sep, val = tok.partition("=")
        if not sep:
            raise ValueError(f"クリップ引数は key=value 形式で書いてください: {tok}")
        key = key.strip().lower()
        val = val.strip()
        if key == "start":
            spec["start"] = float(val)
        elif key == "end":
            spec["end"] = float(val)
        elif key == "speed":
            spec["speed"] = max(float(val), 0.1)
        elif key == "mode":
            if val not in ("clip", "pip"):
                raise ValueError(f"mode は clip または pip にしてください: {val}")
            spec["mode"] = val
        elif key == "fallback":
            spec["fallback"] = val
        else:
            raise ValueError(f"未知のクリップ引数: {key}")
    return spec


def parse_script(path, use_glossary=True):
    """台本を読みイベント列を返す。

    イベント種別:
      ("image", ファイル名)
      ("clip", spec_dict)
      ("chapter", ラベル)
      ("expr", 表情名)
      ("pause", 秒)
      ("voice", キャラ名, 字幕, 読み)
    """
    glossary = load_glossary() if use_glossary else {}
    events = []
    with open(path, encoding="utf-8-sig") as f:
        for no, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = re.fullmatch(r"\[画像:\s*(.+?)\]", line)
            if m:
                events.append(("image", m.group(1)))
                continue
            m = re.fullmatch(r"\[クリップ:\s*(.+?)\]", line)
            if m:
                events.append(("clip", parse_clip_directive(m.group(1))))
                continue
            m = re.fullmatch(r"\[チャプター:\s*(.+?)\]", line)
            if m:
                events.append(("chapter", m.group(1).strip()))
                continue
            m = re.fullmatch(r"\[表情:\s*(\w+)\]", line)
            if m:
                events.append(("expr", m.group(1)))
                continue
            m = re.fullmatch(r"\[間:\s*([\d.]+)\]", line)
            if m:
                events.append(("pause", float(m.group(1))))
                continue
            name, sep, serif = line.partition(":")
            if not sep:
                name, sep, serif = line.partition("：")
            if not sep:
                raise ValueError(f"{path}:{no} 書式が読めない: {line}")
            name, serif = name.strip(), serif.strip()
            if name not in SPEAKERS:
                raise KeyError(f"{path}:{no} 未登録のキャラ: {name}（movie_common.SPEAKERS に追加する）")
            events.append(("voice", name,
                           RUBY.sub(lambda m: m.group(1), serif),
                           apply_glossary(serif, glossary)))
    return _with_greeting(path, events, glossary)


def format_timestamp(seconds):
    """秒数を YouTube チャプター形式（0:00 または 1:02:03）へ変換する。"""
    total = max(0, int(round(seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def write_chapters(chapters, out_dir, project_name=None, sync_videos_json_key=None, episode=None):
    """chapters [(start_sec, label), ...] を chapters.txt へ書き出し、必要なら videos.json へ同期する。"""
    if not chapters:
        return None
    normalized = []
    for idx, (sec, label) in enumerate(chapters):
        ts = "0:00" if idx == 0 else format_timestamp(sec)
        normalized.append((ts, label))
    out_path = os.path.join(out_dir, "chapters.txt")
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        for ts, label in normalized:
            f.write(f"{ts} {label}\n")

    if sync_videos_json_key and os.path.exists(VIDEOS_JSON_PATH):
        with open(VIDEOS_JSON_PATH, encoding="utf-8") as f:
            data = json.load(f)
        videos = data.get("videos") or {}
        if sync_videos_json_key in videos:
            target = videos[sync_videos_json_key]
            chapter_objs = [{"time": ts, "label": label} for ts, label in normalized]
            if isinstance(target, list):
                for item in target:
                    if isinstance(item, dict) and (not episode or item.get("episode") == episode):
                        item["chapters"] = chapter_objs
                        break
            elif isinstance(target, dict):
                target["chapters"] = chapter_objs
            with open(VIDEOS_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")
    return out_path


def _greeting_events(name, module, glossary):
    """common/<name>.txt の各行を、冥鳴ひまりのセリフとして返す。{module} は project.json の module で置換。"""
    path = os.path.join(COMMON_DIR, name)
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.strip().replace("{module}", module)
            if line and not line.startswith("#"):
                out.append(("voice", "冥鳴ひまり", RUBY.sub(lambda m: m.group(1), line),
                            apply_glossary(line, glossary)))
    return out


def _with_greeting(path, events, glossary):
    """project.json に module があれば、最初のセリフの前に挨拶、末尾に締めの挨拶を入れる。"""
    meta_path = os.path.join(os.path.dirname(path), "project.json")
    if not os.path.exists(meta_path):
        return events
    with open(meta_path, encoding="utf-8-sig") as f:
        module = json.load(f).get("module")
    if not module:
        return events
    first = next((i for i, e in enumerate(events) if e[0] == "voice"), len(events))
    return (events[:first] + [("expr", "smile")] + _greeting_events("intro.txt", module, glossary)
            + [("expr", "normal")] + events[first:]
            + [("expr", "smile")] + _greeting_events("outro.txt", module, glossary))

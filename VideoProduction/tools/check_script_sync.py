#!/usr/bin/env python3
"""動画台本（script.txt）内の廃止・非推奨 API シンボル混入を検査するツール。

使い方:
    python VideoProduction/tools/check_script_sync.py 00-overview 00b-action-sample
    python VideoProduction/tools/check_script_sync.py --all
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
VIDEO_ROOT = TOOLS_DIR.parent
WORKSPACE_ROOT = VIDEO_ROOT.parent
PROJECTS_DIR = VIDEO_ROOT / "projects"
DEPRECATIONS_MD = WORKSPACE_ROOT / "Assets" / "SymphonyFramework" / "Documentation~" / "Deprecations.md"

# 既知の廃止・非推奨 API と推奨移行先
DEFAULT_DEPRECATED_MAP: dict[str, str] = {
    "LoadRequest": "Movimento",
    "SceneLoadRequest": "Movimento",
    "ServiceLocator": "Partitura",
    "ServiceInjector": "Partitura.Inject / CreateInstance",
    "SymphonyLocateObject": "PartituraReference<T>",
    "LocateTypeEnum": "LifetimeEnum",
    "SceneLoader": "Attacca",
    "SceneBlockLoader": "Attacca (SuiteAsset 引数)",
    "SceneBlockAsset": "SuiteAsset",
    "SceneBlockInfo": "SuiteInfo",
    "SaveStore": "Manuscript",
    "SaveDataContent": "Content",
    "SaveDataLoaderStrategy": "LoaderStrategy",
    "PlayerPrefsSaveDataLoaderStrategy": "PlayerPrefsLoaderStrategy",
    "AudioManager": "Sonority",
    "PauseManager": "Fermata",
    "SymphonyDebugLogger": "Logger",
    "SymphonyDebugHUD": "HUD",
    "SymphonyStopWatch": "StopWatch",
    "SymphonyTween": "Tween",
    "SymphonyAwaitable": "Awaitable",
    "SymphonyVisualElement": "VisualElement",
    "BackGroundThreadAction": "Awaitable.BackgroundThreadActionAsync",
    "BackGroundThreadActionAsync": "Awaitable.BackgroundThreadActionAsync",
    "Suite.LoadAsync": "Attacca.LoadAsync(SuiteAsset)",
    "Suite.UnloadAsync": "Attacca.UnloadAsync(SuiteAsset)",
    "Suite.IsLoaded": "Attacca.IsLoaded(SuiteAsset) / TryGetSuiteInfo",
    "Suite.TryGetInfo": "Attacca.TryGetSuiteInfo",
    "Suite.GetInfos": "Attacca.GetSuiteInfos",
    "PROJCET_SETTING_FILE_PATH": "EditorConstant.PROJECT_SETTING_FILE_PATH",
}

RUBY_RE = re.compile(r"\{([^|{}]+)\|([^|{}]+)\}")
SYNC_IGNORE_RE = re.compile(r"#\s*sync-ignore:\s*(.+)")
BACKTICK_IDENT_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_.]*)`")


def load_deprecated_symbols(deprecations_path: Path = DEPRECATIONS_MD) -> dict[str, str]:
    """既定リストに加え、Deprecations.md のテーブル先頭列から廃止・非推奨シンボルを補完する。"""
    symbols = dict(DEFAULT_DEPRECATED_MAP)
    if not deprecations_path.exists():
        return symbols

    for raw in deprecations_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.startswith("|") or line.startswith("| ---") or line.startswith("| 対象"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2:
            continue
        target_cell, replacement_cell = cells[0], cells[1]
        for ident in BACKTICK_IDENT_RE.findall(target_cell):
            short = ident.rsplit(".", 1)[-1]
            # 一般的すぎる識別子は誤検知を避けるためフル名のみ登録
            if ident in symbols:
                continue
            if "." in ident and ident.split(".")[0] in {"Suite", "ServiceLocator", "SceneLoader", "SceneBlockLoader", "SaveStore", "AudioManager", "PauseManager", "SymphonyDebugLogger", "SymphonyTween"}:
                symbols[ident] = replacement_cell
            elif short.startswith(("Symphony", "SceneBlock", "SceneLoad", "SaveData")) and short not in {"SymphonyFramework", "SymphonyTask"}:
                symbols[short] = replacement_cell
    return symbols


def build_symbol_patterns(symbols: dict[str, str]) -> list[tuple[str, re.Pattern[str], str]]:
    """日本語隣接でも確実に一致するよう ASCII 境界でコンパイルする。"""
    ordered = sorted(symbols.items(), key=lambda kv: len(kv[0]), reverse=True)
    return [
        (
            sym,
            re.compile(rf"(?<![A-Za-z0-9_]){re.escape(sym)}(?![A-Za-z0-9_])"),
            repl,
        )
        for sym, repl in ordered
    ]


def check_script_file(script_path: Path, patterns: list[tuple[str, re.Pattern[str], str]]) -> list[tuple[int, str, str, str]]:
    """1 つの script.txt を検査し、(line_no, symbol, replacement, line_text) のリストを返す。"""
    findings: list[tuple[int, str, str, str]] = []
    if not script_path.exists():
        return [(0, "<MISSING>", "script.txt を作成してください", str(script_path))]

    lines = script_path.read_text(encoding="utf-8-sig").splitlines()
    for idx, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            continue
        ignored: set[str] = set()
        if idx > 1:
            prev = lines[idx - 2].strip()
            m_ign = SYNC_IGNORE_RE.match(prev)
            if m_ign:
                ignored = {tok.strip() for tok in m_ign.group(1).split(",") if tok.strip()}
        if "sync-ignore:" in stripped:
            m_inline = SYNC_IGNORE_RE.search(stripped)
            if m_inline:
                ignored |= {tok.strip() for tok in m_inline.group(1).split(",") if tok.strip()}

        # {表示|読み} の表示側を検査（読み側に旧識別子を誤記していた場合も拾うため両方結合）
        display_text = RUBY_RE.sub(lambda m: m.group(1), stripped)
        matched_here: set[str] = set()
        for sym, pat, repl in patterns:
            if sym in ignored or sym in matched_here:
                continue
            if pat.search(display_text):
                findings.append((idx, sym, repl, stripped))
                matched_here.add(sym)
    return findings


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="script.txt 内の廃止・非推奨 API 混入を検査する")
    ap.add_argument("projects", nargs="*", help="検査するプロジェクト名")
    ap.add_argument("--all", action="store_true", help="projects/ 配下の全プロジェクトを検査")
    ap.add_argument("--root", type=Path, default=PROJECTS_DIR, help="projects ルート（テスト用）")
    args = ap.parse_args(argv)

    targets = list(args.projects)
    if args.all:
        targets = sorted(p.name for p in args.root.iterdir() if p.is_dir())
    if not targets:
        print("プロジェクト名を指定するか --all を付けてください", file=sys.stderr)
        return 2

    symbols = load_deprecated_symbols()
    patterns = build_symbol_patterns(symbols)

    total_issues = 0
    for name in targets:
        script_path = args.root / name / "script.txt"
        findings = check_script_file(script_path, patterns)
        if not findings:
            print(f"[OK] {name}: 廃止 API 混入なし")
        else:
            print(f"[NG] {name}: {len(findings)} 件の廃止/非推奨 API を検出")
            for line_no, sym, repl, text in findings:
                print(f"  L{line_no}: `{sym}` → 移行先: {repl}")
                print(f"       {text[:100]}")
            total_issues += len(findings)

    return 1 if total_issues else 0


if __name__ == "__main__":
    raise SystemExit(main())

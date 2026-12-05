#!/usr/bin/env python3
"""Round のリリース手順（実装フロー ステップ3〜5）を固定化するスクリプト。

`.agents/skills/implement/references/release.md` の手順を、順序と検証ごとコード化する。
手で叩くと落としやすい次の3点を機械的に担保することが目的である。

- **submodule を push する前に親の gitlink を更新しない。** push 前の gitlink は他の開発者が解決できない
- **gitlink は `origin/develop` から到達可能なコミットを指す。** feature ブランチのコミットを指すと、
  squash マージやブランチ削除で到達不能になり、新規クローンの `git submodule update` が失敗する
- **親リポジトリへ `git add -A` しない。** 無関係な未コミット変更を巻き込む

フェーズ
--------
preflight : 検証のみ。git の状態は一切変更しない
checkpoint: 途中成果を検証なしで submodule へコミットし、作業ブランチへ push
commit    : preflight → submodule へコミット → push →（任意で）PR 作成
finalize  : feature → develop の PR をマージ → gitlink の到達可能性を確認
            → submodule を develop へ揃える → マージ済み feature ブランチを削除
            → 親リポジトリをコミット → push

**develop への統合は承認を挟まず finalize が行う。** feature ブランチは develop へ入れて
初めて他の Round の土台になるため、ここで人を待たせても得られる安全性が無い。
**人の承認が要るのは develop → main のリリースだけであり、そこはこのスクリプトの対象外である。**

マージ方法の既定は `--merge`（マージコミット）である。`--squash` を使うと feature ブランチの
コミットが develop の祖先でなくなり、gitlink の到達可能性の検査が通らなくなる。

Exit codes
----------
0 : 成功
1 : 検証の失敗、または git 操作の失敗
2 : 引数の誤りなど、実行前に判明した問題

Usage
-----
    python scripts/release_round.py preflight
    python scripts/release_round.py checkpoint --message "[checkpoint]途中成果を退避" --issue 119
    python scripts/release_round.py commit --message "[add]説明" --issue 119 --pr --pr-body-file body.md
    python scripts/release_round.py finalize --paths Documentation/Designs/Foo.md
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

import build_module_docs


WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
SUBMODULE_PATH = "Assets/SymphonyFramework"
SUBMODULE_ROOT = WORKSPACE_ROOT / SUBMODULE_PATH
INTEGRATION_BRANCH = "origin/develop"

# この名前のブランチへ直接コミットしない。実装フローは作業ブランチを前提にする。
PROTECTED_BRANCHES = frozenset({"develop", "main", "master"})

# 実装フローが作る作業ブランチの接頭辞。**preflight の検査と finalize の削除で同じ集合を使う。**
# 別々に持つと、検査を通ったのに削除されないブランチが黙って残る。実際に `fix/160-...` が
# preflight を通過したうえで、削除側の `feature/` 判定に引っかからず残った。
FLOW_BRANCH_PREFIXES = ("feature/", "fix/")

# `.meta` を必要としない領域。Unity の Asset Import 対象外。
META_EXEMPT_PREFIXES = ("Documentation~/",)

# テストを伴うことを求める本体のソース領域と、テストの置き場。
SOURCE_PREFIXES = ("Runtime/", "Core/", "Editor/")
TEST_PREFIX = "Tests/"

# Runtime/Core からの UnityEditor 参照のうち、この検査より前から存在する未解消の違反。
# **解消するまでの間、そのファイルを別の理由で触った Round を止めないためにある。**
# 新しい違反を書いてよいという意味ではない。解消したら行ごと削除する。
KNOWN_EDITOR_REFERENCE_EXCEPTIONS = {
    "Core/SymphonyConstant.cs":
        "GetFrameworkAbsolutePath() が #if UNITY_EDITOR 内でUPMのパス解決を行う。"
        "Core/Editor/ へ移すには public API の移動を伴うため、専用の Round が要る。",
}

COMMIT_MESSAGE_PATTERN = re.compile(r"^\[(add|update|fix)\][^\s].*$")
CHECKPOINT_MESSAGE_PATTERN = re.compile(r"^\[checkpoint\][^\s].*$")
CHANGELOG_HEADING_PATTERN = re.compile(r"^## \[([^\]]+)\]", re.MULTILINE)
README_VERSION_PATTERN = re.compile(r"^- 現在のバージョン: \*\*([^*]+)\*\*", re.MULTILINE)
# Playerビルドに package.json は含まれないため、実行時に読む版はソースの定数が正本になる。
VERSION_CONSTANT_PATH = "Core/SymphonyConstant.cs"
VERSION_CONSTANT_PATTERN = re.compile(r'public const string VERSION = "([^"]+)";')
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# bump が入れる穴埋めの目印。残ったまま commit へ進めないよう preflight で検出する。
SUMMARY_PLACEHOLDER = "<!-- 要約を書く -->"

# 設計書の置き場と、実装フローのステップ7が追記する見出し。
DESIGN_DOC_PREFIX = "Documentation/Designs/"
DESIGN_REPORT_HEADING = "## 実施レポート"

# 設計書へ残す「Issueへ質問したが、まだ決定を追記していない」印。
# **質問をIssueへ投げたまま回答を書き戻さないと、Issueには疑問だけが残り続ける。**
# 消してよいのはIssueへ決定を追記した後だけである（→ implementスキルのissue-dialogue.md）。
DESIGN_OPEN_QUESTION_MARKER = "<!-- 未回答 -->"
COMMENT_LINE_PATTERN = re.compile(r"^\s*(//|/\*|\*)")

BOM = b"\xef\xbb\xbf"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    subparsers = parser.add_subparsers(dest="phase", required=True)

    preflight_parser = subparsers.add_parser(
        "preflight", help="検証のみ行い、gitの状態を変更しない"
    )
    add_no_tests_reason_argument(preflight_parser)

    checkpoint_parser = subparsers.add_parser(
        "checkpoint",
        help="途中成果を検証なしでsubmoduleへコミットし、作業ブランチへpushする",
    )
    checkpoint_parser.add_argument(
        "--message",
        required=True,
        help="コミットメッセージ。[checkpoint]で始まる1行",
    )
    checkpoint_parser.add_argument(
        "--issue", help="対応するIssue番号。指定するとトレーラへ入る"
    )

    bump_parser = subparsers.add_parser(
        "bump", help="package.json・CHANGELOG・READMEの版を同時に更新する"
    )
    bump_group = bump_parser.add_mutually_exclusive_group(required=True)
    bump_group.add_argument(
        "--level",
        choices=("major", "minor", "patch"),
        help="現在の版から1つ上げる。SemVerの判断は設計書に従う",
    )
    bump_group.add_argument("--version", help="明示する版。例: 3.9.0")
    bump_parser.add_argument(
        "--summary", help="見出し直下の要約。省略すると穴埋め用の目印を入れる"
    )
    bump_parser.add_argument(
        "--date", help="見出しの日付。省略すると今日（YYYY-MM-DD）"
    )

    commit_parser = subparsers.add_parser("commit", help="submoduleへコミットしpushする")
    commit_parser.add_argument(
        "--message",
        required=True,
        help="コミットメッセージ。[add]/[update]/[fix] で始まる1行",
    )
    commit_parser.add_argument("--issue", help="対応するIssue番号。指定するとトレーラへ入る")
    commit_parser.add_argument("--pr", action="store_true", help="push後にPullRequestを作成する")
    commit_parser.add_argument("--pr-base", default="develop", help="PRのベースブランチ")
    commit_parser.add_argument("--pr-body-file", help="PR本文のファイルパス")
    commit_parser.add_argument(
        "--skip-preflight",
        action="store_true",
        help="検証を飛ばす。検証済みの内容を再コミットする場合だけ使う",
    )
    add_no_tests_reason_argument(commit_parser)

    finalize_parser = subparsers.add_parser(
        "finalize", help="PRをdevelopへマージして親リポジトリのgitlinkを更新する"
    )
    finalize_parser.add_argument(
        "--paths",
        nargs="*",
        default=[],
        help="gitlinkと一緒にコミットする親リポジトリのパス（設計書など）",
    )
    finalize_parser.add_argument(
        "--message", help="親リポジトリのコミットメッセージ。省略時は自動生成"
    )
    finalize_parser.add_argument("--parent-branch", help="pushする親のブランチ。省略時は現在のブランチ")
    finalize_parser.add_argument(
        "--no-push", action="store_true", help="コミットまで行い、pushしない"
    )
    finalize_parser.add_argument(
        "--keep-branches",
        action="store_true",
        help="マージ済みのfeatureブランチを削除しない",
    )
    finalize_parser.add_argument(
        "--merge-method",
        choices=("merge", "rebase", "squash"),
        default="merge",
        help="PRのマージ方法。squashはgitlinkの到達可能性を壊すため既定にしない",
    )
    finalize_parser.add_argument(
        "--no-merge",
        action="store_true",
        help="PRをマージせず、マージ済みである前提で後始末だけを行う",
    )

    args = parser.parse_args()

    if args.phase == "preflight":
        return 0 if run_preflight(args.no_tests_reason) else 1
    if args.phase == "checkpoint":
        return run_checkpoint(args)
    if args.phase == "bump":
        return run_bump(args)
    if args.phase == "commit":
        return run_commit(args)
    if args.phase == "finalize":
        return run_finalize(args)

    return 2


# ---------------------------------------------------------------- git helpers


def git(*arguments: str, cwd: Path = WORKSPACE_ROOT, check: bool = True) -> str:
    """git を実行して標準出力を返す。"""
    completed = subprocess.run(
        ["git", *arguments],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and completed.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(arguments)} が失敗しました。\n{completed.stderr.strip()}"
        )
    return completed.stdout.strip()


def submodule_git(*arguments: str, check: bool = True) -> str:
    """submodule に対して git を実行する。"""
    return git(*arguments, cwd=SUBMODULE_ROOT, check=check)


def current_branch(cwd: Path) -> str:
    return git("branch", "--show-current", cwd=cwd)


# ------------------------------------------------------------------ preflight


def add_no_tests_reason_argument(parser: argparse.ArgumentParser) -> None:
    """テストを伴わないことを明示する引数を足す。

    **理由を書かずに素通りさせないための引数である。** 値は必須で、コミットのトレーラへ残る。
    """
    parser.add_argument(
        "--no-tests-reason",
        help="テストを追加・変更せずに本体を変更する理由。**書くと検査を通せるが、"
             "コミットのトレーラへ残る。** 検証手段が無い場合にだけ使う",
    )


def run_preflight(no_tests_reason: str | None = None) -> bool:
    """コミット前の検証をまとめて実行する。"""
    print("== preflight ==")
    failures: list[str] = []

    failures.extend(check_branch())
    failures.extend(check_tests_accompany_source(no_tests_reason))
    failures.extend(check_version_matches_changelog())
    failures.extend(check_fix_is_isolated())
    failures.extend(check_bom())
    failures.extend(check_meta_pairs())
    failures.extend(check_runtime_editor_references())
    failures.extend(check_test_assembly_constraints())
    failures.extend(check_enter_play_mode_options())
    failures.extend(check_docs_html_sync())
    print_open_question_note(design_docs_with_open_questions())

    print("")
    if failures:
        print(f"NG: {len(failures)}件の問題があります。")
        for failure in failures:
            print(f"  - {failure}")
        return False

    print("OK: すべての検証を通過しました。")
    return True


def check_docs_html_sync() -> list[str]:
    """`Documentation~/Html/` の生成物が、正本のMarkdownと一致しているかを確認する。

    Markdown を直したあとの再生成は忘れやすい。忘れると、利用者がEditorから開くHTMLだけが
    古いまま残り、正本との乖離に誰も気づけない。検証ロジックは build_module_docs へ寄せ、
    ここでは呼ぶだけにする。
    """
    try:
        problems = build_module_docs.check()
    except build_module_docs.DocumentError as error:
        return [f"ドキュメントHTMLを生成できません: {error}"]

    if problems:
        return problems + ["python scripts/build_module_docs.py を実行してください。"]

    print("[docs] OK: 生成物は正本と同期しています")
    return []


def check_tests_accompany_source(no_tests_reason: str | None) -> list[str]:
    """本体のソースを変更した Round が、テストも変更していることを確認する。

    実装フローはテストの実装を必須手順にしている（Issue #107）。**手順書へ書くだけでは、
    抜けてもその場では何も起きない。** 触ったソースとテストの対応をここで機械的に見る。

    検証手段が無い変更（Editor の GUI 操作を伴うもの、ドキュメントだけの Round など）は
    `--no-tests-reason` で通せる。**理由は必須で、コミットのトレーラへ残る。**
    """
    changed = changed_files_against_integration()
    source = sorted(
        name for name in changed
        if name.endswith(".cs")
        and name.startswith(SOURCE_PREFIXES)
        and not name.startswith(TEST_PREFIX)
    )
    tests = [name for name in changed if name.startswith(TEST_PREFIX)]

    if not source:
        print("[tests] OK: 本体のソース変更はありません")
        return []

    if tests:
        print(f"[tests] OK: ソース{len(source)}件に対しテスト{len(tests)}件を変更")
        return []

    if no_tests_reason:
        print(f"[tests] SKIP: テスト無しの理由が指定されています: {no_tests_reason}")
        return []

    preview = "\n    ".join(source[:10])
    return [
        f"本体のソースを{len(source)}件変更していますが、Tests/ の変更がありません。"
        "\n  実装フローはテストの実装を必須にしています。"
        "\n  検証手段が無い場合は --no-tests-reason \"理由\" を付けてください（コミットへ残ります）。"
        f"\n    {preview}"
    ]


def changed_files_against_integration() -> set[str]:
    """統合ブランチと比べて、この Round が触った submodule のファイルを返す。

    コミット済みの差分と未コミットの差分の両方を見る。**片方だけを見ると、
    先にコミットしてから preflight を回した Round で検査が空振りする。**
    """
    changed: set[str] = set()

    merge_base = submodule_git("merge-base", "HEAD", INTEGRATION_BRANCH, check=False)
    if merge_base:
        changed.update(
            name for name in submodule_git("diff", "--name-only", merge_base).splitlines() if name
        )

    for line in submodule_git("status", "--porcelain").splitlines():
        # porcelain は "XY <path>" 形式。リネームの "old -> new" は新しい方だけを見る。
        path = line[3:].split(" -> ")[-1].strip().strip('"')
        if path:
            changed.add(path)

    return changed


def check_branch() -> list[str]:
    """submodule が、後始末まで届く作業ブランチに居ることを確認する。

    **命名規則を検査するのは、finalize の削除対象が接頭辞で決まるためである。**
    規則外の名前でも commit までは通ってしまい、マージ済みブランチだけが黙って残る。
    """
    prefixes = "、".join(f"'{prefix}'" for prefix in FLOW_BRANCH_PREFIXES)
    branch = current_branch(SUBMODULE_ROOT)
    if not branch:
        return [f"submoduleがdetached HEADです。{prefixes} で始まる作業ブランチを作成してください。"]
    if branch in PROTECTED_BRANCHES:
        return [f"submoduleが'{branch}'です。{prefixes} で始まる作業ブランチを作成してください。"]
    if not branch.startswith(FLOW_BRANCH_PREFIXES):
        return [
            f"submoduleの'{branch}'が命名規則から外れています。{prefixes} で始めてください。"
            "\n  規則外の名前は finalize のマージ済みブランチ削除の対象になりません。"
        ]
    print(f"[branch] OK: {branch}")
    return []


def check_version_matches_changelog() -> list[str]:
    """package.json の version が CHANGELOG の先頭見出しと README の表示に一致するかを確認する。

    README の「現在のバージョン」は取り残されやすい。実際に 3.2.0 のまま5リリース進み、
    直した直後にもう一度取り残している。版を上げる操作と README を直す操作が別なため、
    人が覚えている限り必ず落ちる。
    """
    package_path = SUBMODULE_ROOT / "package.json"
    changelog_path = SUBMODULE_ROOT / "CHANGELOG.md"

    version = json.loads(package_path.read_text(encoding="utf-8"))["version"]

    failures = []

    match = CHANGELOG_HEADING_PATTERN.search(changelog_path.read_text(encoding="utf-8"))
    if match is None:
        failures.append("CHANGELOG.mdにバージョン見出しが見つかりません。")
    elif version != match.group(1):
        failures.append(
            f"package.jsonの'{version}'とCHANGELOGの'{match.group(1)}'が一致しません。")

    for doc_rel in ("README.md", "Documentation~/index.md"):
        doc_path = SUBMODULE_ROOT / doc_rel
        doc_match = README_VERSION_PATTERN.search(doc_path.read_text(encoding="utf-8"))
        if doc_match is None:
            failures.append(f"{doc_rel}に「現在のバージョン」の行が見つかりません。")
        elif version != doc_match.group(1):
            failures.append(
                f"package.jsonの'{version}'と{doc_rel}の'{doc_match.group(1)}'が一致しません。")

    # 実行時のログへ載る版はこの定数から来る。ずれると、報告されたログの版が嘘になる。
    constant_path = SUBMODULE_ROOT / VERSION_CONSTANT_PATH
    constant_match = VERSION_CONSTANT_PATTERN.search(constant_path.read_text(encoding="utf-8-sig"))
    if constant_match is None:
        failures.append(f"{VERSION_CONSTANT_PATH}にVERSION定数が見つかりません。")
    elif version != constant_match.group(1):
        failures.append(
            f"package.jsonの'{version}'と{VERSION_CONSTANT_PATH}の"
            f"'{constant_match.group(1)}'が一致しません。")

    if not failures:
        print(f"[version] OK: {version}")
    return failures


def check_fix_is_isolated() -> list[str]:
    """`### Fix` が他の見出しと同居していないかを確認する。

    修正はパッチ更新として単独の版に切り出す方針である。機能追加と同じ版へ混ぜると、
    「この版はパッチか、マイナーか」が版番号から読めなくなる。

    **全版を対象にする。** 過去分は一度まとめて分離してあり、既存違反は残っていない。
    残っていない検査は毎回全部を見てよい。
    """
    changelog = (SUBMODULE_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    failures = []
    checked = 0

    # bump が入れた穴埋めが残ったままリリースされないようにする。
    if SUMMARY_PLACEHOLDER in changelog:
        failures.append(
            f"CHANGELOGに'{SUMMARY_PLACEHOLDER}'が残っています。要約へ置き換えてください。")

    for block in re.split(r"^## \[", changelog, flags=re.M)[1:]:
        version = block.split("]", 1)[0]
        sections = re.findall(r"^### (\S+)", block, flags=re.M)
        checked += 1

        if "Fix" in sections and any(name != "Fix" for name in sections):
            others = "/".join(name for name in sections if name != "Fix")
            failures.append(
                f"CHANGELOGの{version}で'Fix'が'{others}'と同居しています。"
                "修正は独立したパッチ版へ分けてください。"
            )

    if not failures:
        print(f"[changelog] OK: {checked}件")
    return failures


def changed_files(pattern: str) -> list[str]:
    """統合ブランチとの差分と、未追跡ファイルを合わせて返す。"""
    tracked = submodule_git(
        "diff", "--name-only", "--diff-filter=d", INTEGRATION_BRANCH, "--", pattern
    )
    untracked = submodule_git("ls-files", "-o", "--exclude-standard", "--", pattern)
    names = {name for name in (tracked + "\n" + untracked).splitlines() if name}
    return sorted(names)


def check_bom() -> list[str]:
    """この Round で触った .cs が UTF-8 BOM付きかを確認する。

    BOM が無くてもコンパイルは通るため、検索しない限り気づけない。
    書き込みツールの多くは BOM を付けないので、毎回機械的に確認する。
    """
    failures = []
    targets = changed_files("*.cs")
    for name in targets:
        path = SUBMODULE_ROOT / name
        if not path.exists():
            continue
        if path.read_bytes()[:3] != BOM:
            failures.append(f"UTF-8 BOMがありません: {name}")

    if not failures:
        print(f"[bom] OK: {len(targets)}件")
    return failures


def check_meta_pairs() -> list[str]:
    """新規追加ファイルに .meta が対で存在するかを確認する。"""
    failures = []
    untracked = [
        name
        for name in submodule_git("ls-files", "-o", "--exclude-standard").splitlines()
        if name and not name.endswith(".meta")
    ]

    checked = 0
    for name in untracked:
        if name.startswith(META_EXEMPT_PREFIXES):
            continue
        checked += 1
        if not (SUBMODULE_ROOT / f"{name}.meta").exists():
            failures.append(f".metaがありません: {name}")

    if not failures:
        print(f"[meta] OK: {checked}件")
    return failures


def check_runtime_editor_references() -> list[str]:
    """Runtime と Core から UnityEditor を参照していないかを確認する。

    **この Round で触った .cs だけを対象にする。** 全体を毎回検査すると、
    同じ既存違反を報告し続けることになる。読まれなくなる検査は無いのと同じである。

    Core/Editor/ は Editor 専用の共有基盤なので対象外にする。
    コメント行はコードではないため除外する。

    `KNOWN_EDITOR_REFERENCE_EXCEPTIONS` は、この検査が導入される前から存在し、
    まだ解消していない違反である。**その違反を含むファイルを別の理由で触った Round が、
    自分の持ち込んでいない指摘で止まるのを防ぐ。** 触っていない限り報告されないため、
    通常は表に出ない。解消したら、この一覧から削除する。
    """
    failures = []
    checked = 0
    for name in changed_files("*.cs"):
        if not name.startswith(("Runtime/", "Core/")) or name.startswith("Core/Editor/"):
            continue

        if name in KNOWN_EDITOR_REFERENCE_EXCEPTIONS:
            print(f"[layer] SKIP: {name}（既知の例外: "
                  f"{KNOWN_EDITOR_REFERENCE_EXCEPTIONS[name]}）")
            continue

        path = SUBMODULE_ROOT / name
        if not path.exists():
            continue

        checked += 1
        for number, line in enumerate(
            path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
        ):
            if "UnityEditor" not in line and "EditorPrefs" not in line:
                continue
            if COMMENT_LINE_PATTERN.match(line):
                continue
            failures.append(f"UnityEditorを参照しています: {name}:{number}")

    if not failures:
        print(f"[layer] OK: Runtime/Coreの変更{checked}件にUnityEditor参照なし")
    return failures


def check_test_assembly_constraints() -> list[str]:
    """テスト用 asmdef に UNITY_INCLUDE_TESTS があるかを確認する。

    無いと nunit を参照するアセンブリが Player ビルドへ入る。
    """
    failures = []
    checked = 0
    for path in (SUBMODULE_ROOT / "Tests").rglob("*.asmdef"):
        checked += 1
        definition = json.loads(path.read_text(encoding="utf-8-sig"))
        if "UNITY_INCLUDE_TESTS" not in (definition.get("defineConstraints") or []):
            relative = path.relative_to(SUBMODULE_ROOT).as_posix()
            failures.append(f"UNITY_INCLUDE_TESTSがありません: {relative}")

    if not failures:
        print(f"[asmdef] OK: {checked}件")
    return failures


def check_enter_play_mode_options() -> list[str]:
    """Enter Play Mode Options が Domain/Scene Reload 無効のままかを確認する。

    **PlayMode テストを実行すると Unity がこの値を書き戻す。** 実際に `3`（両方無効）から
    `1`（Domain Reload だけ無効）へ戻される事例が繰り返し出ている。static 状態が
    Play Mode 終了時にリセットされない前提で各 Facade の `ResetRuntimeState` が
    書かれているため、黙って戻ると検証の前提そのものが変わる。**戻ったことは
    Console にもテスト結果にも出ず、`git status` を見ない限り気づけない。**
    """
    settings_path = WORKSPACE_ROOT / "ProjectSettings" / "EditorSettings.asset"
    if not settings_path.exists():
        return [f"EditorSettings.assetが見つかりません: {settings_path}"]

    text = settings_path.read_text(encoding="utf-8")
    enabled = re.search(r"^\s*m_EnterPlayModeOptionsEnabled:\s*(\d+)", text, re.MULTILINE)
    options = re.search(r"^\s*m_EnterPlayModeOptions:\s*(\d+)", text, re.MULTILINE)

    if enabled is None or options is None:
        return ["EditorSettings.assetにEnter Play Mode Optionsの項目がありません"]

    # 1=DisableDomainReload、2=DisableSceneReload。ワークスペースの前提は両方無効。
    if enabled.group(1) != "1" or options.group(1) != "3":
        return [
            "Enter Play Mode OptionsがDomain/Scene Reload両方無効ではありません"
            f"（Enabled={enabled.group(1)} Options={options.group(1)}、期待は 1 と 3）。"
            " PlayModeテストの実行で書き戻された可能性があります。"
            " Unity側で Domain Reload と Scene Reload を両方無効へ戻してください。"
        ]

    print("[playmode] OK: Domain/Scene Reloadは両方無効")
    return []


# ----------------------------------------------------------------------- bump


def run_bump(args: argparse.Namespace) -> int:
    """package.json・CHANGELOG・README の版を1回の操作で揃える。

    **どの段位を上げるかは判断であり、ここでは決めない。** 決まった版を3箇所へ
    同じ形で書き込むところだけを引き受ける。README の表示は実際に取り残されており、
    版を上げる操作と README を直す操作が別であることが原因である。
    """
    package_path = SUBMODULE_ROOT / "package.json"
    changelog_path = SUBMODULE_ROOT / "CHANGELOG.md"

    current = json.loads(package_path.read_text(encoding="utf-8"))["version"]

    try:
        new_version = args.version or increment_version(current, args.level)
        validate_bump(current, new_version)
    except ValueError as error:
        print(f"NG: {error}")
        return 2

    date = args.date or datetime.date.today().isoformat()
    if not DATE_PATTERN.match(date):
        print(f"NG: 日付は YYYY-MM-DD で指定してください: {date}")
        return 2

    print("== bump ==")

    # package.json は version 行だけを差し替える。json.dump で書き戻すと
    # キーの並びと整形が変わり、無関係な差分が出る。
    package_text = package_path.read_text(encoding="utf-8")
    package_path.write_text(
        package_text.replace(f'"version": "{current}"', f'"version": "{new_version}"', 1),
        encoding="utf-8",
    )
    print(f"[package.json] OK: {current} → {new_version}")

    summary = args.summary or SUMMARY_PLACEHOLDER
    changelog_text = changelog_path.read_text(encoding="utf-8")
    entry = f"## [{new_version}] - {date}\n{summary}\n\n"
    changelog_path.write_text(
        changelog_text.replace("# Changelog\n\n", f"# Changelog\n\n{entry}", 1),
        encoding="utf-8",
    )
    print(f"[CHANGELOG.md] OK: ## [{new_version}] - {date} を追加")

    for doc_rel in ("README.md", "Documentation~/index.md"):
        doc_path = SUBMODULE_ROOT / doc_rel
        doc_text = doc_path.read_text(encoding="utf-8")
        doc_path.write_text(
            README_VERSION_PATTERN.sub(
                f"- 現在のバージョン: **{new_version}**", doc_text, count=1
            ),
            encoding="utf-8",
        )
        print(f"[{doc_rel}] OK: {new_version}")

    # 実行時のエラーログへ載る版。**.cs はUTF-8 BOM付きのため、読み書きの符号化を揃える。**
    constant_path = SUBMODULE_ROOT / VERSION_CONSTANT_PATH
    constant_text = constant_path.read_text(encoding="utf-8-sig")
    constant_path.write_text(
        VERSION_CONSTANT_PATTERN.sub(
            f'public const string VERSION = "{new_version}";', constant_text, count=1
        ),
        encoding="utf-8-sig",
        newline="",
    )
    print(f"[{VERSION_CONSTANT_PATH}] OK: {new_version}")

    # bump は README と CHANGELOG を書き換えるため、生成HTMLが必ず古くなる。
    # 再生成を人に任せると毎回 preflight で落ちて往復が増えるので、ここで揃えておく。
    try:
        build_module_docs.write(build_module_docs.build())
    except build_module_docs.DocumentError as error:
        print(f"[docs] NG: ドキュメントHTMLを生成できません: {error}")
        return 1

    if args.summary is None:
        print(
            f"\n次: CHANGELOG.md の '{SUMMARY_PLACEHOLDER}' を要約へ置き換え、"
            "### 見出しを書いてください。"
            "\n     置き換えるまで preflight は通りません。"
        )
    return 0


def increment_version(current: str, level: str) -> str:
    """現在の版から指定した段位を1つ上げる。"""
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)$", current)
    if match is None:
        raise ValueError(
            f"現在の版が X.Y.Z の形ではないため --level を使えません: {current}"
            "\n  --version で明示してください。"
        )

    major, minor, patch = (int(part) for part in match.groups())
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def validate_bump(current: str, new_version: str) -> None:
    """新しい版が現在より確実に大きいことを確認する。"""
    if not re.match(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$", new_version):
        raise ValueError(f"版は X.Y.Z の形で指定してください: {new_version}")

    def key(version: str) -> tuple:
        base = version.split("-", 1)[0]
        return tuple(int(part) for part in base.split("."))

    if key(new_version) < key(current) or new_version == current:
        raise ValueError(f"現在の版 {current} より大きい版を指定してください: {new_version}")


# --------------------------------------------------------------------- commit


def run_checkpoint(args: argparse.Namespace) -> int:
    """未完成の途中成果を feature/fix ブランチへ退避する。

    完成判定ではないため preflight・Unity compile・テスト・版更新・PR 作成は行わない。
    親リポジトリの gitlink も更新しないことで、未検証コミットが統合経路へ入らないようにする。
    """
    if not CHECKPOINT_MESSAGE_PATTERN.match(args.message):
        print(
            "NG: チェックポイントのメッセージは'[checkpoint]'で始まる1行にしてください。"
            f"\n  受け取った値: {args.message!r}"
        )
        return 2

    branch_failures = check_branch()
    if branch_failures:
        print("NG: チェックポイントを作成できません。")
        for failure in branch_failures:
            print(f"  - {failure}")
        return 1

    print("\n== checkpoint ==")
    if not submodule_git("status", "--porcelain"):
        print("NG: submoduleに退避する変更がありません。")
        return 1

    submodule_git("add", "-A")

    body_lines = []
    if args.issue:
        body_lines.append(f"Issue: #{args.issue}")
    body_lines.extend((
        "Checkpoint: true",
        "Verification: not-run",
        "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>",
    ))
    message = args.message + "\n\n" + "\n".join(body_lines) + "\n"

    submodule_git("commit", "-m", message)
    head = submodule_git("rev-parse", "--short", "HEAD")
    print(f"[checkpoint] OK: {head} {args.message}")

    branch = current_branch(SUBMODULE_ROOT)
    submodule_git("push", "-u", "origin", branch)
    print(f"[push] OK: origin/{branch}")
    print(
        "\n途中成果を退避しました。Round完成時は verify_round.py と preflight を通し、"
        "release_round.py commit で通常コミットとPR作成を行ってください。"
    )
    return 0


def run_commit(args: argparse.Namespace) -> int:
    if not COMMIT_MESSAGE_PATTERN.match(args.message):
        print(
            "NG: コミットメッセージは'[add]'/'[update]'/'[fix]'で始まる1行にしてください。"
            f"\n  受け取った値: {args.message!r}"
        )
        return 2

    if not args.skip_preflight and not run_preflight(args.no_tests_reason):
        print("\nNG: 検証が通らなかったためコミットしません。")
        return 1

    print("\n== commit ==")
    if not submodule_git("status", "--porcelain"):
        print("NG: submoduleにコミットする変更がありません。")
        return 1

    submodule_git("add", "-A")

    body_lines = []
    if args.issue:
        body_lines.append(f"Issue: #{args.issue}")
    # テスト無しで通した理由は履歴へ残す。**フラグだけだと、通した事実がどこにも残らない。**
    if args.no_tests_reason:
        body_lines.append(f"No-Tests-Reason: {args.no_tests_reason}")
    body_lines.append("Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>")
    message = args.message + "\n\n" + "\n".join(body_lines) + "\n"

    submodule_git("commit", "-m", message)
    head = submodule_git("rev-parse", "--short", "HEAD")
    print(f"[commit] OK: {head} {args.message}")

    branch = current_branch(SUBMODULE_ROOT)
    submodule_git("push", "-u", "origin", branch)
    print(f"[push] OK: origin/{branch}")

    if args.pr:
        return create_pull_request(args, branch)

    print("\n次: PRを作成してから finalize を実行してください。マージは finalize が行います。")
    return 0


def create_pull_request(args: argparse.Namespace, branch: str) -> int:
    command = [
        "gh", "pr", "create",
        "--base", args.pr_base,
        "--head", branch,
        "--title", args.message,
    ]
    if args.pr_body_file:
        body_file = Path(args.pr_body_file)
        if not body_file.is_absolute():
            body_file = WORKSPACE_ROOT / body_file
        command += ["--body-file", str(body_file)]
    else:
        body = f"Issue: #{args.issue}\n" if args.issue else ""
        command += ["--body", body]

    completed = subprocess.run(
        command, cwd=SUBMODULE_ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if completed.returncode != 0:
        print(f"NG: PRの作成に失敗しました。\n{completed.stderr.strip()}")
        return 1

    print(f"[pr] OK: {completed.stdout.strip()}")
    print("\n次: finalize を実行してください。マージは finalize が行います。")
    return 0


# ------------------------------------------------------------------- finalize


def run_finalize(args: argparse.Namespace) -> int:
    print("== finalize ==")

    if submodule_git("status", "--porcelain"):
        print("NG: submoduleに未コミットの変更があります。先にコミットしてください。")
        return 1

    # **マージの前に、この Round の作業コミットを控える。** `gh pr merge --delete-branch` は
    # ローカルの feature ブランチを消す際に HEAD を別のブランチへ移す。移った後の HEAD で
    # 到達可能性を見ると、develop の古い先端を自分自身と比べることになり、検査が素通りする。
    # 実際に、この検査が「マージ前の develop は develop から到達可能」を報告していた。
    work_head = submodule_git("rev-parse", "HEAD")

    # develop への統合は承認を挟まない。ここで人を待たせても、後続の Round が
    # 未統合の feature ブランチを土台にする時間が延びるだけである。
    if not args.no_merge:
        failure = merge_into_integration(current_branch(SUBMODULE_ROOT), args.merge_method)
        if failure is not None:
            return failure

    submodule_git("fetch", "origin", "--prune")

    # gitlink が develop から到達できることを確認する。ここを飛ばすと、
    # squash マージやブランチ削除で新規クローンの submodule 解決が壊れる。
    completed = subprocess.run(
        ["git", "merge-base", "--is-ancestor", work_head, INTEGRATION_BRANCH],
        cwd=SUBMODULE_ROOT, capture_output=True, text=True,
    )
    if completed.returncode != 0:
        print(
            f"NG: このRoundの作業コミット({work_head[:7]})が{INTEGRATION_BRANCH}から到達できません。"
            "\n  --merge-method squash を使うとこうなる。マージコミットかrebaseで統合してください。"
        )
        return 1
    print(f"[gitlink] OK: 作業コミット {work_head[:7]} は {INTEGRATION_BRANCH} から到達可能")

    # 到達可能性を確認した後で develop へ揃える。順序を入れ替えないこと。
    # 先に develop を pull すると、PRが未マージでも「developのHEADはdevelopから到達可能」
    # となって上の検査が素通りし、作業を含まないコミットをgitlinkへ記録してしまう。
    failure = sync_submodule_to_integration(keep_branches=args.keep_branches)
    if failure is not None:
        return failure

    # 親リポジトリへは明示したパスだけを staging する。`git add -A` は使わない。
    paths = [SUBMODULE_PATH, *args.paths]
    git("add", "--", *paths)

    staged = git("diff", "--cached", "--name-only")
    if not staged:
        print("NG: 親リポジトリにコミットする変更がありません。")
        return 1
    print(f"[stage] OK:\n  " + "\n  ".join(staged.splitlines()))

    message = args.message or default_parent_message()
    git("commit", "-m", message)
    print(f"[commit] OK: {git('rev-parse', '--short', 'HEAD')} {message.splitlines()[0]}")

    # 実施レポートの有無はコミットの後で見る。finalize 時点で未記入なのは正常であり、
    # 止める理由にはならない。**閉じる前に気づかせることだけが目的である。**
    missing_reports = design_docs_without_report(args.paths)

    if args.no_push:
        print("\n--no-push が指定されたためpushしていません。")
        print_design_report_note(missing_reports)
        return 0

    branch = args.parent_branch or current_branch(WORKSPACE_ROOT)
    git("push", "origin", branch)
    print(f"[push] OK: origin/{branch}")
    print_design_report_note(missing_reports)
    return 0


def design_docs_with_open_questions() -> list[str]:
    """Issueへ質問したまま決定を書き戻していない設計書を返す。

    **`Documentation/Designs/` を全部見る。** この Round で触った設計書だけに絞ると、
    別の設計書へぶら下がったままの質問を見落とす。質問はどの Round の間も未解決であり続ける。
    """
    designs_root = WORKSPACE_ROOT / DESIGN_DOC_PREFIX
    if not designs_root.is_dir():
        return []

    pending: list[str] = []
    for path in sorted(designs_root.glob("*.md")):
        if DESIGN_OPEN_QUESTION_MARKER in path.read_text(encoding="utf-8-sig"):
            pending.append(path.relative_to(WORKSPACE_ROOT).as_posix())

    return pending


def print_open_question_note(pending: list[str]) -> None:
    """未回答の質問の残り具合を、次の手順とともに表示する。

    **止めない。** 別の機能の設計書へ質問がぶら下がっていても、無関係な Round の
    リリースを妨げる理由が無い。見落とさないために名指しするだけにとどめる。
    """
    if not pending:
        print("[question] OK: 未回答の質問はありません")
        return

    print(
        f"\n[question] 未回答: 次の設計書に `{DESIGN_OPEN_QUESTION_MARKER}` が残っています。"
        "\n  " + "\n  ".join(pending)
        + "\n  **Issueへ決定を追記してから印を消してください。**"
        "\n  消し忘れると、Issueには疑問だけが残り、後から読む人が結論を追えません。"
    )


def design_docs_without_report(paths: list[str]) -> list[str]:
    """実施レポートがまだ書かれていない設計書を返す。

    **finalize の時点で未記入なのは正常である。** 実装フローはステップ7で設計書へ
    実施レポートを追記するため、必ず finalize より後になる。ここで拾うのは
    「書いたつもりで Round を閉じる」ことで、検出しても finalize は止めない。
    """
    missing: list[str] = []

    for path in paths:
        relative = Path(path).as_posix()
        # 設計書以外のパスを --paths へ渡す Round もあるため、置き場で絞る。
        if not relative.startswith(DESIGN_DOC_PREFIX):
            continue

        absolute = WORKSPACE_ROOT / relative
        # 削除を伴う Round では存在しないパスを渡しうる。読めないものは判定しない。
        if not absolute.is_file():
            continue

        if DESIGN_REPORT_HEADING not in absolute.read_text(encoding="utf-8-sig"):
            missing.append(relative)

    return missing


def print_design_report_note(missing_reports: list[str]) -> None:
    """実施レポートの記入状況を、次の手順とともに表示する。"""
    if not missing_reports:
        print("[report] OK: 設計書に実施レポートがあります")
        return

    print(
        "\n[report] 未記入: 次の設計書に "
        f"`{DESIGN_REPORT_HEADING}` がありません。"
        "\n  " + "\n  ".join(missing_reports)
        + "\n  実装フローのステップ7です。**設計書の末尾へ追記して、"
        "親リポジトリへもう1コミットしてください。**"
        "\n  何を確認できて何を確認できなかったかは、会話ログではなく設計書に残ります。"
    )


def merge_into_integration(branch: str, merge_method: str) -> int | None:
    """feature ブランチの Open な PullRequest を統合ブランチへマージする。

    **gh は cwd のリポジトリを見る。** 親リポジトリから実行すると submodule ではなく
    ワークスペース側の PR を探してしまうため、必ず SUBMODULE_ROOT で実行する。

    Open な PR が無い場合は、既にマージ済みか手で統合した場合である。**ここでは失敗にせず、
    後続の gitlink 到達可能性の検査へ判断を委ねる。** その検査こそが「作業が develop へ
    入っているか」の正本であり、PR の有無で二重に判定すると食い違う余地が生まれる。

    Returns:
        成功時は None。失敗時は終了コード。
    """
    # detached HEAD と保護ブランチには、マージ対象の feature ブランチが無い。
    if not branch or branch in PROTECTED_BRANCHES:
        print(f"[merge] SKIP: マージ対象のfeatureブランチではありません（{branch or 'detached HEAD'}）")
        return None

    integration_name = INTEGRATION_BRANCH.split("/", 1)[1]

    listed = subprocess.run(
        ["gh", "pr", "list", "--head", branch, "--base", integration_name,
         "--state", "open", "--json", "number", "--jq", ".[0].number // empty"],
        cwd=SUBMODULE_ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if listed.returncode != 0:
        print(f"NG: PRを検索できませんでした。\n{listed.stderr.strip()}")
        return 1

    number = listed.stdout.strip()
    if not number:
        print(f"[merge] SKIP: '{branch}'に{integration_name}向けのOpenなPRはありません")
        return None

    # `--delete-branch` はリモート側だけを消す。ローカルの後始末は
    # sync_submodule_to_integration が行う。**両方やらないとどちらかが残る。**
    # 実際に、リモートの feature/153・163・166 がマージ後も残っていた。
    merged = subprocess.run(
        ["gh", "pr", "merge", number, f"--{merge_method}", "--delete-branch"],
        cwd=SUBMODULE_ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    )
    if merged.returncode != 0:
        print(
            f"NG: PR #{number} のマージに失敗しました。\n{merged.stderr.strip()}"
            "\n  必須チェックの未完了やコンフリクトが原因のことが多い。"
            "\n  解消済みなら --no-merge で後始末だけを実行できる。"
        )
        return 1

    print(f"[merge] OK: PR #{number} を{integration_name}へマージ（{merge_method}）")
    return None


def sync_submodule_to_integration(keep_branches: bool) -> int | None:
    """マージ後の submodule を develop へ揃え、マージ済み feature ブランチを削除する。

    手で行うと落としやすい後始末をここへ集約する。実際に、`gh pr merge --delete-branch`
    をワークスペースルートで実行してもリモートのブランチしか消えず、submodule 側の
    ローカルブランチが残る（`--repo` 指定の gh は cwd のリポジトリを見るため）。

    **呼び出しは gitlink の到達可能性を確認した後に限る。** 先に develop を進めると、
    PR が未マージでも検査が素通りする。

    Returns:
        成功時は None。失敗時は終了コード。
    """
    branch = current_branch(SUBMODULE_ROOT)
    integration_name = INTEGRATION_BRANCH.split("/", 1)[1]

    if branch and branch not in PROTECTED_BRANCHES:
        # 未マージのブランチから develop へ移ると、作業が gitlink から外れる。
        if branch not in merged_branches():
            print(
                f"NG: submoduleの'{branch}'が{INTEGRATION_BRANCH}へマージされていません。"
                "\n  --no-merge を外すか、PRの状態を確認してください。"
            )
            return 1
        submodule_git("checkout", integration_name)

    submodule_git("merge", "--ff-only", INTEGRATION_BRANCH)
    print(f"[sync] OK: {integration_name} を {INTEGRATION_BRANCH} へ更新")

    if keep_branches:
        return None

    # 削除対象をフローの命名規則に沿うブランチへ限る。利用者が別目的で持っている
    # ローカルブランチへ触らないため。**接頭辞の集合は preflight の検査と共有する。**
    deleted = []
    for name in merged_branches():
        if not name.startswith(FLOW_BRANCH_PREFIXES):
            continue
        submodule_git("branch", "-d", name)
        deleted.append(name)

    if deleted:
        print(f"[branch] OK: マージ済みブランチを削除 ({len(deleted)}件)")
        for name in deleted:
            print(f"  - {name}")
    else:
        print("[branch] OK: 削除するマージ済みブランチはありません")

    return None


def merged_branches() -> set[str]:
    """統合ブランチへマージ済みのローカルブランチ名を返す。

    現在のブランチも含める。マージ済みかの判定に使うためで、
    削除側では checkout 済みのため現在のブランチが対象に入ることはない。
    """
    lines = submodule_git(
        "branch", "--merged", INTEGRATION_BRANCH, "--format=%(refname:short)"
    ).splitlines()

    return {name.strip() for name in lines if name.strip()}


def default_parent_message() -> str:
    """submodule の直近の実作業コミットから親のメッセージを組み立てる。

    `--no-merges` を付けるのは、マージ後の HEAD がマージコミットになっており、
    そのままでは「Merge pull request #NNN from ...を取り込み」という
    意味を持たない件名になるためである。
    """
    subject = submodule_git("log", "-1", "--no-merges", "--format=%s")
    body = re.sub(r"^\[(add|update|fix)\]", "", subject)
    return (
        f"[update]{body}を取り込み\n\n"
        "Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>\n"
    )


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as error:
        print(f"NG: {error}")
        sys.exit(1)

#!/usr/bin/env python3
"""パッケージだけを入れた別プロジェクトでPlayerをビルドし、起動して動作を確かめる。

必要なときに1コマンドで実行する。ワークスペースのUnityを開いたままでも動く。

ワークスペース自体はビルドしない。検証用の外部パッケージの不具合でPlayerのビルドが止まるうえ、
結果が利用者の環境から離れるためである。代わりに `Build/PlayerTest/Project` へ小さなプロジェクトを作り、
**作業中の未コミットの変更も含めた** `Assets/SymphonyFramework` の複製を入れてビルドする。

使い方:

    python scripts/player_build_test.py                  # 全構成
    python scripts/player_build_test.py --only mono-dev  # 1構成だけ（カンマ区切りで複数）
    python scripts/player_build_test.py --list           # 構成の一覧
    python scripts/player_build_test.py --clean          # Libraryから作り直す

結果は `Build/PlayerTest/Results/<日時>/report.md` と `summary.json` へ残る。

Exit codes
----------
0 : 選んだ構成がすべて成功した
1 : ビルドか動作の確認に失敗があった
2 : 続行できない（準備の失敗、引数の誤り、Unityが結果を残さず終わった）
3 : **Unity Editor が無い。** Windows以外の環境ではこれが正常な結果である
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterator

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = WORKSPACE_ROOT / "Assets" / "SymphonyFramework"
PROJECT_ASSETS = Path(__file__).resolve().parent / "player_build_test" / "ProjectAssets"
PACKAGE_NAME = "symphonyframework"

# パスが長いと、IL2CPPの中間ファイルがWindowsの260文字の上限を超える。短い名前を保つ。
DEFAULT_WORK_ROOT = WORKSPACE_ROOT / "Build" / "PlayerTest"
EXECUTABLE_NAME = "PlayerBuildTest.exe"

# Playerの保存先はWindowsのユーザーごとに1つである。作業フォルダが違っても、同時に動かすと混ざる。
LOCK_PATH = Path(tempfile.gettempdir()) / "symphony-player-build-test.lock"

# Playerの動作に関わらないもの。末尾が `~` のフォルダと、`.` で始まるものも複製しない。
EXCLUDED_PACKAGE_ENTRIES = ("Tests", "Tests.meta")

# これらがログにあるときは、コードの不具合ではなく環境の問題である可能性が高い。
ENVIRONMENT_HINTS = (
    (r"another Unity instance is running", "ビルドテスト用のプロジェクトが別のUnityで開かれています。閉じてから実行してください。"),
    (r"out of memory|Could not allocate memory", "メモリが足りません。ほかのUnityプロジェクトを閉じてから実行してください。"),
    (r"No valid Unity Editor license|com\.unity\.editor\.headless", "Unityのライセンスを確認できません。Unity Hubでサインインしてください。"),
)


@dataclass(frozen=True)
class Configuration:
    """ビルドする1つの構成。"""

    name: str
    description: str
    is_il2cpp: bool = False
    is_development: bool = False
    defines: tuple[str, ...] = ()
    expects_validation_failure: bool = False

    @property
    def has_debug_tools(self) -> bool:
        """開発用のログとDebug HUDが動くはずの構成か。"""
        return self.is_development or "SymphonyDebug" in self.defines


CONFIGURATIONS = (
    Configuration("mono-dev", "Mono / Development Build", is_development=True),
    Configuration("mono-release", "Mono / リリース"),
    Configuration("mono-debug-symbol", "Mono / リリース + SymphonyDebug", defines=("SymphonyDebug",)),
    Configuration("il2cpp-release", "IL2CPP / リリース", is_il2cpp=True),
    Configuration("validate-on-build", "壊れたUXMLでビルドが止まること", expects_validation_failure=True),
)


class BuildTestError(RuntimeError):
    """ビルドテストを続行できない状態を表す。"""


class UnityUnavailableError(BuildTestError):
    """使えるUnity Editorが無い状態を表す。"""


def log(message: str) -> None:
    """経過が分かるよう、時刻を付けて出す。"""
    print(f"[{datetime.now():%H:%M:%S}] {message}", flush=True)


@contextmanager
def exclusive_run() -> Iterator[None]:
    """同じユーザーが同時に2つ実行することを防ぐ。

    ロックはOSが持つため、途中で落ちてもファイルを手で消す必要はない。
    """
    with LOCK_PATH.open("a+b") as lock_file:
        try:
            if os.name == "nt":
                import msvcrt

                lock_file.seek(0)
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise BuildTestError("別のPlayerビルドテストが実行中です。終わってから実行してください。") from error
        yield


def read_json(path: Path) -> dict:
    """結果のJSONを読む。無いか壊れていれば、結果が無いものとして空を返す。"""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


# --- Unity Editor -----------------------------------------------------------


def read_project_version() -> str:
    """ワークスペースが使うUnityの版を読む。"""
    text = (WORKSPACE_ROOT / "ProjectSettings" / "ProjectVersion.txt").read_text(encoding="utf-8")
    return re.search(r"^m_EditorVersion:\s*(\S+)", text, re.MULTILINE).group(1)


def editor_roots() -> list[Path]:
    """Unity Hub がEditorを置くフォルダを返す。"""
    roots = [Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Unity" / "Hub" / "Editor"]
    secondary = Path(os.environ.get("APPDATA", "")) / "UnityHub" / "secondaryInstallPath.json"
    if secondary.is_file():
        path = json.loads(secondary.read_text(encoding="utf-8"))
        if path:
            roots.append(Path(path))
    return roots


def version_key(version: str) -> tuple[int, ...]:
    """`6000.3.28f1` を比較できる形にする。"""
    return tuple(int(number) for number in re.findall(r"\d+", version))


def find_unity(specified: str | None) -> tuple[Path, str]:
    """使うUnity Editorの実行ファイルと版を返す。

    ワークスペースと同じ版を優先し、無ければ同じ系列（6000.3 など）で最も新しい版を使う。
    **フォルダだけが残っていて実行ファイルの無い版がある**ため、実体の有無で判断する。
    """
    if specified:
        unity = Path(specified)
        if not unity.is_file():
            raise BuildTestError(f"指定されたUnityがありません: {unity}")
        return unity, unity.parent.parent.name

    if os.name != "nt":
        raise UnityUnavailableError("このビルドテストはWindowsのUnityで動かします。")

    installed = {
        candidate.name: candidate / "Editor" / "Unity.exe"
        for root in editor_roots()
        if root.is_dir()
        for candidate in root.iterdir()
        if (candidate / "Editor" / "Unity.exe").is_file()
    }
    expected = read_project_version()
    if expected in installed:
        return installed[expected], expected

    series = version_key(expected)[:2]
    same_series = [version for version in installed if version_key(version)[:2] == series]
    if not same_series:
        raise UnityUnavailableError(
            f"Unity {expected} も、同じ系列の版も見つかりません。--unity で Unity.exe を指定してください。"
        )

    version = max(same_series, key=version_key)
    log(f"Unity {expected} が無いため、{version} を使います。")
    return installed[version], version


def has_il2cpp_support(unity: Path) -> bool:
    """Windows向けIL2CPPのモジュールが入っているかを返す。"""
    variations = unity.parent / "Data" / "PlaybackEngines" / "windowsstandalonesupport" / "Variations"
    return any(variations.glob("win64_player_nondevelopment_il2cpp"))


def stop_process_tree(process: subprocess.Popen) -> None:
    """自分が起動したプロセスを、子プロセスごと終わらせる。"""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False)
    else:
        process.kill()
    process.wait()


def run_process(command: list[str], timeout: int) -> int | None:
    """終了コードを返す。時間切れなら終わらせてNoneを返す。"""
    process = subprocess.Popen(command)
    try:
        return process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_process_tree(process)
        return None
    except KeyboardInterrupt:
        stop_process_tree(process)
        raise


def run_unity(unity: Path, project: Path, method: str, log_path: Path, timeout: int, *extra: str) -> None:
    """バッチモードのUnityでメソッドを1つ実行し、失敗ならログの要点を添えて伝える。"""
    code = run_process(
        [
            str(unity),
            "-batchmode",
            "-quit",
            "-projectPath",
            str(project),
            "-executeMethod",
            f"PlayerBuildTest.Editor.PlayerBuilder.{method}",
            "-logFile",
            str(log_path),
            *extra,
        ],
        timeout,
    )
    if code == 0:
        return

    reason = f"{timeout}秒で終わらないため止めました" if code is None else f"終了コード {code}"
    details = "\n".join(f"    {line}" for line in summarize_log(log_path))
    raise BuildTestError(f"Unityが {method} に失敗しました（{reason}）。\n{details}\n    ログ: {log_path}")


def summarize_log(log_path: Path) -> list[str]:
    """Unityのログから、原因になりそうな行だけを抜き出す。"""
    if not log_path.is_file():
        return ["ログがありません。Unityが起動できていない可能性があります。"]

    text = log_path.read_text(encoding="utf-8", errors="replace")
    hints = [hint for pattern, hint in ENVIRONMENT_HINTS if re.search(pattern, text, re.IGNORECASE)]
    lines = re.findall(r"^.*(?:error CS\d+|Exception: |An error occurred|Error building Player).*$", text, re.MULTILINE)
    return hints + list(dict.fromkeys(line.strip()[:300] for line in lines))[:10]


# --- プロジェクトの用意 -------------------------------------------------------


def list_files(root: Path, is_package: bool) -> set[Path]:
    """複製するファイルを、rootからの相対パスで返す。"""
    files = set()
    for directory, directories, names in os.walk(root):
        relative = Path(directory).relative_to(root)
        if is_package:
            directories[:] = [name for name in directories if not is_excluded(relative / name)]
            names = [name for name in names if not is_excluded(relative / name)]
        files.update(relative / name for name in names)
    return files


def is_excluded(relative: Path) -> bool:
    """パッケージのうち、Unityがインポートしないものとテストを除く。"""
    if relative.name.startswith(".") or relative.name.endswith("~"):
        return True
    return len(relative.parts) == 1 and relative.name in EXCLUDED_PACKAGE_ENTRIES


def mirror(source: Path, destination: Path, is_package: bool) -> None:
    """変わったファイルだけを写し、元に無いファイルを消す。

    全部を写し直すと更新日時が変わり、Unityが毎回すべてインポートし直す。
    """
    source_files = list_files(source, is_package)
    for relative in source_files:
        target = destination / relative
        origin = source / relative
        if target.is_file():
            before, after = target.stat(), origin.stat()
            if before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns:
                continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, target)

    if not destination.is_dir():
        return

    for relative in list_files(destination, is_package=False) - source_files:
        # 自動生成された .meta は、対になるファイルかフォルダが残っている間は残す。
        if relative.suffix == ".meta" and not is_package and (source / relative.with_suffix("")).exists():
            continue
        (destination / relative).unlink()


def write_if_changed(path: Path, text: str) -> None:
    """内容が同じなら書かず、不要な再インポートを避ける。"""
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def prepare_project(project: Path) -> None:
    """ビルドテスト用プロジェクトのファイルを、現在のソースへ合わせる。"""
    if not (PACKAGE_ROOT / "package.json").is_file():
        raise BuildTestError(
            "Assets/SymphonyFramework が空です。`git submodule update --init` を実行してください。"
        )

    # 標準モジュールは、ふつうの新規プロジェクトと同じく有効にする。
    # それ以外の依存は package.json に任せ、宣言の漏れをコンパイルエラーとして見つける。
    workspace_manifest = json.loads((WORKSPACE_ROOT / "Packages" / "manifest.json").read_text(encoding="utf-8"))
    modules = {
        name: version
        for name, version in workspace_manifest["dependencies"].items()
        if name.startswith("com.unity.modules.")
    }
    write_if_changed(
        project / "Packages" / "manifest.json", json.dumps({"dependencies": modules}, indent=2) + "\n"
    )
    mirror(PACKAGE_ROOT, project / "Packages" / PACKAGE_NAME, is_package=True)
    mirror(PROJECT_ASSETS, project / "Assets" / "PlayerBuildTest", is_package=False)
    (project / "ProjectSettings").mkdir(exist_ok=True)


def describe_source() -> str:
    """どのソースを確かめたのかを、後から分かる形で返す。"""

    def git(*arguments: str) -> str:
        completed = subprocess.run(
            ["git", "-C", str(PACKAGE_ROOT), *arguments],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        return completed.stdout.strip()

    version = json.loads((PACKAGE_ROOT / "package.json").read_text(encoding="utf-8"))["version"]
    dirty = len(git("status", "--porcelain").splitlines())
    suffix = f" + 未コミットの変更 {dirty}件" if dirty else ""
    return f"{version}（{git('rev-parse', '--short', 'HEAD') or 'コミット不明'}{suffix}）"


# --- 実行 -------------------------------------------------------------------


def build_players(
    unity: Path, project: Path, players: Path, results: Path, configurations: list[Configuration], timeout: int
) -> dict[str, dict]:
    """選んだ構成をまとめてビルドし、名前ごとの結果を返す。"""
    result_path = results / "build-results.json"
    plan_path = results / "build-plan.json"
    entries = []
    for configuration in configurations:
        output = players / configuration.name
        # 前回のPlayerが残っていると、失敗したビルドの代わりに古いものを起動してしまう。
        shutil.rmtree(output, ignore_errors=True)
        if output.exists():
            raise BuildTestError(f"前回のPlayerを消せません。起動したままなら閉じてください: {output}")
        entries.append(
            {
                "name": configuration.name,
                "outputPath": str(output / EXECUTABLE_NAME),
                "isIl2cpp": configuration.is_il2cpp,
                "isDevelopment": configuration.is_development,
                "expectsValidationFailure": configuration.expects_validation_failure,
                "defines": list(configuration.defines),
            }
        )

    plan = {"resultPath": str(result_path), "entries": entries}
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    failure = None
    try:
        run_unity(
            unity, project, "Build", results / "unity-build.log", timeout, "-playerBuildPlan", str(plan_path)
        )
    except BuildTestError as error:
        failure = error

    # Unityは終了まで1件ごとに書き直すため、途中で落ちても終わった分は読める。
    built = {entry["name"]: entry for entry in read_json(result_path).get("entries", [])}
    if failure and not built:
        raise failure

    for configuration in configurations:
        built.setdefault(
            configuration.name, {"succeeded": False, "errors": [str(failure or "Unityが結果を残していません。")]}
        )
    return built


def run_player(configuration: Configuration, players: Path, results: Path, timeout: int) -> list[dict]:
    """Playerを2回起動し、確認の結果をまとめて返す。"""
    checks = []
    token = int(time.time())
    for phase, launch in (("save", "1回目の起動"), ("load", "2回目の起動")):
        result_path = results / f"{configuration.name}-{phase}.json"
        log_path = results / f"{configuration.name}-{phase}.log"
        command = [
            str(players / configuration.name / EXECUTABLE_NAME),
            "-batchmode",
            "-nographics",
            "-logFile",
            str(log_path),
            "-probeResult",
            str(result_path),
            "-probePhase",
            phase,
            "-probeToken",
            str(token),
            "-probeBackend",
            "il2cpp" if configuration.is_il2cpp else "mono",
            "-probeDevelopment",
            str(configuration.is_development).lower(),
            "-probeDebugTools",
            str(configuration.has_debug_tools).lower(),
        ]
        try:
            code = run_process(command, timeout)
        except OSError as error:
            # 1つの構成を起動できなくても、残りの構成を止めない。
            checks.append({"name": f"Playerの起動（{launch}）", "passed": False, "detail": str(error)})
            break

        report = read_json(result_path)
        checks.extend(report.get("checks", []))
        if report.get("lateErrors"):
            checks.append(
                {
                    "name": f"終了処理中のエラーログが無い（{launch}）",
                    "passed": False,
                    "detail": "\n".join(report["lateErrors"]),
                }
            )

        # 確認がすべて成功していても、最後まで進んで正常に終わらなければ成功にしない。
        failed = any(not check["passed"] for check in report.get("checks", []))
        if not report.get("completed") or (code != 0 and not failed):
            reason = f"{timeout}秒で終わらないため止めました" if code is None else f"終了コード {code}"
            running = report.get("running") or "確認の外"
            checks.append(
                {
                    "name": f"Playerの正常な終了（{launch}）",
                    "passed": False,
                    "detail": f"{reason}。止まった場所: {running}。ログ: {log_path}",
                }
            )
    return checks


def run_all(
    args: argparse.Namespace, configurations: list[Configuration], unity: Path, version: str, results: Path
) -> dict:
    """用意、ビルド、起動を順に行い、結果をまとめる。"""
    work_root = Path(args.work_dir).resolve()
    project = work_root / "Project"
    players = work_root / "Players"
    summary = {"ok": True, "package": describe_source(), "unity": version, "configurations": []}
    log(f"対象: {summary['package']} / Unity {version}")

    if args.clean and project.exists():
        log("前回のプロジェクトを消します。")
        shutil.rmtree(project)

    prepare_project(project)
    marker = project / "ProjectSettings" / "PlayerBuildTestPrepared.txt"
    # 準備の内容か版が変わったときだけやり直す。Unityの起動1回分を省く。
    fingerprint = f"{version}\n{(PROJECT_ASSETS / 'Editor' / 'PlayerBuilder.cs').read_text(encoding='utf-8')}"
    if not marker.is_file() or marker.read_text(encoding="utf-8") != fingerprint:
        log("プロジェクトを準備します（初回はインポートのため数分かかります）。")
        run_unity(unity, project, "Prepare", results / "unity-prepare.log", args.build_timeout)
        marker.write_text(fingerprint, encoding="utf-8")

    # 入っていないモジュールは、成功とも不具合とも区別して報告する。
    is_il2cpp_missing = not has_il2cpp_support(unity)
    unavailable = [item for item in configurations if item.is_il2cpp and is_il2cpp_missing]
    buildable = [item for item in configurations if item not in unavailable]

    built = {}
    if buildable:
        log(f"ビルドします: {', '.join(item.name for item in buildable)}")
        built = build_players(unity, project, players, results, buildable, args.build_timeout)

    for configuration in configurations:
        entry = {
            "name": configuration.name,
            "description": configuration.description,
            "buildLabel": "検証でビルドが止まる" if configuration.expects_validation_failure else "ビルド",
            "checks": [],
        }
        summary["configurations"].append(entry)
        if configuration in unavailable:
            entry["build"] = {
                "succeeded": False,
                "errors": [f"Unity {version} に Windows Build Support (IL2CPP) がありません。Unity Hubで追加してください。"],
            }
        else:
            entry["build"] = built[configuration.name]
            if entry["build"]["succeeded"] and not configuration.expects_validation_failure:
                log(f"起動して確かめます: {configuration.name}")
                entry["checks"] = run_player(configuration, players, results, args.player_timeout)

        entry["ok"] = entry["build"]["succeeded"] and all(check["passed"] for check in entry["checks"])
        summary["ok"] = summary["ok"] and entry["ok"]

    return summary


def create_report(summary: dict) -> str:
    """結果をMarkdownにする。"""
    lines = [
        "# Playerビルドテスト",
        "",
        f"- 結果: **{'成功' if summary['ok'] else '失敗'}**",
        f"- パッケージ: {summary['package']}",
        f"- Unity: {summary['unity']}",
    ]
    for entry in summary["configurations"]:
        build = entry["build"]
        lines += ["", f"## {'OK' if entry['ok'] else 'NG'}: {entry['name']}（{entry['description']}）", ""]
        size = build.get("sizeBytes", 0) / (1024 * 1024)
        detail = f"（{build.get('seconds', 0):.0f}秒、{size:.1f} MB）" if size else ""
        lines.append(f"- [{'x' if build['succeeded'] else ' '}] {entry['buildLabel']}{detail}")
        lines += [f"    - {indent(error)}" for error in build.get("errors", []) if not build["succeeded"]]
        for check in entry["checks"]:
            lines.append(f"- [{'x' if check['passed'] else ' '}] {check['name']}")
            if not check["passed"]:
                lines.append(f"    - {indent(check['detail'])}")
    return "\n".join(lines) + "\n"


def indent(text: str) -> str:
    """複数行の理由を、箇条書きの中へ収める。"""
    return text.strip().replace("\n", "\n      ")


def select_configurations(only: str | None) -> list[Configuration]:
    """指定された構成を選ぶ。知らない名前は、黙って飛ばさず拒否する。"""
    if only is None:
        return list(CONFIGURATIONS)

    names = [name.strip() for name in only.split(",") if name.strip()]
    known = {configuration.name for configuration in CONFIGURATIONS}
    unknown = [name for name in names if name not in known]
    if unknown or not names:
        raise BuildTestError(f"構成の名前が正しくありません: {', '.join(unknown) or '（空）'}。--list で確かめてください。")
    return [configuration for configuration in CONFIGURATIONS if configuration.name in names]


def main() -> int:
    # Windowsのコンソールの文字コードで表せない文字があっても、報告を途中で止めない。
    sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", help="実行する構成の名前（カンマ区切り）")
    parser.add_argument("--list", action="store_true", help="構成の一覧を出して終わる")
    parser.add_argument("--clean", action="store_true", help="前回のプロジェクトを消し、Libraryから作り直す")
    parser.add_argument("--unity", help="使う Unity.exe のパス（既定はワークスペースの版を自動で探す）")
    parser.add_argument("--work-dir", default=str(DEFAULT_WORK_ROOT), help="プロジェクトと結果の置き場")
    parser.add_argument("--build-timeout", type=int, default=5400, help="Unityの1回の起動の上限秒数")
    parser.add_argument("--player-timeout", type=int, default=120, help="Playerの1回の起動の上限秒数")
    args = parser.parse_args()

    if args.list:
        for configuration in CONFIGURATIONS:
            print(f"{configuration.name:<20}{configuration.description}")
        return 0

    try:
        configurations = select_configurations(args.only)
        unity, version = find_unity(args.unity)
        with exclusive_run():
            results = Path(args.work_dir).resolve() / "Results" / f"{datetime.now():%Y%m%d-%H%M%S}"
            results.mkdir(parents=True)
            summary = run_all(args, configurations, unity, version, results)
    except UnityUnavailableError as error:
        print(f"NG: {error}")
        return 3
    except (BuildTestError, OSError) as error:
        print(f"NG: {error}")
        return 2

    report = create_report(summary)
    (results / "report.md").write_text(report, encoding="utf-8")
    (results / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{report}\n結果: {results}")
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())

using System.Diagnostics;
using System.IO;

using UnityEditor;

using UnityEngine;

/// <summary>
///     Playerビルドテスト（<c>scripts/player_build_test.py</c>）を、Unityのメニューから始める。
/// </summary>
/// <remarks>
///     ビルドは別プロジェクトと別プロセスで進むため、このEditorでの作業は止まらない。
///     経過と結果は、開いたコンソールに出る。
/// </remarks>
public static class PlayerBuildTestMenu
{
    [MenuItem(MENU_PATH + "すべての構成", priority = 0)]
    private static void RunAll() => Run(string.Empty);

    [MenuItem(MENU_PATH + "Mono の Development Build だけ（短時間）", priority = 1)]
    private static void RunMonoDevelopment() => Run(" --only mono-dev");

    [MenuItem(MENU_PATH + "IL2CPP だけ", priority = 2)]
    private static void RunIl2cpp() => Run(" --only il2cpp-release");

    [MenuItem(MENU_PATH + "結果のフォルダを開く", priority = 20)]
    private static void OpenResults() => EditorUtility.RevealInFinder(Path.Combine(ProjectRoot, RESULTS_PATH));

    [MenuItem(MENU_PATH + "結果のフォルダを開く", validate = true)]
    private static bool CanOpenResults() => Directory.Exists(Path.Combine(ProjectRoot, RESULTS_PATH));

    private const string MENU_PATH = "Tools/PlayerBuildTest/";
    private const string RESULTS_PATH = "Build/PlayerTest/Results";
    private const string COMMAND = "python scripts\\player_build_test.py";

    private static string ProjectRoot => Path.GetDirectoryName(Application.dataPath);

    /// <summary>
    ///     新しいコンソールでスクリプトを始める。
    /// </summary>
    /// <param name="arguments"> スクリプトへ渡す引数。先頭の空白を含む。 </param>
    private static void Run(string arguments)
    {
        if (Application.platform != RuntimePlatform.WindowsEditor)
        {
            EditorUtility.DisplayDialog("PlayerBuildTest", "このビルドテストはWindowsで動かします。", "OK");
            return;
        }

        // 終わった後も結果を読めるよう、/k でコンソールを残す。
        ProcessStartInfo startInfo = new("cmd.exe", $"/k {COMMAND}{arguments}")
        {
            WorkingDirectory = ProjectRoot,
            UseShellExecute = true,
        };
        using Process process = Process.Start(startInfo);
    }
}

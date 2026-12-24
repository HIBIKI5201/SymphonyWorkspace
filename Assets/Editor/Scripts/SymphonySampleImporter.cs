using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

using Newtonsoft.Json;

using SymphonyWorkspace.Samples;

using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// <summary>
///     Symphony Framework の <c>Samples~</c> を、このワークスペースの <c>Assets/</c> へ取り込み、
///     そこで編集とテストを行った結果を <c>Samples~</c> へ書き戻す。
/// </summary>
/// <remarks>
///     <para>
///         **これはワークスペース側の開発用ツールであり、パッケージには入れない。**
///         利用者はUPM経由でFrameworkを導入し、Package Manager の <c>Samples &gt; Import</c> から
///         サンプルを取り込む。その経路はUnityが持っているため、パッケージが取り込み機能を持つ必要が無い。
///     </para>
///     <para>
///         このワークスペースだけは Framework を <c>Assets/</c> 直下へ submodule として置いているため、
///         UPM のサンプル取り込みが現れない。**開発中に Samples~ を動かして確認する手段が無い**ので、
///         その穴だけをワークスペース側で埋める。
///     </para>
/// </remarks>
public sealed class SymphonySampleImporter : EditorWindow
{
    private const string FRAMEWORK_PATH = "Assets/SymphonyFrameWork";
    private const string PACKAGE_JSON_PATH = FRAMEWORK_PATH + "/package.json";
    private const string SAMPLES_ROOT = FRAMEWORK_PATH + "/Samples~";
    private const string DESTINATION_ROOT = "Assets/Samples/Symphony Framework";
    private const string SYNC_RECORD_ROOT = "Library/SymphonySamples";
    private const string AUTO_IMPORT_PREF_KEY = "SymphonySampleImporter.AutoImport";

    private List<SampleEntry> _samples = new();
    private Vector2 _scroll;

    [MenuItem("Tools/" + nameof(SymphonySampleImporter))]
    public static void ShowWindow()
    {
        SymphonySampleImporter window = GetWindow<SymphonySampleImporter>();
        window.titleContent = new GUIContent("Symphony Samples");
        window.Show();
    }

    private void OnEnable() => Reload();

    private void OnFocus() => Reload();

    private void OnGUI()
    {
        EditorGUILayout.HelpBox(
            "ワークスペース専用の開発用ツールです。"
            + "UPMで導入した利用者は Package Manager の Samples > Import を使います。",
            MessageType.Info);

        bool autoImport = EditorPrefs.GetBool(AUTO_IMPORT_PREF_KEY, false);
        bool newAutoImport = EditorGUILayout.ToggleLeft(
            "Editor起動時に未取り込みのサンプルを自動で取り込む", autoImport);
        if (newAutoImport != autoImport) { EditorPrefs.SetBool(AUTO_IMPORT_PREF_KEY, newAutoImport); }

        using (new EditorGUILayout.HorizontalScope())
        {
            if (GUILayout.Button("未取り込みを全て取り込む")) { ImportAll(); }
            if (GUILayout.Button("シーンをBuild Settingsへ登録")) { RegisterScenesWithDialog(); }
        }

        EditorGUILayout.Space();

        if (_samples.Count == 0)
        {
            EditorGUILayout.HelpBox($"{PACKAGE_JSON_PATH} からサンプル宣言を読めませんでした。", MessageType.Warning);
            return;
        }

        _scroll = EditorGUILayout.BeginScrollView(_scroll);
        foreach (SampleEntry sample in _samples)
        {
            using (new EditorGUILayout.VerticalScope(EditorStyles.helpBox))
            {
                EditorGUILayout.LabelField(sample.DisplayName, EditorStyles.boldLabel);
                EditorGUILayout.LabelField(sample.Description, EditorStyles.wordWrappedMiniLabel);
                EditorGUILayout.LabelField(GetStateLabel(sample.State));

                using (new EditorGUILayout.HorizontalScope())
                {
                    DrawImportButton(sample);
                    DrawExportButton(sample);
                }
            }
        }

        EditorGUILayout.EndScrollView();
    }

    /// <summary>
    ///     package.json の宣言と、現在の取り込み状態を読み直す。
    /// </summary>
    private void Reload() => _samples = ReadSamples();

    /// <summary>
    ///     未取り込みのサンプルをまとめて取り込む。
    /// </summary>
    /// <remarks> 取り込み済みは上書きしない。編集した内容を黙って消さないため。 </remarks>
    private void ImportAll()
    {
        int removed = RemoveOtherVersions(ReadVersion());
        int imported = 0;
        foreach (SampleEntry sample in _samples.Where(sample => !sample.IsImported))
        {
            if (TryImport(sample, overwrite: false)) { imported++; }
        }

        AssetDatabase.Refresh();
        Reload();
        EditorUtility.DisplayDialog(
            "Symphony Samples",
            $"{imported}件のサンプルを取り込みました。"
            + (removed > 0 ? $"\n別バージョンのフォルダを{removed}件削除しました。" : string.Empty),
            "OK");
    }

    /// <summary>
    ///     取り込みボタンを描く。正本がまだ無いサンプルは、空のフォルダから作り始める。
    /// </summary>
    /// <param name="sample"> 対象のサンプル。 </param>
    private void DrawImportButton(SampleEntry sample)
    {
        bool hasPackage = Directory.Exists(sample.Pair.PackagePath);
        if (!hasPackage && !sample.IsImported)
        {
            if (GUILayout.Button("空のフォルダを作る"))
            {
                Directory.CreateDirectory(sample.Pair.AssetsPath);
                AssetDatabase.Refresh();
                Reload();
            }

            return;
        }

        using (new EditorGUI.DisabledScope(!hasPackage || sample.State == SampleStateEnum.InSync))
        {
            if (GUILayout.Button("Samples~ から取り込む")) { ImportWithConfirmation(sample); }
        }
    }

    /// <summary>
    ///     書き戻しボタンを描く。
    /// </summary>
    /// <param name="sample"> 対象のサンプル。 </param>
    private void DrawExportButton(SampleEntry sample)
    {
        bool canExport = sample.State is SampleStateEnum.EditedInAssets or SampleStateEnum.Conflicted;
        using (new EditorGUI.DisabledScope(!canExport))
        {
            if (GUILayout.Button("Samples~ へ書き戻す")) { ExportWithConfirmation(sample); }
        }
    }

    /// <summary>
    ///     1件を取り込む。Assets側の編集が消える場合だけ確認する。
    /// </summary>
    /// <param name="sample"> 取り込むサンプル。 </param>
    private void ImportWithConfirmation(SampleEntry sample)
    {
        // 別バージョンが残ると、同じ型が重複してコンパイルできなくなる。
        // 整理は編集を今のフォルダへ移すことがあるため、状態は整理のあとに読み直す。
        RemoveOtherVersions(ReadVersion());
        bool losesEdits = sample.Pair.GetState() is SampleStateEnum.EditedInAssets or SampleStateEnum.Conflicted;
        if (losesEdits
            && !EditorUtility.DisplayDialog(
                "サンプルの上書き",
                $"'{sample.DisplayName}' のAssets側の変更は、まだ Samples~ へ書き戻されていません。破棄して取り込み直しますか？",
                "破棄して取り込む",
                "キャンセル"))
        {
            AssetDatabase.Refresh();
            Reload();
            return;
        }

        TryImport(sample, overwrite: true);
        AssetDatabase.Refresh();
        Reload();
    }

    /// <summary>
    ///     1件を <c>Samples~</c> へ書き戻す。正本側の変更が消える可能性がある場合だけ確認する。
    /// </summary>
    /// <param name="sample"> 書き戻すサンプル。 </param>
    private void ExportWithConfirmation(SampleEntry sample)
    {
        if (sample.State == SampleStateEnum.Conflicted
            && !EditorUtility.DisplayDialog(
                "Samples~ の上書き",
                $"'{sample.DisplayName}' は Samples~ 側も変わっている可能性があります。Assets側の内容で置き換えますか？",
                "置き換える",
                "キャンセル"))
        {
            return;
        }

        // 保存していないシーンは、書き戻しても古い内容のままになる。
        if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) { return; }

        AssetDatabase.SaveAssets();

        try
        {
            sample.Pair.Export();
            Debug.Log(
                $"[{nameof(SymphonySampleImporter)}] Samples~ へ書き戻しました。 path: '{sample.Pair.PackagePath}'");
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
        {
            Debug.LogError(
                $"[{nameof(SymphonySampleImporter)}] 書き戻しに失敗しました。 "
                + $"path: '{sample.Pair.PackagePath}', reason: '{exception.Message}'");
        }

        Reload();
    }

    /// <summary>
    ///     状態を画面の文言へ変える。
    /// </summary>
    /// <param name="state"> 正本と作業用コピーの関係。 </param>
    /// <returns> 画面に出す文言。 </returns>
    private static string GetStateLabel(SampleStateEnum state) => state switch
    {
        SampleStateEnum.NotImported => "未取り込み",
        SampleStateEnum.InSync => "取り込み済み（Samples~ と同じ）",
        SampleStateEnum.EditedInAssets => "Assets側に、書き戻していない変更があります",
        SampleStateEnum.ChangedInPackage => "Samples~ 側が新しくなっています",
        _ => "Assets側と Samples~ 側の内容が違います",
    };

    /// <summary>
    ///     取り込み済みサンプルのシーンをBuild Settingsへ追加する。
    /// </summary>
    /// <remarks>
    ///     **取り込みとは別の操作にしている。** Scene Loader と Scene Block のサンプルは
    ///     シーンが登録されていないと動かないが、Build Settings の変更は `SceneListEnum` の
    ///     再生成を伴うため、コピーの副作用にしない。
    /// </remarks>
    private static void RegisterScenesWithDialog()
    {
        if (!Directory.Exists(DESTINATION_ROOT))
        {
            EditorUtility.DisplayDialog("Symphony Samples", "取り込み済みのサンプルがありません。", "OK");
            return;
        }

        HashSet<string> registered = new(
            EditorBuildSettings.scenes.Select(scene => scene.path),
            StringComparer.Ordinal);
        List<EditorBuildSettingsScene> scenes = new(EditorBuildSettings.scenes);
        int added = 0;

        foreach (string scenePath in Directory
                     .GetFiles(DESTINATION_ROOT, "*.unity", SearchOption.AllDirectories)
                     .Select(path => path.Replace('\\', '/'))
                     .OrderBy(path => path, StringComparer.Ordinal))
        {
            if (!registered.Add(scenePath)) { continue; }

            scenes.Add(new EditorBuildSettingsScene(scenePath, enabled: true));
            added++;
        }

        if (added > 0) { EditorBuildSettings.scenes = scenes.ToArray(); }

        EditorUtility.DisplayDialog("Symphony Samples", $"{added}件のシーンを追加しました。", "OK");
    }

    /// <summary>
    ///     サンプル1件をコピーする。
    /// </summary>
    /// <param name="sample"> 取り込むサンプル。 </param>
    /// <param name="overwrite"> 取り込み済みフォルダを削除して置き換える場合はtrue。 </param>
    /// <returns> コピーした場合はtrue。 </returns>
    private static bool TryImport(SampleEntry sample, bool overwrite)
    {
        // 一覧を読んだ後に、別バージョンの編集が移されていることがある。今のフォルダの有無で判断する。
        if (!overwrite && Directory.Exists(sample.Pair.AssetsPath)) { return false; }

        // package.json へ宣言しただけの新しいサンプルは、正本がまだ無い。
        if (!Directory.Exists(sample.Pair.PackagePath)) { return false; }

        try
        {
            sample.Pair.Import();
            return true;
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
        {
            Debug.LogWarning(
                $"[{nameof(SymphonySampleImporter)}] コピーに失敗しました。 "
                + $"source: '{sample.Pair.PackagePath}', destination: '{sample.Pair.AssetsPath}', "
                + $"reason: '{exception.Message}'");
            return false;
        }
    }

    /// <summary>
    ///     package.json の version を読む。
    /// </summary>
    /// <returns> バージョン文字列。読めない場合はnull。 </returns>
    private static string ReadVersion()
    {
        if (!File.Exists(PACKAGE_JSON_PATH)) { return null; }

        try
        {
            PackageManifest manifest =
                JsonConvert.DeserializeObject<PackageManifest>(File.ReadAllText(PACKAGE_JSON_PATH));
            return string.IsNullOrWhiteSpace(manifest?.Version) ? null : manifest.Version;
        }
        catch (JsonException) { return null; }
    }

    /// <summary>
    ///     現在のバージョン以外の取り込み済みフォルダを削除する。
    /// </summary>
    /// <param name="currentVersion"> 残すバージョン。nullなら何も削除しない。 </param>
    /// <returns> 削除したフォルダの数。 </returns>
    /// <remarks>
    ///     **バージョンを上げると、旧バージョンと新バージョンのサンプルが同じ型を定義して
    ///     コンパイルが壊れる。** 壊れるとドメインリロードが起きず、この取り込みも走らないため、
    ///     新しいバージョンを取り込む前に古いフォルダを消す。
    ///     書き戻していない編集があるサンプルは、消さずに現在のバージョンのフォルダへ移す。
    /// </remarks>
    private static int RemoveOtherVersions(string currentVersion)
    {
        if (string.IsNullOrWhiteSpace(currentVersion) || !Directory.Exists(DESTINATION_ROOT)) { return 0; }

        int removed = 0;
        foreach (string directoryPath in Directory.GetDirectories(DESTINATION_ROOT))
        {
            string name = Path.GetFileName(directoryPath);
            if (string.Equals(name, currentVersion, StringComparison.Ordinal)) { continue; }

            try
            {
                if (!TryRescueEdits(directoryPath)) { continue; }

                Directory.Delete(directoryPath, recursive: true);

                // フォルダのmetaが残るとUnityが空フォルダとして復元する。
                string folderMetaPath = directoryPath + ".meta";
                if (File.Exists(folderMetaPath)) { File.Delete(folderMetaPath); }

                removed++;
                Debug.Log(
                    $"[{nameof(SymphonySampleImporter)}] 別バージョンのサンプルを削除しました。 path: '{directoryPath}'");
            }
            catch (Exception exception)
            {
                Debug.LogWarning(
                    $"[{nameof(SymphonySampleImporter)}] 別バージョンのサンプルを削除できませんでした。 "
                    + $"path: '{directoryPath}', reason: '{exception.Message}'");
            }
        }

        return removed;
    }

    /// <summary>
    ///     別バージョンのフォルダにある、書き戻していない編集を現在のバージョンのフォルダへ移す。
    /// </summary>
    /// <param name="versionDirectory"> 別バージョンのフォルダ。 </param>
    /// <returns> フォルダを消してよい場合はtrue。移せない編集が残っている場合はfalse。 </returns>
    private static bool TryRescueEdits(string versionDirectory)
    {
        bool canDelete = true;

        foreach (SampleEntry sample in ReadSamples())
        {
            string oldPath = Path.Combine(versionDirectory, sample.DisplayName);
            SampleStateEnum state = CreatePair(sample.Pair.PackagePath, oldPath).GetState();

            if (state is not (SampleStateEnum.EditedInAssets or SampleStateEnum.Conflicted)) { continue; }

            if (sample.IsImported)
            {
                canDelete = false;
                Debug.LogError(
                    $"[{nameof(SymphonySampleImporter)}] 書き戻していない編集があるため、別バージョンのサンプルを残しました。"
                    + $"不要なら手で消してください。 path: '{oldPath}'");
                continue;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(sample.Pair.AssetsPath));
            Directory.Move(oldPath, sample.Pair.AssetsPath);
            Debug.Log(
                $"[{nameof(SymphonySampleImporter)}] 書き戻していない編集を移しました。 path: '{sample.Pair.AssetsPath}'");
        }

        return canDelete;
    }

    /// <summary>
    ///     正本と作業用コピーの組を作る。
    /// </summary>
    /// <remarks>
    ///     同期の記録は正本の場所で区別する。バージョンを上げて作業用コピーの場所が変わっても、編集の有無を判定できる。
    /// </remarks>
    /// <param name="packagePath"> 正本のフォルダ。 </param>
    /// <param name="assetsPath"> 作業用コピーのフォルダ。 </param>
    /// <returns> サンプル1件の組。 </returns>
    private static SampleFolderPair CreatePair(string packagePath, string assetsPath) => new(
        packagePath,
        assetsPath,
        Path.Combine(SYNC_RECORD_ROOT, Path.GetFileName(packagePath) + ".txt"));

    /// <summary>
    ///     package.json の <c>samples</c> 宣言を読む。
    /// </summary>
    /// <returns> 宣言順のサンプル一覧。読めない場合は空。 </returns>
    private static List<SampleEntry> ReadSamples()
    {
        if (!File.Exists(PACKAGE_JSON_PATH)) { return new List<SampleEntry>(); }

        try
        {
            PackageManifest manifest =
                JsonConvert.DeserializeObject<PackageManifest>(File.ReadAllText(PACKAGE_JSON_PATH));
            if (manifest?.Samples == null) { return new List<SampleEntry>(); }

            string version = string.IsNullOrWhiteSpace(manifest.Version) ? "0.0.0" : manifest.Version;
            List<SampleEntry> samples = new(manifest.Samples.Count);

            foreach (SampleManifestEntry entry in manifest.Samples)
            {
                if (entry == null
                    || string.IsNullOrWhiteSpace(entry.DisplayName)
                    || string.IsNullOrWhiteSpace(entry.Path))
                {
                    continue;
                }

                // 宣言が Samples~ の外を指していたらコピー先を作らない。package.json は人が書くため。
                string sourcePath = Path.GetFullPath(Path.Combine(FRAMEWORK_PATH, entry.Path));
                string samplesRoot = Path.GetFullPath(SAMPLES_ROOT) + Path.DirectorySeparatorChar;
                if (!sourcePath.StartsWith(samplesRoot, StringComparison.OrdinalIgnoreCase)) { continue; }

                string destinationPath = $"{DESTINATION_ROOT}/{version}/{entry.DisplayName}";
                samples.Add(new SampleEntry(
                    entry.DisplayName,
                    entry.Description,
                    CreatePair(sourcePath, destinationPath)));
            }

            return samples;
        }
        catch (JsonException exception)
        {
            Debug.LogWarning(
                $"[{nameof(SymphonySampleImporter)}] package.jsonを解析できませんでした。 "
                + $"reason: '{exception.Message}'");
            return new List<SampleEntry>();
        }
    }

    /// <summary>
    ///     Editor起動時の自動取り込み。
    /// </summary>
    [InitializeOnLoad]
    private static class AutoImporter
    {
        static AutoImporter()
        {
            if (!EditorPrefs.GetBool(AUTO_IMPORT_PREF_KEY, false)) { return; }

            // AssetDatabaseが使える状態になってから走らせる。
            EditorApplication.delayCall += ImportMissing;
        }

        private static void ImportMissing()
        {
            int removed = RemoveOtherVersions(ReadVersion());
            int imported = 0;
            foreach (SampleEntry sample in ReadSamples().Where(sample => !sample.IsImported))
            {
                if (TryImport(sample, overwrite: false)) { imported++; }
            }

            if (imported == 0 && removed == 0) { return; }

            AssetDatabase.Refresh();
            Debug.Log($"[{nameof(SymphonySampleImporter)}] {imported}件のサンプルを自動で取り込みました。");
        }
    }

    /// <summary> 取り込み対象1件。 </summary>
    private sealed class SampleEntry
    {
        public SampleEntry(
            string displayName,
            string description,
            SampleFolderPair pair)
        {
            DisplayName = displayName;
            Description = description;
            Pair = pair;
            State = pair.GetState();
        }

        public string DisplayName { get; }
        public string Description { get; }
        public SampleFolderPair Pair { get; }

        /// <summary> 一覧を読んだ時点の状態。 </summary>
        public SampleStateEnum State { get; }
        public bool IsImported => State != SampleStateEnum.NotImported;
    }

    /// <summary> package.json のうち、このツールが読む項目。 </summary>
    private sealed class PackageManifest
    {
        [JsonProperty("version")]
        public string Version { get; private set; }

        [JsonProperty("samples")]
        public List<SampleManifestEntry> Samples { get; private set; }
    }

    /// <summary> package.json の samples 1件。 </summary>
    private sealed class SampleManifestEntry
    {
        [JsonProperty("displayName")]
        public string DisplayName { get; private set; }

        [JsonProperty("description")]
        public string Description { get; private set; }

        [JsonProperty("path")]
        public string Path { get; private set; }
    }
}

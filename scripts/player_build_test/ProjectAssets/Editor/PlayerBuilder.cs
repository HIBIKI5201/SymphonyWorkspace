using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;

using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;

using UnityEngine;
using UnityEngine.SceneManagement;

namespace PlayerBuildTest.Editor
{
    /// <summary>
    ///     ビルドテスト用プロジェクトの準備と、Playerのビルドを行う。
    /// </summary>
    /// <remarks>
    ///     <c>scripts/player_build_test.py</c> が <c>-executeMethod</c> で呼ぶ。
    ///     失敗したときは例外を投げ、バッチモードのUnityを終了コード1で終わらせる。
    /// </remarks>
    public static class PlayerBuilder
    {
        #region 外部向けAPI

        /// <summary>
        ///     Player SettingsとFrameworkの設定を整える。
        /// </summary>
        /// <remarks>
        ///     入力方式の変更はEditorの再起動後に効くため、ビルドとは別の起動で呼ぶ。
        /// </remarks>
        public static void Prepare()
        {
            PlayerSettings.companyName = "SymphonyWorkspace";
            PlayerSettings.productName = PRODUCT_NAME;
            PlayerSettings.runInBackground = true;
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            SetProperty(
                AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/ProjectSettings.asset")[0],
                "activeInputHandler",
                property => property.intValue = INPUT_SYSTEM_ONLY);

            // 新規導入ではすべてのモジュールが無効なため、セットアップで全選択した状態にする。
            UnityEngine.Object features = LoadConfig("FeatureConfig");
            using (SerializedObject serializedFeatures = new(features))
            {
                SerializedProperty property = serializedFeatures.GetIterator();
                while (property.NextVisible(true))
                {
                    if (property.propertyType == SerializedPropertyType.Boolean) { property.boolValue = true; }
                }

                serializedFeatures.ApplyModifiedPropertiesWithoutUndo();
            }

            EditorUtility.SetDirty(features);

            // 既定のPlayerPrefsではなくファイルを選び、設定がPlayerで読めたことを保存先で見分ける。
            Type loaderType = FindType("SymphonyFramework.ManuscriptModule.JsonUtilityFileLoaderStrategy");
            SetProperty(
                LoadConfig("SaveDataConfig"),
                "_loader",
                property => property.managedReferenceValue = Activator.CreateInstance(loaderType, true));

            AssetDatabase.SaveAssets();
            Debug.Log("[PlayerBuildTest] 準備が終わりました。");
        }

        /// <summary>
        ///     計画に書かれた構成を順にビルドし、1件ごとに結果を書く。
        /// </summary>
        public static void Build()
        {
            BuildPlan plan = JsonUtility.FromJson<BuildPlan>(File.ReadAllText(ReadOption(PLAN_OPTION)));
            string[] scenes = CreateScenes();
            BuildResults results = new();

            foreach (BuildEntry entry in plan.entries)
            {
                Debug.Log($"[PlayerBuildTest] {entry.name} を始めます。");
                results.entries.Add(RunEntry(entry, scenes));

                // 途中でEditorが落ちても、終わった構成の結果を残す。
                WriteResults(plan.resultPath, results);
            }
        }

        #endregion

        #region 内部処理

        private const string PRODUCT_NAME = "PlayerBuildTest";
        private const string PLAN_OPTION = "-playerBuildPlan";
        private const string GENERATED_PATH = "Assets/Generated";
        private const string BROKEN_UXML_NAME = "Broken.uxml";
        private const int INPUT_SYSTEM_ONLY = 1;

        /// <summary>
        ///     1つの構成を実行する。例外はその構成の失敗として返し、残りの構成を止めない。
        /// </summary>
        private static BuildResultEntry RunEntry(BuildEntry entry, string[] scenes)
        {
            try
            {
                return entry.expectsValidationFailure
                    ? RunValidationFailure(entry, scenes)
                    : RunBuild(entry, scenes);
            }
            catch (Exception exception)
            {
                Debug.LogException(exception);
                return new BuildResultEntry { name = entry.name, errors = new[] { exception.ToString() } };
            }
        }

        /// <summary>
        ///     書いている途中で止められても、読む側へ半端なJSONを渡さないよう、書き終えてから置き換える。
        /// </summary>
        private static void WriteResults(string path, BuildResults results)
        {
            string temporaryPath = path + ".tmp";
            File.WriteAllText(temporaryPath, JsonUtility.ToJson(results, true));
            if (File.Exists(path)) { File.Replace(temporaryPath, path, null); }
            else { File.Move(temporaryPath, path); }
        }

        /// <summary>
        ///     1つの構成をビルドする。
        /// </summary>
        private static BuildResultEntry RunBuild(BuildEntry entry, string[] scenes)
        {
            NamedBuildTarget target = NamedBuildTarget.Standalone;
            PlayerSettings.SetScriptingBackend(
                target,
                entry.isIl2cpp ? ScriptingImplementation.IL2CPP : ScriptingImplementation.Mono2x);

            BuildPlayerOptions options = new()
            {
                scenes = scenes,
                locationPathName = entry.outputPath,
                target = BuildTarget.StandaloneWindows64,
                targetGroup = BuildTargetGroup.Standalone,
                options = entry.isDevelopment ? BuildOptions.Development : BuildOptions.None,
                extraScriptingDefines = entry.defines,
            };

            List<string> errors = new();
            void ErrorHandler(string message, string stackTrace, LogType type)
            {
                if (type is LogType.Error or LogType.Exception or LogType.Assert) { errors.Add(message); }
            }

            BuildResultEntry result = new() { name = entry.name };
            Application.logMessageReceived += ErrorHandler;
            try
            {
                BuildReport report = BuildPipeline.BuildPlayer(options);
                result.succeeded = report.summary.result == BuildResult.Succeeded;
                result.seconds = report.summary.totalTime.TotalSeconds;
                result.sizeBytes = (long)report.summary.totalSize;
                result.warningCount = report.summary.totalWarnings;
                errors.AddRange(report.steps
                    .SelectMany(step => step.messages)
                    .Where(message => message.type is LogType.Error or LogType.Exception)
                    .Select(message => message.content));
            }
            finally
            {
                Application.logMessageReceived -= ErrorHandler;
            }

            result.errors = errors.Distinct().ToArray();
            return result;
        }

        /// <summary>
        ///     Validate On Buildを有効にし、GUIDを壊したUXMLでビルドが止まることを確かめる。
        /// </summary>
        private static BuildResultEntry RunValidationFailure(BuildEntry entry, string[] scenes)
        {
            string stylePath = $"{GENERATED_PATH}/Broken.uss";
            string documentPath = $"{GENERATED_PATH}/{BROKEN_UXML_NAME}";
            Type configType = FindType("SymphonyFramework.Editor.BuildValidationConfig");
            PropertyInfo instanceProperty = configType
                .GetProperty("instance", BindingFlags.Public | BindingFlags.Static | BindingFlags.FlattenHierarchy)
                ?? throw new InvalidOperationException(
                    $"{configType.Name} に 'instance' がありません。改名した場合は PlayerBuilder.cs も直してください。");
            UnityEngine.Object config = (UnityEngine.Object)instanceProperty.GetValue(null);

            try
            {
                File.WriteAllText(stylePath, ".probe { width: 1px; }\n");
                AssetDatabase.ImportAsset(stylePath);
                File.WriteAllText(
                    documentPath,
                    "<ui:UXML xmlns:ui=\"UnityEngine.UIElements\">\n"
                    + $"    <Style src=\"project://database/{stylePath}?fileID=7433441132597879392"
                    + "&amp;guid=00000000000000000000000000000001&amp;type=3#Broken\" />\n"
                    + "    <ui:VisualElement name=\"probe\" />\n"
                    + "</ui:UXML>\n");
                AssetDatabase.ImportAsset(documentPath);
                SetProperty(config, "_uxmlValidateOnBuild", property => property.boolValue = true);

                BuildResultEntry build = RunBuild(entry, scenes);
                bool isStoppedByValidation = !build.succeeded
                    && build.errors.Any(message => message.Contains(BROKEN_UXML_NAME));
                return new BuildResultEntry
                {
                    name = entry.name,
                    succeeded = isStoppedByValidation,
                    seconds = build.seconds,
                    errors = isStoppedByValidation
                        ? Array.Empty<string>()
                        : build.errors
                            .Prepend($"{BROKEN_UXML_NAME} の不備でビルドが止まりませんでした。")
                            .ToArray(),
                };
            }
            finally
            {
                SetProperty(config, "_uxmlValidateOnBuild", property => property.boolValue = false);
                AssetDatabase.DeleteAsset(documentPath);
                AssetDatabase.DeleteAsset(stylePath);
            }
        }

        /// <summary>
        ///     確認用のシーンを作り直す。
        /// </summary>
        /// <returns> ビルドへ含めるシーンのパス。先頭が最初に開くシーン。 </returns>
        private static string[] CreateScenes()
        {
            Directory.CreateDirectory(GENERATED_PATH);
            string mainPath = $"{GENERATED_PATH}/MainScene.unity";
            string injectedPath = $"{GENERATED_PATH}/{PlayerProbe.INJECTED_SCENE_NAME}.unity";

            Scene mainScene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);
            AutoRegisterTarget target = new GameObject(nameof(AutoRegisterTarget)).AddComponent<AutoRegisterTarget>();
            SymphonyFramework.PartituraModule.Component registration =
                target.gameObject.AddComponent<SymphonyFramework.PartituraModule.Component>();
            SetProperty(registration, "_target", property => property.objectReferenceValue = target);
            new GameObject(nameof(PlayerProbe)).AddComponent<PlayerProbe>();
            SaveScene(mainScene, mainPath);

            Scene injectedScene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            new GameObject(nameof(InjectedRoot)).AddComponent<InjectedRoot>();
            SaveScene(injectedScene, injectedPath);

            return new[] { mainPath, injectedPath };
        }

        private static void SaveScene(Scene scene, string path)
        {
            if (!EditorSceneManager.SaveScene(scene, path))
            {
                throw new InvalidOperationException($"シーンを保存できませんでした: {path}");
            }
        }

        private static UnityEngine.Object LoadConfig(string typeName)
        {
            string path = AssetDatabase.FindAssets($"t:{typeName}", new[] { "Assets" })
                .Select(AssetDatabase.GUIDToAssetPath)
                .FirstOrDefault()
                ?? throw new InvalidOperationException($"{typeName} のアセットがありません。");
            return AssetDatabase.LoadMainAssetAtPath(path);
        }

        /// <summary>
        ///     internalな型を名前で探す。見つからなければ改名とみなして失敗させる。
        /// </summary>
        private static Type FindType(string fullName) =>
            AppDomain.CurrentDomain.GetAssemblies()
                .Select(assembly => assembly.GetType(fullName))
                .FirstOrDefault(type => type != null)
            ?? throw new InvalidOperationException(
                $"型 '{fullName}' がありません。改名した場合は PlayerBuilder.cs も直してください。");

        private static void SetProperty(
            UnityEngine.Object target,
            string propertyName,
            Action<SerializedProperty> apply)
        {
            using SerializedObject serializedObject = new(target);
            SerializedProperty property = serializedObject.FindProperty(propertyName)
                ?? throw new InvalidOperationException(
                    $"{target.GetType().Name} に '{propertyName}' がありません。改名した場合は PlayerBuilder.cs も直してください。");
            apply(property);
            serializedObject.ApplyModifiedPropertiesWithoutUndo();
            EditorUtility.SetDirty(target);
        }

        private static string ReadOption(string option)
        {
            string[] arguments = Environment.GetCommandLineArgs();
            int index = Array.IndexOf(arguments, option);
            if (index < 0 || arguments.Length <= index + 1)
            {
                throw new ArgumentException($"引数 '{option}' がありません。");
            }

            return arguments[index + 1];
        }

        /// <summary> Pythonが書く計画。フィールド名はJSONのキーになる。 </summary>
        [Serializable]
        private sealed class BuildPlan
        {
            public string resultPath = string.Empty;
            public BuildEntry[] entries = Array.Empty<BuildEntry>();
        }

        /// <summary> ビルドする1つの構成。 </summary>
        [Serializable]
        private sealed class BuildEntry
        {
            public string name = string.Empty;
            public string outputPath = string.Empty;
            public bool isIl2cpp;
            public bool isDevelopment;
            public bool expectsValidationFailure;
            public string[] defines = Array.Empty<string>();
        }

        /// <summary> Pythonが読む結果。 </summary>
        [Serializable]
        private sealed class BuildResults
        {
            public List<BuildResultEntry> entries = new();
        }

        /// <summary> 1つの構成の結果。 </summary>
        [Serializable]
        private sealed class BuildResultEntry
        {
            public string name = string.Empty;
            public bool succeeded;
            public double seconds;
            public long sizeBytes;
            public int warningCount;
            public string[] errors = Array.Empty<string>();
        }

        #endregion
    }
}

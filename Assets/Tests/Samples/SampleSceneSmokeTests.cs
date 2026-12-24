#if UNITY_EDITOR
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;

using NUnit.Framework;

using UnityEditor.SceneManagement;

using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace SymphonyWorkspace.Samples.Tests
{
    /// <summary>
    ///     取り込み済みのサンプルシーンをPlay Modeで開き、エラーを出さずに動き始めることを検証する。
    /// </summary>
    /// <remarks>
    ///     対象は<c>Tools/SymphonySampleImporter</c>で取り込んだものだけ。1件も無ければスキップする。
    /// </remarks>
    public sealed class SampleSceneSmokeTests
    {
        private const string SAMPLES_ROOT = "Assets/Samples/Symphony Framework";

        /// <summary> 初期化の途中で起きる非同期の失敗も拾えるだけの時間。 </summary>
        private const float RUN_SECONDS = 1f;

        /// <summary> シーンを開いて一定時間動かし、エラーログと例外が出ないことを確かめる。 </summary>
        /// <param name="path"> シーンのパス。1件も取り込んでいなければ空文字。 </param>
        [UnityTest]
        public IEnumerator SampleScene_Played_LogsNoError([ValueSource(nameof(ScenePaths))] string path)
        {
            if (path.Length == 0)
            {
                Assert.Ignore("サンプルが取り込まれていません。Tools/SymphonySampleImporter から取り込んでください。");
            }

            // エラーログと例外が出ると、テストランナーがこのテストを失敗にする。
            yield return EditorSceneManager.LoadSceneAsyncInPlayMode(
                path,
                new LoadSceneParameters(LoadSceneMode.Single));
            yield return new WaitForSecondsRealtime(RUN_SECONDS);

            Assert.That(SceneManager.GetSceneByPath(path).isLoaded, Is.True);
        }

        /// <summary> サンプルの入口になるシーンを集める。 </summary>
        /// <returns> シーンのパス。無ければ空文字を1件。 </returns>
        private static IEnumerable<string> ScenePaths()
        {
            string[] paths = Directory.Exists(SAMPLES_ROOT)
                ? Directory.GetFiles(SAMPLES_ROOT, "*.unity", SearchOption.AllDirectories)
                    .Select(path => path.Replace('\\', '/'))
                    .Where(IsEntryScene)
                    .OrderBy(path => path, System.StringComparer.Ordinal)
                    .ToArray()
                : System.Array.Empty<string>();

            return paths.Length == 0 ? new[] { string.Empty } : paths;
        }

        /// <summary> 追加ロード用の部品ではなく、単独で開くシーンかを返す。 </summary>
        /// <param name="path"> シーンのパス。 </param>
        /// <returns> ファイル名に<c>_</c>が無ければtrue。サンプルは部品のシーンだけを<c>名前_部品</c>と名付けている。 </returns>
        private static bool IsEntryScene(string path) =>
            !Path.GetFileNameWithoutExtension(path).Contains('_');
    }
}
#endif

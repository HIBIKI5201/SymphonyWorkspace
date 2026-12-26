using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;

using SymphonyFramework.AttaccaModule;
using SymphonyFramework.ManuscriptModule;
using SymphonyFramework.PartituraModule;
using SymphonyFramework.Utility;

using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.SceneManagement;

namespace PlayerBuildTest
{
    /// <summary>
    ///     ビルドしたPlayerの中でフレームワークを動かし、結果をJSONへ書いて終了する。
    /// </summary>
    /// <remarks>
    ///     <c>scripts/player_build_test.py</c> が2回起動する。1回目に保存し、2回目に読み込むことで、
    ///     再起動をまたぐ保存を確かめる。
    /// </remarks>
    public sealed class PlayerProbe : MonoBehaviour
    {
        #region 外部向けAPI

        /// <summary> Attaccaでロードするシーンの名前。 </summary>
        public const string INJECTED_SCENE_NAME = "InjectedScene";

        #endregion

        #region 内部処理

        private const string RESULT_OPTION = "-probeResult";
        private const string PHASE_OPTION = "-probePhase";
        private const string TOKEN_OPTION = "-probeToken";
        private const string BACKEND_OPTION = "-probeBackend";
        private const string DEVELOPMENT_OPTION = "-probeDevelopment";
        private const string DEBUG_TOOLS_OPTION = "-probeDebugTools";
        private const string SAVE_PHASE = "save";
        private const string HUD_LISTENER_NAME = "HUDShortcutListener";
        private const string HUD_DRAWER_NAME = "HUDDrawer";
        private const int DEFAULT_RETRY_COUNT = 3;
        private const int INPUT_WAIT_FRAMES = 5;
        private const byte REGISTRATION_GRACE_SECONDS = 5;

        private static readonly List<string> _messages = new();
        private static readonly List<string> _errors = new();
        private static readonly ProbeReport _report = new();
        private static string _resultPath;

        /// <summary>
        ///     最初のシーンより前からログを集める。終了処理中のエラーも拾うため、解除しない。
        /// </summary>
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void StartLogCapture() => Application.logMessageReceived += LogReceivedHandler;

        /// <summary>
        ///     すべての確認を順に実行して終了する。
        /// </summary>
        private async void Start()
        {
            try
            {
                _resultPath = ReadOption(RESULT_OPTION);
                await RunAsync(ReadOption(PHASE_OPTION), int.Parse(ReadOption(TOKEN_OPTION)));
                _report.completed = true;
            }
            catch (Exception exception)
            {
                // 引数の不足など、確認を始められない失敗もPythonへ伝える。
                Debug.LogException(exception);
            }

            WriteReport();
            Application.Quit(_report.completed && _report.checks.All(check => check.passed) ? 0 : 1);
        }

        private async Task RunAsync(string phase, int token)
        {
            if (phase == SAVE_PHASE)
            {
                await CheckAsync("ビルドの種類が指定どおり", CheckBuildKind);
                await CheckAsync("Componentの自動登録", CheckAutoRegistration);
                await CheckAsync("生成コードとリフレクションの注入結果が一致", CheckInjection);
                await CheckAsync("Attaccaのロードと自動注入", CheckSceneInjectionAsync);
                await CheckAsync("SymphonyTaskの待機・戻り値・例外", CheckSymphonyTaskAsync);
                await CheckAsync("フレームワークの通常ログの有無", CheckFrameworkLog);
                await CheckAsync("Debug HUDのショートカット", CheckDebugHudAsync);
                await CheckAsync("ファイルへの保存（Resources外の設定）", () => CheckSaveAsync(token));
            }
            else
            {
                await CheckAsync("再起動後の読み込み", () => CheckReloadAsync(token));
                await CheckAsync("破損したセーブデータの控えからの復元", () => CheckRecoveryAsync(token));
                await CheckAsync("セーブデータの削除", CheckDeleteAsync);
            }

            await CheckAsync("想定外のエラーログが無い", CheckNoErrors);
        }

        /// <summary>
        ///     1つの確認を実行し、例外を失敗として記録する。
        /// </summary>
        private async Task CheckAsync(string checkName, Func<Task> check)
        {
            // 途中で固まった場合に、どの確認で止まったかをファイルから読めるよう先に書く。
            _report.running = checkName;
            WriteReport();

            ProbeCheck result = new() { name = checkName };
            try
            {
                await check();
                result.passed = true;
            }
            catch (Exception exception)
            {
                result.detail = exception is ProbeFailedException ? exception.Message : exception.ToString();
            }

            _report.checks.Add(result);
            _report.running = string.Empty;
        }

        private Task CheckBuildKind()
        {
#if ENABLE_IL2CPP
            const string backend = "il2cpp";
#else
            const string backend = "mono";
#endif
            ExpectEqual(ReadOption(BACKEND_OPTION), backend, "スクリプティングバックエンド");
            ExpectEqual(ReadFlag(DEVELOPMENT_OPTION), Debug.isDebugBuild, "Development Buildか");
            return Task.CompletedTask;
        }

        private async Task CheckAutoRegistration()
        {
            AutoRegisterTarget expected = FindAnyObjectByType<AutoRegisterTarget>();
            bool isRegisteredAtStart = Partitura.TryGet(out AutoRegisterTarget actual);
            if (!isRegisteredAtStart)
            {
                // 遅れているだけか、登録されないのかで原因が違うため、反映された時点まで調べる。
                int startFrame = Time.frameCount;
                string startPhase = Time.inFixedTimeStep ? "FixedUpdateの段階" : "FixedUpdate以外の段階";
                actual = await Partitura.GetAsync<AutoRegisterTarget>(REGISTRATION_GRACE_SECONDS);
                throw new ProbeFailedException(
                    $"Startの時点で登録されていません。{Time.frameCount - startFrame}フレーム後に登録されました。"
                    + $"Startは{startPhase}で呼ばれています。");
            }

            Expect(expected == actual, "別のインスタンスが登録されています。");
        }

        private async Task CheckInjection()
        {
            // 自動登録の遅れを、注入の失敗として二重に報告しない。
            AutoRegisterTarget expected = await Partitura.GetAsync<AutoRegisterTarget>(REGISTRATION_GRACE_SECONDS);
            GeneratedService generated = Partitura.CreateInstance<GeneratedService>();
            (AutoRegisterTarget reflectedTarget, int reflectedCount) = ReflectionServiceOwner.Create();

            Expect(generated.Target == expected, "生成コードの経路で、登録済みの依存が渡されていません。");
            Expect(reflectedTarget == expected, "リフレクションの経路で、登録済みの依存が渡されていません。");
            ExpectEqual(DEFAULT_RETRY_COUNT, generated.RetryCount, "生成コードの経路の既定値");
            ExpectEqual(DEFAULT_RETRY_COUNT, reflectedCount, "リフレクションの経路の既定値");
        }

        private async Task CheckSceneInjectionAsync()
        {
            Expect(await Attacca.LoadAsync(INJECTED_SCENE_NAME), "シーンをロードできません。");
            Scene scene = SceneManager.GetSceneByName(INJECTED_SCENE_NAME);
            Expect(scene.isLoaded, "ロードの完了後に、シーンがロード済みになっていません。");

            InjectedRoot root = scene.GetRootGameObjects()
                .Select(rootObject => rootObject.GetComponent<InjectedRoot>())
                .First(component => component != null);
            Expect(root.Injected == Partitura.Get<AutoRegisterTarget>(), "シーンのルートへ注入されていません。");
            Expect(await Attacca.UnloadAsync(INJECTED_SCENE_NAME), "シーンをアンロードできません。");
        }

        private async Task CheckSymphonyTaskAsync()
        {
            ExpectEqual(42, await AddAfterFrameAsync(40, 2), "SymphonyTask<T>の戻り値");

            int[] results = await SymphonyTask.WhenAll(AddAfterFrameAsync(1, 1), AddAfterFrameAsync(2, 2));
            ExpectEqual(2, results[0], "WhenAllの1つ目");
            ExpectEqual(4, results[1], "WhenAllの2つ目");

            string message = null;
            try { await ThrowAfterFrameAsync(); }
            catch (InvalidOperationException exception) { message = exception.Message; }

            ExpectEqual("probe", message, "待機した側へ届く例外");

            bool isCanceled = false;
            try { await SymphonyTask.FromCanceled(); }
            catch (OperationCanceledException) { isCanceled = true; }

            Expect(isCanceled, "キャンセルがOperationCanceledExceptionとして届いていません。");
        }

        private static async SymphonyTask<int> AddAfterFrameAsync(int left, int right)
        {
            await UnityEngine.Awaitable.NextFrameAsync();
            return left + right;
        }

        private static async SymphonyTask ThrowAfterFrameAsync()
        {
            await UnityEngine.Awaitable.NextFrameAsync();
            throw new InvalidOperationException("probe");
        }

        private Task CheckFrameworkLog()
        {
            // 未登録の型の解除は、開発用のログだけを出してfalseを返す。
            Expect(!Partitura.Unregister<PlayerProbe>(), "未登録の型を解除できています。");
            bool hasLog = _messages.Any(message => message.Contains(nameof(PlayerProbe)));
            ExpectEqual(ReadFlag(DEBUG_TOOLS_OPTION), hasLog, "フレームワークの通常ログが出たか");
            return Task.CompletedTask;
        }

        private async Task CheckDebugHudAsync()
        {
            bool isExpected = ReadFlag(DEBUG_TOOLS_OPTION);
            ExpectEqual(isExpected, HasBehaviour(HUD_LISTENER_NAME), "ショートカットの監視があるか");
            Expect(!HasBehaviour(HUD_DRAWER_NAME), "入力の前からHUDが表示されています。");

            // ウィンドウが無くフォーカスも無い状態で、入力を受け付けさせる。
            InputSystem.settings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            Keyboard keyboard = InputSystem.AddDevice<Keyboard>("ProbeKeyboard");
            try
            {
                // 修飾キーを先に押してからPを押す。同時に押すと、押した順序を見る設定で反応しない。
                InputSystem.QueueStateEvent(keyboard, new KeyboardState(Key.LeftShift, Key.D));
                await WaitFramesAsync(INPUT_WAIT_FRAMES);
                InputSystem.QueueStateEvent(keyboard, new KeyboardState(Key.LeftShift, Key.D, Key.P));
                await WaitFramesAsync(INPUT_WAIT_FRAMES);
                Expect(keyboard.pKey.isPressed, "疑似入力がPlayerへ届いていません。");
                ExpectEqual(isExpected, HasBehaviour(HUD_DRAWER_NAME), "Shift + D + PでHUDが表示されたか");
            }
            finally
            {
                InputSystem.RemoveDevice(keyboard);
            }
        }

        private async Task CheckSaveAsync(int token)
        {
            // 前回の実行の残りを消し、保存値が無い状態から始める。
            await Manuscript.DeleteAsync<ProbeSaveData>();
            Expect(!Manuscript.Exists<ProbeSaveData>(), "削除の後に保存値が残っています。");

            LoadResult<ProbeSaveData> created = await Manuscript.LoadWithResultAsync<ProbeSaveData>();
            ExpectEqual(LoadStatusEnum.CreatedDefault, created.Status, "保存前の読み込みの経路");

            // 2回保存し、1つ前の値を控えへ残す。
            created.Data.Token = token - 1;
            await Manuscript.SaveAsync<ProbeSaveData>();
            Manuscript.Get<ProbeSaveData>().Token = token;
            await Manuscript.SaveAsync<ProbeSaveData>();

            // 既定のローダーはPlayerPrefsへ保存する。ファイルがあれば、Resourcesの外の設定を読めている。
            Expect(File.Exists(SaveFilePath), $"保存先のファイルがありません: {SaveFilePath}");
            Expect(File.Exists(SaveFilePath + ".bak"), "1つ前の保存値の控えがありません。");
        }

        private async Task CheckReloadAsync(int token)
        {
            LoadResult<ProbeSaveData> loaded = await Manuscript.LoadWithResultAsync<ProbeSaveData>();
            ExpectEqual(LoadStatusEnum.Loaded, loaded.Status, "読み込みの経路");
            ExpectEqual(token, loaded.Data.Token, "読み込んだ値");
        }

        private async Task CheckRecoveryAsync(int token)
        {
            File.WriteAllText(SaveFilePath, "{ broken");
            LoadResult<ProbeSaveData> recovered = await Manuscript.LoadWithResultAsync<ProbeSaveData>();
            ExpectEqual(LoadStatusEnum.RecoveredFromBackup, recovered.Status, "読み込みの経路");
            ExpectEqual(token - 1, recovered.Data.Token, "控えから復元した値");
        }

        private async Task CheckDeleteAsync()
        {
            await Manuscript.DeleteAsync<ProbeSaveData>();
            Expect(!Manuscript.Exists<ProbeSaveData>(), "削除の後に保存値が残っています。");
        }

        private Task CheckNoErrors()
        {
            Expect(_errors.Count == 0, string.Join("\n", _errors));
            return Task.CompletedTask;
        }

        private static string SaveFilePath => Path.Combine(
            Application.persistentDataPath,
            nameof(Manuscript),
            typeof(ProbeSaveData).FullName + ".json");

        private static bool HasBehaviour(string typeName) =>
            FindObjectsByType<MonoBehaviour>(FindObjectsInactive.Include, FindObjectsSortMode.None)
                .Any(behaviour => behaviour.GetType().Name == typeName);

        private static async Task WaitFramesAsync(int count)
        {
            for (int frame = 0; frame < count; frame++) { await UnityEngine.Awaitable.NextFrameAsync(); }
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

        private static bool ReadFlag(string option) => bool.Parse(ReadOption(option));

        private static void Expect(bool condition, string message)
        {
            if (!condition) { throw new ProbeFailedException(message); }
        }

        private static void ExpectEqual<T>(T expected, T actual, string label)
        {
            Expect(
                EqualityComparer<T>.Default.Equals(expected, actual),
                $"{label}: 期待は {expected}、実際は {actual} です。");
        }

        private static void LogReceivedHandler(string message, string stackTrace, LogType type)
        {
            _messages.Add(message);
            if (type is not (LogType.Error or LogType.Exception or LogType.Assert)) { return; }

            _errors.Add(message);
            if (!_report.completed) { return; }

            // 確認が終わった後のエラーは、どの確認にも含まれないため別に伝える。
            _report.lateErrors.Add(message);
            WriteReport();
        }

        private static void WriteReport()
        {
            if (string.IsNullOrEmpty(_resultPath)) { return; }

            // 書いている途中で止められても、読む側へ半端なJSONを渡さない。
            string temporaryPath = _resultPath + ".tmp";
            File.WriteAllText(temporaryPath, JsonUtility.ToJson(_report, true));
            if (File.Exists(_resultPath)) { File.Replace(temporaryPath, _resultPath, null); }
            else { File.Move(temporaryPath, _resultPath); }
        }

        /// <summary> 期待と違う結果を、想定外の例外と区別する。 </summary>
        private sealed class ProbeFailedException : Exception
        {
            internal ProbeFailedException(string message) : base(message) { }
        }

        /// <summary> Pythonが読む結果。フィールド名はJSONのキーになる。 </summary>
        [Serializable]
        private sealed class ProbeReport
        {
            public bool completed;
            public string running = string.Empty;
            public List<ProbeCheck> checks = new();
            public List<string> lateErrors = new();
        }

        /// <summary> 1つの確認の結果。 </summary>
        [Serializable]
        private sealed class ProbeCheck
        {
            public string name = string.Empty;
            public bool passed;
            public string detail = string.Empty;
        }

        #endregion
    }
}

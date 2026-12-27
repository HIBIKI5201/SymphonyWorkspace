"""00b-action-sample (#00-B 2Dアクションサンプル解説編) の素材（assets/）を作る。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from slide_kit import COLORS, SlideDeck

deck = SlideDeck(os.path.join(HERE, "assets"), "Symphony Framework #00-B ActionGameSample", accent=COLORS["TEAL"])

deck.title_slide(
    "title.png",
    "ActionGameSample 完全解説",
    "動く 2D アクションで学ぶ導入＆設計パターン",
    series="Symphony Framework 解説 #00-B",
)

deck.bullets_slide(
    "import_boot.png",
    "1. 導入＆最速起動（約 1 分）",
    [
        ("Package Manager から Import", "Samples タブ > Action Game Sample（CC0 自作素材）"),
        ("Setup で全 Runtime を ON", "Window > SymphonyFramework > Setup"),
        ("ActionGameSample を Play", "初回は画面ボタンで 5 シーンを自動登録して再 Play"),
        ("AudioMixer 未設定でも OK", "通常 AudioSource へ自動フォールバック"),
    ],
    footer="クリップ差替想定: clips/import_and_boot.mp4",
)

deck.table_slide(
    "five_scenes.png",
    "2. 5 シーン構成と Suite 共有",
    ["シーン / アセット", "役割", "ロード方法"],
    [
        ["ActionGameSample", "常駐入口（Controller・カメラ）", "最初から常駐"],
        ["ActionGameSample_Title", "タイトル・記録・音量スライダー", "Attacca 単体"],
        ["ActionGameSample_Hud", "残機・コイン・残り時間表示", "両 Suite で共有"],
        ["Stage1 / Stage2Asset", "Hud(0) → Stage(10) 依存定義", "SuiteAsset"],
    ],
    col_ratios=[0.36, 0.40, 0.24],
    note=("共有の仕組み", "Stage1・Stage2 どちらも Hud に Depends On"),
)

deck.code_slide(
    "enter_stage_code.png",
    "HUD を閉じないステージ切替",
    [
        "private async SymphonyTask EnterStageAsync(",
        "    SuiteAsset stage, CancellationToken token)",
        "{",
        "    await FadeAsync(1f, token);",
        "    StopWatch.Start(LOAD_STOPWATCH, $\"{stage.SuiteName} のロード\");",
        "    // 次を先にロードしてから前をアンロード",
        "    await Attacca.LoadAsync(stage, token: token);",
        "    if (_currentStage != null)",
        "        await Attacca.UnloadAsync(_currentStage, token: token);",
        "    _currentStage = stage;",
        "    StopWatch.Stop(LOAD_STOPWATCH);",
        "}",
    ],
    notes=[
        ("保持カウント", "Hud の保持が 0 にならず維持される"),
        ("クリップ想定", "clips/scene_hierarchy_suite.mp4"),
    ],
    hl={6, 8},
)

deck.code_slide(
    "controller_flow.png",
    "全体フローを 1 本の async で記述",
    [
        "_save = await Manuscript.LoadAsync<ActionGameSample_SaveData>(token);",
        "Partitura.Register(_save, LifetimeEnum.Scene);",
        "Partitura.Register(_catalog, LifetimeEnum.Scene);",
        "_session = Partitura.CreateInstance<ActionGameSample_Session>();",
        "Partitura.Register(_session, LifetimeEnum.Scene);",
        "_audio = new ActionGameSample_Audio(_save, gameObject);",
        "Partitura.Register(_audio, LifetimeEnum.Scene);",
        "while (true) {",
        "    await ShowTitleAsync(token);",
        "    await PlayGameAsync(token);",
        "}",
    ],
    notes=[
        ("コンストラクタ注入", "SaveData は Partitura が自動解決"),
        ("見通し", "ゲームループが上から下へ読める"),
    ],
    hl={3, 8, 9},
)

deck.table_slide(
    "partitura_di.png",
    "3. Partitura による疎結合な依存共有",
    ["スクリプト", "方式", "ポイント"],
    [
        ["Session", "CreateInstance 注入", "Unity 非依存の純 C#（テスト可）"],
        ["Hud", "IInjectable<Session>", "Stage の詳細を知らずに表示"],
        ["Title", "Register / Unregister", "Started タスクを外部から待機"],
        ["Stage", "IInjectable<3型>", "ロード完了前に依存を自動受取"],
    ],
    col_ratios=[0.22, 0.34, 0.44],
)

deck.code_slide(
    "stage_init.png",
    "地形が揃うまで暗転解除しない",
    [
        "public sealed class ActionGameSample_Stage : MonoBehaviour,",
        "    IInjectable<ActionGameSample_Session, ActionGameSample_Audio,",
        "                ActionGameSample_Catalog>,",
        "    IInitializeAsync",
        "{",
        "    async Task IInitializeAsync.InitializeAsync()",
        "    {",
        "        _map = new ActionGameSample_TileMap(_layout);",
        "        await BuildTilesAsync(destroyCancellationToken); // 12列/frame",
        "        BuildActors();",
        "        _session.AttemptStarted += Restart;",
        "    }",
        "}",
    ],
    notes=[
        ("自動待機", "Attacca が完了まで LoadAsync を止めない"),
        ("安全性", "床や敵が未生成のまま明転しない"),
    ],
    hl={3, 8},
)

deck.code_slide(
    "fermata_pause.png",
    "4. カテゴリー別ポーズ（Fermata）",
    [
        "// ゲームプレイだけを止める空 interface",
        "public interface IActionGameSample_Gameplay : IPausable { }",
        "",
        "// Player / Enemy は OnEnable で Register、OnDisable で Unregister",
        "Fermata.SetPause<IActionGameSample_Gameplay>(isPaused);",
        "",
        "// コイン演出もポーズ中は空中でピタッと止まる",
        "await Tween.PausableTweening<float, IActionGameSample_Gameplay>(",
        "    0f, ratio => UpdateCoin(ratio), 1f, COIN_POP_SECONDS);",
    ],
    notes=[
        ("timeScale 不要", "ポーズ UI・暗転フェードは動作継続"),
        ("クリップ想定", "clips/pause_and_audio.mp4"),
    ],
    hl={1, 4, 7},
)

deck.code_slide(
    "sonority_audio.png",
    "Sonority と安全なフォールバック",
    [
        "_usesBgmGroup = Sonority.TryGetSource(\"BGM\", out _bgm);",
        "_usesSeGroup  = Sonority.TryGetSource(\"SE\",  out _se);",
        "if (!_usesBgmGroup) _bgm = fallback.AddComponent<AudioSource>();",
        "if (!_usesSeGroup)  _se  = fallback.AddComponent<AudioSource>();",
        "",
        "// 音量設定（dB ではなく 0〜1 比率）",
        "if (usesGroup) Sonority.SetVolume(group, volume);",
        "else           source.volume = volume;",
    ],
    notes=[
        ("後始末", "OnDestroy で StopBgm() を呼ぶ"),
        ("体験重視", "Mixer 未設定でもエラー停止しない"),
    ],
    hl={0, 6},
)

deck.bullets_slide(
    "manuscript_debug.png",
    "5. Manuscript セーブと Debug HUD",
    [
        ("ActionGameSample_SaveData", "BestCoins / BestSeconds / BgmVolume / SeVolume"),
        ("SymphonyTask.WhenAll", "保存とメッセージ表示を並列待機して打ち切り防止"),
        ("HUD.AddText(GetDebugText)", "現在の Suite 名と保持中シーン一覧を画面表示"),
        ("StopWatch.Start / Stop", "ステージロード時間を計測してログ出力"),
    ],
    footer="クリップ差替想定: clips/debug_hud_and_save.mp4",
)

deck.bullets_slide(
    "reuse_tips.png",
    "6. 自分のゲームへ流用する 3 つのコツ",
    [
        ("常駐 Controller にフロー集約", "1 本の async メソッドで遷移の迷子をゼロにする"),
        ("Session を純 C# で分離", "UI・ステージを疎結合にし単体テストを容易にする"),
        ("PauseCategory を用途別に定義", "メニュー・演出・ヒットストップの干渉を防ぐ"),
    ],
    footer="詳細: SamplesGuide.md ／ 次回: #00-C 初心者ハンズオン入門",
)

deck.verify_all()
print("00b-action-sample assets 生成完了")

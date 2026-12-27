"""00-overview (#00-A 全体概要＆実機デモ編) の素材（assets/）を作る。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from slide_kit import COLORS, SlideDeck

deck = SlideDeck(os.path.join(HERE, "assets"), "Symphony Framework #00-A 全体概要", accent=COLORS["PURPLE"])

deck.title_slide(
    "title.png",
    "全体概要＆実機デモ",
    "10分でわかる全体像と導入メリット（Unity 6 / v7.11+）",
    series="Symphony Framework 解説 #00-A",
)

deck.table_slide(
    "five_pains.png",
    "素の Unity でぶつかる 5 つの壁",
    ["よくある課題", "Symphony Framework の答え"],
    [
        ["シーン遷移・初期化順が崩れる", "Attacca / Suite（注入＋初期化完了を待機）"],
        ["Singleton 地獄・参照切れ", "Partitura（登録・取得・IInjectable 注入）"],
        ["セーブ肥大化・破損対応が大変", "Manuscript（キャッシュ＋Strategy 差替）"],
        ["AudioMixer 配線・dB 計算", "Sonority（グループ管理・0〜1 比率制御）"],
        ["timeScale=0 で UI まで止まる", "Fermata（カテゴリー別ポーズ・待機）"],
    ],
    col_ratios=[0.46, 0.54],
)

deck.bullets_slide(
    "demo_digest.png",
    "ActionGameSample 実機デモの見どころ",
    [
        ("タイトル → ステージ 1", "BGM を鳴らしたまま、地形生成完了まで暗転を維持"),
        ("Esc ポーズ動作", "プレイヤー・敵・演出だけ停止し UI と暗転は継続"),
        ("ステージ 1 → ステージ 2", "共通 HUD シーンを閉じずにステージだけ入替"),
        ("クリア後の記録保持", "最高コイン・クリア時間・音量を自動保存・復元"),
    ],
    lead="Bootstrap シーン無し・全 Runtime モジュール統合の 5 シーン構成",
    footer="クリップ差替想定: clips/action_demo_digest.mp4",
)

deck.table_slide(
    "music_map_overview.png",
    "音楽用語チートシート（全体マップ）",
    ["名前", "意味 / 一般用語", "役割"],
    [
        ["Partitura", "総譜 / Service Locator・DI", "シーン跨ぎ共有・自動注入"],
        ["Attacca", "切れ目なく次へ / シーン管理", "Movimento・Stretto 非同期遷移"],
        ["Suite", "組曲 / シーン依存グラフ", "Depends On 順ロード・保持管理"],
        ["Manuscript", "自筆譜 / セーブ管理", "型単位キャッシュ・破損復旧"],
        ["Sonority", "響き / Audio 管理", "MixerGroup 音源・音量比率"],
        ["Fermata", "延長記号 / ポーズ管理", "カテゴリー別停止・追従待機"],
        ["Debug", "HUD・ログ・計測", "FPS・Log.txt・StopWatch・MCP"],
    ],
    col_ratios=[0.22, 0.38, 0.40],
)

deck.bullets_slide(
    "architecture_flow.png",
    "起動からゲーム終了までの流れ",
    [
        ("1  自動初期化（Orchestrator）", "Save → Pause → Partitura → Scene → Audio → Debug HUD"),
        ("2  Setup で必要機能だけ ON", "未使用モジュールは初期化せず軽量に運用"),
        ("3  Attacca シーン準備", "Additive ロード → IInjectable 注入 → IInitializeAsync 待機"),
        ("4  Play Mode 終了時", "逆順で自動解放（Domain Reload 無効でも安全）"),
    ],
    lead="最初のシーンより前に自動起動するため Bootstrap シーン不要",
)

deck.table_slide(
    "support_modules.png",
    "導入初日から効く開発支援・Utility",
    ["モジュール", "主なメリット"],
    [
        ["AutoEnumGenerator", "Scene / Tag / Layer / AudioGroup を自動 enum 化"],
        ["InspectorAttributes", "ReadOnly・Selector 系属性で入力ミスを防止"],
        ["Utility", "SymphonyTask / Awaitable / PausableTweening"],
        ["BuildValidation", "UXML/USS 依存とフォント設定をビルド前検証"],
        ["ProjectStructureTools", "フォルダ雛形・asmdef・推奨パッケージ導入"],
        ["AssetStoreToolsPackager", "差分リビジョン管理と .unitypackage 出力"],
    ],
    col_ratios=[0.36, 0.64],
)

deck.code_slide(
    "code_preview.png",
    "代表コードはどれも 3〜5 行",
    [
        "// 1. シーン遷移 (Attacca)",
        "await Attacca.LoadAsync(new Movimento(\"Game\", priority: 10));",
        "",
        "// 2. サービス登録・取得 (Partitura)",
        "Partitura.Register(this, LifetimeEnum.Scene);",
        "var session = Partitura.Get<GameSession>();",
        "",
        "// 3. 音量制御・セーブ (Sonority / Manuscript)",
        "Sonority.SetVolume(\"BGM\", 0.5f);",
        "await Manuscript.SaveAsync<PlayerSaveData>();",
    ],
    notes=[
        ("統一された流儀", "入口は static クラスで統一"),
        ("学習コスト", "1 モジュール覚えれば応用可能"),
    ],
    hl={1, 4, 8},
)

deck.bullets_slide(
    "editor_admin.png",
    "Editor 画面と可視化ツール",
    [
        ("Setup ウィンドウ", "初回コンパイル後に自動表示。使う機能を ON にして適用"),
        ("Symphony Administrator", "全ランタイム / エディタの状態を一画面で確認"),
        ("Debug HUD (Shift + D + P)", "FPS・メモリ・保持シーン名などを Game View に重ね表示"),
        ("Main Toolbar 拡張", "Unity 6000.3+ で Scene Init をワンクリック切替"),
    ],
    footer="クリップ差替想定: clips/admin_and_setup.mp4",
)

deck.code_slide(
    "install_steps.png",
    "UPM からの導入（Packages/manifest.json）",
    [
        "{",
        "  \"dependencies\": {",
        "    \"symphonyframework\":",
        "      \"https://github.com/HIBIKI5201/SymphonyFramework.git#v7.11.1\"",
        "  }",
        "}",
    ],
    notes=[
        ("GUI で導入", "Package Manager > + > git URL"),
        ("asmdef 参照", "SymphonyFramework（＋必要なら Enum）"),
    ],
    hl={3},
)

deck.compare_slide(
    "next_steps.png",
    "次のおすすめルート",
    {
        "title": "動画で学ぶ（Track A）",
        "color": COLORS["PURPLE"],
        "lines": [
            "#00-B  ActionGameSample 完全解説",
            "#00-C  初心者ハンズオン実践入門",
            "#01〜  各モジュール深掘り回",
        ],
    },
    {
        "title": "ドキュメントで手を動かす",
        "color": COLORS["OK"],
        "lines": [
            "QuickStart.md（15分導入）",
            "SamplesGuide.md（サンプル解剖）",
            "Ctrl+K 検索で全 API 即引き",
        ],
    },
    footer="URL は概要欄・GitHub Pages から確認できます",
)

deck.verify_all()
print("00-overview assets 生成完了")

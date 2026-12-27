"""00c-hands-on (#00-C 初心者ハンズオン編) の素材（assets/）を作る。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from slide_kit import COLORS, SlideDeck

deck = SlideDeck(os.path.join(HERE, "assets"), "Symphony Framework #00-C 初心者ハンズオン", accent=COLORS["GREEN"])

deck.title_slide(
    "title.png",
    "ゼロから組む実践入門",
    "空プロジェクトから 13 分で完成させる基本基盤",
    series="Symphony Framework 解説 #00-C",
)

deck.bullets_slide(
    "goal_and_upm.png",
    "1. ゴールと UPM 導入",
    [
        ("完成形", "Title ⇄ Game 遷移＋スコア共有＋BGM＋セーブ＋Debug HUD"),
        ("Package Manager", "+ > Install package from git URL..."),
        ("URL（版固定推奨）", "github.com/HIBIKI5201/SymphonyFramework.git#v7.11.1"),
        ("依存解決", "Addressables / Input System / Newtonsoft Json を自動取得"),
    ],
    footer="クリップ差替想定: clips/upm_and_enum.mp4",
)

deck.bullets_slide(
    "setup_and_enum.png",
    "2. Setup と AutoEnumGenerator",
    [
        ("Setup ウィンドウ", "初回コンパイル後に自動表示 → すべて ON > 適用して閉じる"),
        ("設定アセット生成", "Assets/Settings/SymphonyFramework/ へ自動配置"),
        ("SceneListEnum 自動生成", "Build Settings へ Title / Game を追加すると自動更新"),
        ("効果", "シーン名・タグ・Audio グループのタイポをコンパイル時に検知"),
    ],
    lead="OFF の機能は呼び出し時に NotInitializedException",
)

deck.code_slide(
    "inspector_attributes.png",
    "3. InspectorAttributes ライブ体験",
    [
        "[DisplayText(\"自動更新される値です\")]",
        "[SerializeField, ReadOnly] private int _count;",
        "",
        "[SerializeField, TagSelector] private string _ownerTag;",
        "[SerializeField, SceneNameSelector(nameof(IsBattleScene))]",
        "private string _battleScene;",
        "",
        "[SerializeReference, SubclassSelector]",
        "private ISpawnStrategy _strategy;",
    ],
    notes=[
        ("Player ビルド", "描画 Drawer は Editor 専用で軽量"),
        ("クリップ想定", "clips/attributes_live.mp4"),
    ],
    hl={1, 3, 4, 7},
)

deck.code_slide(
    "partitura_service.png",
    "4. Partitura でサービス共有",
    [
        "public sealed class ScoreService : MonoBehaviour",
        "{",
        "    public int Score { get; private set; }",
        "    private void OnEnable()  => Partitura.Register(this, LifetimeEnum.Scene);",
        "    private void OnDisable() => Partitura.Unregister(this);",
        "}",
        "",
        "// 受け取り側: Get / TryGet / IInjectable",
        "var score = Partitura.Get<ScoreService>();",
    ],
    notes=[
        ("基本の対", "OnEnable で登録、OnDisable で解除"),
        ("Singleton 不要", "static Instance は書かない"),
    ],
    hl={3, 4, 8},
)

deck.code_slide(
    "attacca_transition.png",
    "Attacca で非同期シーン遷移",
    [
        "// 1. Additive ロード (Movimento)",
        "var movimento = new Movimento(nameof(SceneListEnum.Game), priority: 10);",
        "await Attacca.LoadAsync(movimento, progress, token: destroyCancellationToken);",
        "",
        "// 2. シーン切替 (既定 LoadFirst)",
        "await Attacca.CrossLoadAsync(",
        "    nameof(SceneListEnum.Title), nameof(SceneListEnum.Game),",
        "    CrossLoadOrderEnum.LoadFirst, token: destroyCancellationToken);",
    ],
    notes=[
        ("配置注意", "CrossLoadAsync 呼出元は常駐シーンへ"),
        ("安心設計", "IInjectable 注入・IInitializeAsync 待機"),
    ],
    hl={1, 5},
)

deck.code_slide(
    "sonority_audio.png",
    "5. Sonority で BGM と音量制御",
    [
        "// AudioMixer + AudioConfig.asset を設定すると",
        "// AudioGroupTypeEnum が自動生成される",
        "if (Sonority.TryGetSource(nameof(AudioGroupTypeEnum.BGM), out var bgm))",
        "{",
        "    bgm.clip = _bgmClip;",
        "    bgm.loop = true;",
        "    bgm.Play();",
        "    Sonority.SetVolume(nameof(AudioGroupTypeEnum.BGM), 0.5f);",
        "}",
    ],
    notes=[
        ("dB 変換不要", "0〜1 の比率を渡すだけ"),
        ("安全取得", "TryGetSource は未登録でも false"),
    ],
    hl={2, 7},
)

deck.code_slide(
    "manuscript_save.png",
    "Manuscript でハイスコア保存",
    [
        "[Serializable]",
        "public sealed class PlayerSaveData : Content",
        "{",
        "    public int BestScore;",
        "}",
        "",
        "var data = await Manuscript.LoadAsync<PlayerSaveData>();",
        "data.BestScore = Math.Max(data.BestScore, currentScore);",
        "await Manuscript.SaveAsync<PlayerSaveData>();",
    ],
    notes=[
        ("保存先差替", "Project Settings からファイル保存へ変更可"),
        ("破損確認", "LoadWithResultAsync の Status を参照"),
    ],
    hl={1, 6, 8},
)

deck.bullets_slide(
    "debug_hud_verify.png",
    "6. Debug HUD と Administrator で確認",
    [
        ("Shift + D + P", "Game View 上で Debug HUD を開閉（FPS・メモリ・テキスト）"),
        ("HUD.AddText(Func<string>)", "リリースビルドからは呼び出しごと自動除去"),
        ("Symphony Administrator", "Partitura・Attacca・Sonority・Manuscript を一元確認"),
        ("クリップ想定", "clips/runtime_playmode.mp4"),
    ],
)

deck.compare_slide(
    "summary_next.png",
    "ハンズオン完走！次のステップ",
    {
        "title": "今日つながった基盤",
        "color": COLORS["OK"],
        "lines": [
            "Setup / AutoEnumGenerator",
            "InspectorAttributes",
            "Partitura / Attacca",
            "Sonority / Manuscript / Debug",
        ],
    },
    {
        "title": "次に読む・見る",
        "color": COLORS["PURPLE"],
        "lines": [
            "QuickStart.md（完全コード）",
            "#00-B ActionGameSample 解説",
            "#01 Attacca（Movimento/Stretto）",
            "Recipes.md（逆引き集）",
        ],
    },
)

deck.verify_all()
print("00c-hands-on assets 生成完了")

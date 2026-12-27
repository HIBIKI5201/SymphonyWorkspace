"""01-attacca (#1 Attacca Movimento / Stretto 準拠) の素材（assets/）を作る。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from slide_kit import COLORS, SlideDeck

deck = SlideDeck(os.path.join(HERE, "assets"), "Symphony Framework 解説 #1 Attacca", accent=COLORS["PURPLE"])

deck.title_slide(
    "title.png",
    "Attacca",
    "Movimento / Stretto で切れ目なく次のシーンへ",
    series="Symphony Framework 解説 #1",
)

deck.compare_slide(
    "problem.png",
    "シーン遷移を、入口 1 つに",
    {
        "title": "SceneManager.LoadScene",
        "color": COLORS["NG"],
        "lines": [
            "進捗通知は自前で追う",
            "依存注入は自前で書く",
            "初期化完了待ちも自前",
            "切替順序や巻戻しも自前",
        ],
    },
    {
        "title": "Attacca (Movimento / Stretto)",
        "color": COLORS["OK"],
        "lines": [
            "進捗を IProgress で通知",
            "IInjectable を自動注入",
            "IInitializeAsync 完了待機",
            "CrossLoadAsync で順序制御",
        ],
    },
)

deck.code_slide(
    "quickstart.png",
    "クイックスタート（Movimento）",
    [
        "var movimento = new Movimento(nameof(SceneListEnum.Game), priority: 10);",
        "IProgress<float> progress = new Progress<float>(v => Debug.Log($\"{v:P0}\"));",
        "",
        "bool ok = await Attacca.LoadAsync(",
        "    movimento, progress,",
        "    mode: LoadSceneMode.Additive,",
        "    token: destroyCancellationToken);",
        "if (ok) Attacca.SetActiveScene(nameof(SceneListEnum.Game));",
    ],
    notes=[
        ("先にやること", "Build Settings へシーン追加"),
        ("タイポ防止", "SceneListEnum を活用"),
    ],
    hl={0, 3, 7},
)

deck.table_slide(
    "priority.png",
    "仕組みの要点 3 つ",
    ["ポイント", "動き"],
    [
        ["常に Additive でロード", "Single 指定時も先に眠らせてロードしてから他を解放"],
        ["Active Scene は優先度比較", "現在以上の優先度なら初期化完了後に Active 化"],
        ["Suite 保持シーンの保護", "名前指定 UnloadAsync は警告＋false を返す"],
    ],
    col_ratios=[0.40, 0.60],
)

deck.bullets_slide(
    "init.png",
    "ロード完了 ＝ すぐ使える状態",
    [
        ("1  Additive ロード", "必要に応じてルートを眠らせた状態で読込"),
        ("2  Partitura から自動注入", "ルート GameObject の IInjectable へ依存を渡す"),
        ("3  IInitializeAsync 待機", "完了まで Loading 維持。失敗時は片付け＋例外"),
        ("4  true 返却 / WhenLoaded", "Active Scene 決定後に完了通知"),
    ],
)

deck.table_slide(
    "stretto_orders.png",
    "Stretto / CrossLoadAsync の 4 順序",
    ["CrossLoadOrderEnum", "流れ", "特徴 / 失敗時"],
    [
        ["LoadFirst (既定)", "次を眠らせて読込 → 入替 → 前解放", "安全。前シーン継続"],
        ["UnloadFirst", "前を解放 → 次を読込", "省メモリ。暗転必須"],
        ["Parallel", "前解放と次読込を同時開始", "高速。暗転必須"],
        ["Overlap", "次を動く状態で読込 → 前解放", "重ね演出。重複登録注意"],
    ],
    col_ratios=[0.28, 0.42, 0.30],
    note=("クリップ想定", "clips/crossload_demo.mp4"),
)

deck.code_slide(
    "staged_crossload.png",
    "裏ロード＆合図で切替（段階操作）",
    [
        "var stretto = new Stretto(new Movimento(\"Title\"), new Movimento(\"Game\"));",
        "bool ready = await Attacca.PrepareCrossLoadAsync(stretto);",
        "",
        "// ボタン押下時",
        "await Attacca.EnterCrossLoadAsync();    // Title 眠らせ → Game 起動・初期化",
        "await Attacca.CompleteCrossLoadAsync(); // Title をアンロード",
        "// 取り消す場合: await Attacca.CancelCrossLoadAsync();",
    ],
    notes=[
        ("使える順序", "LoadFirst と Overlap のみ"),
        ("必ず終了", "Prepare 後は Complete か Cancel"),
    ],
    hl={1, 4, 5},
)

deck.table_slide(
    "trouble.png",
    "よくあるつまずきポイント",
    ["起きること", "原因 / 対処"],
    [
        ["false が返る", "Build Settings 未登録 → Scene List 追加"],
        ["InitializationException", "注入・初期化失敗 → InnerException 確認"],
        ["デッドロック", "InitializeAsync 内で自シーン待機 → WhenLoaded"],
        ["呼出元が消える", "CrossLoadAsync は常駐シーンに配置"],
    ],
    col_ratios=[0.38, 0.62],
)

deck.bullets_slide(
    "summary.png",
    "まとめ",
    [
        ("単体・複数ロード", "Movimento と Attacca.LoadAsync"),
        ("順序付き切替", "Stretto と Attacca.CrossLoadAsync"),
        ("段階的裏ロード", "Prepare / Enter / Complete / Cancel"),
        ("状態確認", "GetSceneInfos / TryGetStrettoInfo / Administrator"),
    ],
    footer="クリップ想定: clips/admin_attacca.mp4 ／ 次回 #2 Suite",
)

deck.verify_all()
print("01-attacca assets 生成完了")

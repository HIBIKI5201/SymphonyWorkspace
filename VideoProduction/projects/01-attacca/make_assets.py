"""01-attacca の素材（assets/）を作る。使い方: python make_assets.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from slide_kit import SlideDeck, COLORS

deck = SlideDeck(os.path.join(HERE, "assets"), "Symphony Framework 解説 #1 Attacca", accent=COLORS["PURPLE"])
deck.title_slide("title.png", "Attacca", "切れ目なく次のシーンへ", series="Symphony Framework 解説 #1")
deck.compare_slide("problem.png", "シーン遷移を、入口1つに",
    {"title": "SceneManager.LoadScene", "color": COLORS["NG"],
     "lines": ["進捗は自前で追う", "依存の注入は自前で書く", "初期化の完了待ちも自前"]},
    {"title": "Attacca.LoadAsync", "color": COLORS["OK"],
     "lines": ["進捗を IProgress で通知", "依存を自動で注入", "IInitializeAsync まで待つ"]})
deck.code_slide("quickstart.png", "クイックスタート",
    ["var request = new LoadRequest(\"Game\", priority: 10);",
     "bool ok = await Attacca.LoadAsync(request, progress,",
     "    mode: LoadSceneMode.Additive,",
     "    token: destroyCancellationToken);",
     "if (ok)",
     "    Attacca.SetActiveScene(\"Game\");"],
    notes=[("先にやること", "シーンを Build Settings へ追加する"),
           ("綴りの誤り防止", "SceneListEnum を使う")], hl={0, 1})
deck.table_slide("priority.png", "仕組みの要点",
    ["ポイント", "動き"],
    [["Additive でロード", "Single を指定しても、先に読み込んでから他を外す"],
     ["Active Scene は優先度で決まる", "今のシーン以上の優先度ならアクティブにする"],
     ["Suite が持つシーン", "Attacca からはアンロードしない（false を返す）"]],
    col_ratios=[0.42, 0.58])
deck.bullets_slide("init.png", "ロード完了 = 使える状態",
    [("1  依存を注入", "ルート GameObject の IInjectable へ Partitura から注入"),
     ("2  初期化を待つ", "IInitializeAsync.InitializeAsync の完了を待つ"),
     ("3  true を返す", "ここでロード完了。失敗時は InitializationException")])
deck.table_slide("trouble.png", "うまくいかないとき",
    ["起きること", "対処"],
    [["Build Settings に無い", "false が返る → Scene List へ追加"],
     ["注入・初期化に失敗", "InitializationException → 内側の例外を確認"],
     ["シーン名が null・空", "ArgumentException → 呼び出し側を直す"],
     ["SceneManager.LoadScene で遷移", "優先度・注入が働かない → Attacca を使う"]],
    col_ratios=[0.4, 0.6])
deck.bullets_slide("summary.png", "まとめ",
    [("LoadAsync", "シーンのロード。進捗は IProgress で通知"),
     ("SetActiveScene", "アクティブシーンの切り替え"),
     ("GetSceneInfos", "追跡中シーンの状態を確かめる"),
     ("詳細・レシピ", "オーバーロード一覧と実践例は公式ドキュメントへ")],
    footer="次回 #2  Suite: 複数シーンの一括ロード")
deck.verify_all()


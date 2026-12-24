"""00-overview の素材（assets/）を作る。使い方: python make_assets.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from slide_kit import SlideDeck, COLORS

deck = SlideDeck(os.path.join(HERE, "assets"), "Symphony Framework 解説 #0", accent=COLORS["PURPLE"])
deck.title_slide("title.png", "全体像と導入", "Unityの定番機能を、同じ使い方で", series="Symphony Framework 解説")
deck.table_slide("features.png", "できること",
                 ["やりたいこと", "モジュール"],
                 [["シーンを非同期で読み込む", "Attacca"], ["複数シーンを依存順に読み込む", "Suite"],
                  ["シーンを跨いでサービスを共有", "Partitura"], ["型ごとに保存・読み込み", "Manuscript"],
                  ["AudioMixerGroupごとに再生と音量", "Sonority"], ["ゲーム全体のポーズ", "Fermata"]],
                 col_ratios=[0.6, 0.4])
deck.bullets_slide("nosetup.png", "導入の手間が少ない",
                   [("最初のシーンより前に自動初期化", "Bootstrapシーンも、Managerプレハブも要らない"),
                    ("使う機能だけ使える", "すべてを導入時に設定する必要はない"),
                    ("サンプルから始められる", "Package Managerの Samples からインポート")])
deck.code_slide("install.png", "導入の手順",
                ["// Packages/manifest.json", "{", "  \"dependencies\": {",
                 "    \"symphonyframework\":", "      \"https://github.com/HIBIKI5201/SymphonyFramework.git\"",
                 "  }", "}"],
                notes=[("別の方法", "Package Managerの + から git URL を入力してもよい"), ("コンパイル後", "設定アセットとenumが自動生成される")])
deck.bullets_slide("summary.png", "このシリーズで扱うモジュール",
                   [("Attacca / Suite", "シーン遷移と、複数シーンの一括ロード"),
                    ("Partitura / Manuscript", "サービス共有と、セーブ"),
                    ("Sonority / Fermata / Debug", "オーディオ、ポーズ、デバッグ"),
                    ("公式ドキュメント", "実践レシピ・全API一覧・検索は Documentation で確認")])
deck.verify_all()
print("assets 生成完了")


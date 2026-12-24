# VideoProduction

Symphony Framework の解説動画（冥鳴ひまり単独ナレーション）を台本から作る一式。
動画とドキュメントの役割分担・差別化方針は [ContentStrategy.md](../Documentation/ContentStrategy.md) を正本としています。

- **動画の役割**: 2〜3分で設計意図・メンタルモデル・導入判断を掴む視覚的エントリーポイント
- **ドキュメントの役割**: コピー可能な実践レシピ・全APIリファレンス・`Ctrl+K` 検索の正本（詳細仕様は動画からドキュメントへ誘導する）

パイプラインは SymphonyKillChord の `Docs/Movies` から取り込んだもの。MP4・音声・立ち絵は Git の管理外。

## 流れ
```powershell
python VideoProduction/tools/export_tachie.py                      # 初回のみ。assets/himari/冥鳴ひまり.psd から表情PNGを出す
python VideoProduction/projects/<名前>/make_assets.py               # スライド画像
python VideoProduction/tools/check_project.py <名前>                # 事前チェック
python VideoProduction/tools/build.py <名前>                        # 音声→MP4（VOICEVOXエンジンを起動しておく）
python VideoProduction/tools/build.py <名前> --ymmp                 # YMM4で手直しする場合
```
出力は `output/<名前>/`。冥鳴ひまりは VOICEVOX のスタイル ID 14。

## 台本（`projects/<名前>/script.txt`）
`冥鳴ひまり: セリフ`、`[画像: x.png]`、`[表情: normal|smile|explain|good|think|peace]`、`[間: 秒]`、`{表示|読み}`。
`project.json` の `module` を設定すると、`common/intro.txt` と `common/outro.txt` の挨拶が冒頭と末尾に自動で入る（`{module}` を置換）。

## トンマナ
配色は `brand.json`（フレームワークのドキュメントテーマ）。`tools/slide_kit.py` の `COLORS` と同じ値に揃えてある。

## ドキュメント埋め込み連携（`videos.json`）
YouTubeへ動画を公開したら、以下の手順でドキュメント側の埋め込みスロットへ反映します。

1. `Assets/SymphonyFramework/Documentation~/videos.json` の該当ページ（`index` または `Modules/<Name>`）に `youtubeId`・`duration`・`title` を記入する。
2. 親リポジトリルートで `python scripts/build_module_docs.py` を実行し、`Documentation~/Html/` を再生成する。
3. 変更確認は `python scripts/build_module_docs.py --check` で行う。

## 注意
- 立ち絵（`assets/`）は配布元の規約に従い、再配布しない。
- 動画の説明欄に「VOICEVOX:冥鳴ひまり」と対応する公式ドキュメントURLを入れる。
- YouTube アップロード用の `.secrets/` は置いていない。使う場合は KillChord 側の README の手順で用意する。

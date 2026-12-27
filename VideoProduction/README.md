# VideoProduction

Symphony Framework の解説動画（冥鳴ひまり単独ナレーション）を台本から作る一式。
動画とドキュメントの役割分担・3 トラック構成・尺ルールは [ContentStrategy.md](../Documentation/ContentStrategy.md)、未撮影アセット一覧は [CaptureChecklist.md](../Documentation/CaptureChecklist.md) を参照してください。

- **基本方針（単体完結 × 相互補完）**: スライド図解＋Unity 実機映像＋コード解説のハイブリッド構成。Track A（スタートアップ）8〜15 分、Track B（コアモジュール）5〜8 分、Track C（開発支援・Editor・Utility）5〜8 分。

## 流れ
```powershell
python VideoProduction/tools/export_tachie.py                      # 初回のみ。assets/himari/冥鳴ひまり.psd から表情PNGを出す
python VideoProduction/projects/<名前>/make_assets.py               # スライド画像
python VideoProduction/tools/check_script_sync.py --all            # 廃止/非推奨 API 混入チェック
python VideoProduction/tools/check_project.py <名前>                # 事前チェック
python VideoProduction/tools/render_video.py <名前> --chapters-only # YouTube チャプターのみ出力
python VideoProduction/tools/build.py <名前>                        # 音声→MP4＋chapters.txt（VOICEVOX起動中）
python VideoProduction/tools/build.py <名前> --ymmp                 # YMM4で手直しする場合
```
出力は `output/<名前>/`。冥鳴ひまりは VOICEVOX のスタイル ID 14。

## 台本（`projects/<名前>/script.txt`）

| ディレクティブ | 例 | 動作 |
| --- | --- | --- |
| セリフ | `冥鳴ひまり: セリフ`（`{表示|読み}` 可） | 字幕と VOICEVOX 音声を生成 |
| スライド画像 | `[画像: title.png]` | `assets/title.png`（1920x1080 PNG/GIF）を表示 |
| 実機クリップ | `[クリップ: demo.mp4 start=0 end=30 speed=1.0 mode=pip fallback=demo.png]` | `clips/demo.mp4` を合成（未撮影時は `fallback` 画像へ自動切替）。`mode=pip` は立ち絵あり、`mode=clip` は映像全幅 |
| チャプター | `[チャプター: 導入と課題]` | `output/<名前>/chapters.txt` にタイムスタンプを自動出力 |
| 表情 | `[表情: normal|smile|explain|good|think|peace]` | 立ち絵表情切替 |
| 間 | `[間: 0.4]` | 無音ポーズ（秒） |

`project.json` の `module` を設定すると、`common/intro.txt` と `common/outro.txt` の挨拶が冒頭と末尾に自動で入る（`{module}` を置換）。

## ドキュメント埋め込み連携（`videos.json`）

1. YouTube 公開後、`Assets/SymphonyFramework/Documentation~/videos.json` へ `youtubeId` / `verifiedVersion` / `chapters` を反映する（`render_video.py --chapters-only --sync-videos-json <key>` で自動同期可能）。
2. `python scripts/build_module_docs.py` で HTML を再生成し、`python scripts/build_module_docs.py --check` で同期・画像サイズ・`verifiedVersion` を確認する。

## 注意
- 立ち絵（`assets/`）・録画 MP4（`clips/`）・出力（`output/`）は Git 管理外。配布元の規約に従い再配布しない。
- 動画の説明欄に「VOICEVOX:冥鳴ひまり」、チャプター一覧、対応する公式ドキュメント URL を入れる。

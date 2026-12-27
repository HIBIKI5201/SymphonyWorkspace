# 撮影チェックリスト（スクショ・GIF・実機録画クリップ）

ドキュメント（`Assets/SymphonyFrameWork/Documentation~/Images/`）および解説動画（`VideoProduction/projects/<id>/clips/`）へ組み込む、Unity 実画面アセットの撮影一覧です。

未撮影の画像は壊れたリンクエラーを避けるため、ドキュメント本文へ `![](...)` を直接書かず、このリストで一元管理します。**撮影してファイルを配置したら、該当ドキュメントへ `![キャプション](../Images/...)` を追記し、`python scripts/build_module_docs.py` を再実行してください。**

## 撮影共通ルール

| 項目 | ドキュメント画像 / GIF | 動画用実機クリップ（MP4） |
| --- | --- | --- |
| 保存先 | `Assets/SymphonyFrameWork/Documentation~/Images/<category>/<file>` | `VideoProduction/projects/<id>/clips/<file>.mp4` |
| 解像度 | 幅 1280px 以下（ウィンドウ単位でクリーンにトリミング） | 1920x1080 / 60fps（UI 拡大率調整済み） |
| 容量目安 | 静止画 500KB 以下推奨（1MB 超は `--check` で警告）、GIF 1.5MB 以下 | —（Git 管理外） |
| GIF FPS | 10〜15fps（短ループ） | — |
| テーマ・強調 | Unity Editor **ダークテーマ**統一。注目枠は `#ab7df8`（紫）または `#f85149`（赤） | 同左、マウスカーソルを大きく分かりやすく |

---

## 1. ドキュメント用スクリーンショット / GIF

### 最優先（Track A・入口ドキュメント）

| 状態 | 対象文書 | 保存先パス（`Documentation~/Images/` 配下） | 撮影内容・手順 | 挿入先見出し |
| :---: | --- | --- | --- | --- |
| [x] | `QuickStart.md` | `quickstart/setup-window.png` | `Window > SymphonyFramework > Setup` の全体画面（Partitura / Attacca / Sonority / Debug HUD / Auto Enum Generator が ON） | `## 2. 使う機能を有効にする（Setup ウィンドウ）` |
| [ ] | `QuickStart.md` | `quickstart/auto-enum-generated.png` | Build Settings と `Assets/Scripts/SymphonyFramework/SceneListEnum.cs` を並べた画面（未撮影: headless/非フォーカス環境で IMGUI Inspector が空白出力のため） | `## 3. シーン登録と Enum 自動生成` |
| [x] | `QuickStart.md` | `quickstart/admin-runtime.png` | Play Mode 中の `Symphony Administrator`（`editor/admin-runtime-tab.png` を共有埋め込み済み） | `## 7. Play Mode で動作を確認する` |
| [ ] | `SamplesGuide.md` | `samples/action-package-import.png` | Package Manager の `Samples` タブで `Action Game Sample` を選択した画面（未撮影: 開発ホストが submodule 導入のため Package Manager `In Project` 非表示） | `## 導入と最速起動手順` |
| [x] | `SamplesGuide.md` | `samples/action-gameplay.gif` | `ActionGameSample` のタイトル → ステージ 1 移動・ジャンプ・コイン取得 GIF（880x496, 11 frames, 283.5 KB。ポーズ場面は未収録） | `## 導入と最速起動手順` |
| [x] | `SamplesGuide.md` | `samples/action-hierarchy.png` | ステージ 1 プレイ中の Hierarchy（`ActionGameSample` / `Hud` / Active Scene の `Stage1`） | `## 5 シーン構成と Additive / Suite の動き` |

### P1 コアモジュール

| 状態 | 対象文書 | 保存先パス（`Documentation~/Images/` 配下） | 撮影内容・手順 | 挿入先見出し |
| :---: | --- | --- | --- | --- |
| [x] | `Modules/Attacca.md` | `attacca/hierarchy-additive.png` | Additive ロード中の Hierarchy（`samples/action-hierarchy.png` を共有埋め込み済み） | `## クイックスタート` |
| [ ] | `Modules/Attacca.md` | `attacca/crossload-fade.gif` | `CrossLoadAsync` によるフェード遷移動作（3〜5 秒ループ、未撮影） | `## 実践レシピ` |
| [x] | `Modules/Attacca.md` | `attacca/admin-panel.png` | Play Mode 中の `Symphony Administrator > Attacca` パネル（Suite 欄含む） | `## Editor機能` |
| [x] | `Modules/Partitura.md` | `partitura/admin-panel.png` | Play Mode 中の `Symphony Administrator > Partitura` パネル（複数登録済み状態） | `## Editor機能` |
| [ ] | `Modules/Partitura.md` | `partitura/component-inspector.png` | `SymphonyFramework.PartituraModule.Component` の Inspector（未撮影: IMGUI Inspector が空白出力のため） | `## 仕組みとフロー` |
| [ ] | `Modules/Suite.md` | `suite/suite-asset-inspector.png` | `SuiteAsset` の Inspector（未撮影: IMGUI Inspector が空白出力のため） | `## クイックスタート` |
| [ ] | `Modules/Suite.md` | `suite/suite-error-inspector.png` | 循環依存または存在しないシーンを入れたときの検証エラー表示（未撮影: IMGUI Inspector 制約） | `## Editor機能` |
| [x] | `Modules/Manuscript.md` | `manuscript/project-settings.png` | `Project Settings > SymphonyFramework > Manuscript`（`Loader` 選択肢・`Managed Save Data Types`） | `## Editor機能` |
| [x] | `Modules/Manuscript.md` | `manuscript/admin-panel.png` | `Symphony Administrator > Manuscript` パネル（緑ランプ接続中表示） | `## Editor機能` |
| [ ] | `Modules/Sonority.md` | `sonority/audio-config-inspector.png` | `AudioConfig.asset` の Inspector（未撮影: IMGUI Inspector が空白出力のため） | `## クイックスタート` |
| [ ] | `Modules/Sonority.md` | `sonority/mixer-exposed-params.png` | AudioMixer の Exposed Parameters 設定画面（未撮影） | `## クイックスタート` |

### P2 モジュール・Editor（詳細撮影リスト）

| 状態 | 対象文書 | 保存先パス（`Documentation~/Images/` 配下） | 撮影内容・手順 | 挿入先見出し |
| :---: | --- | --- | --- | --- |
| [x] | `Modules/Fermata.md` | `fermata/admin-panel.png` | `Symphony Administrator > Fermata > Categories` パネル（ポーズ中・カテゴリー別件数・停止状態） | `## Editor機能` |
| [ ] | `Modules/Fermata.md` | `fermata/pause-gameplay.gif` | 敵とプレイヤーが停止し、ポーズメニューと演出が動く実機 GIF（未撮影） | `## 実践レシピ` |
| [x] | `Modules/Debug.md` | `debug/hud-overlay.png` | Development HUD の実画面（FPS・メモリ・登録テキスト） | `## クイックスタート` |
| [x] | `Modules/Debug.md` | `debug/admin-panel.png` | `Symphony Administrator > Debug HUD` パネル（Available: True・Show/Hide ボタン） | `## Editor機能` |
| [ ] | `Modules/Debug.md` | `debug/log-file-sample.png` | `Library/SymphonyFramework/Cache/Log.txt` の出力例（未撮影） | `## 確かめ方` |
| [ ] | `Modules/InspectorAttributes.md` | `attributes/before-after.png` | 属性なし vs 全 5 属性を並べた Inspector（未撮影: ワークスペースに利用スクリプトなし・IMGUI Inspector 制約） | `## 解決する課題と Before / After` |
| [ ] | `Modules/InspectorAttributes.md` | `attributes/subclass-dropdown.png` | `[SubclassSelector]` の型選択ドロップダウン展開時（未撮影: 同上） | `## 属性カタログ（機能一覧）` |
| [ ] | `Modules/InspectorAttributes.md` | `attributes/filter-error.png` | 絞り込みメソッド名ミス時の Inspector 理由表示（未撮影: 同上） | `## うまくいかないとき` |
| [x] | `Modules/AutoEnumGenerator.md` | `autoenum/admin-panel.png` | `Symphony Administrator > Auto Enum Generator` パネル | `## Editor機能` |
| [ ] | `Modules/AutoEnumGenerator.md` | `autoenum/buildsettings-to-enum.png` | Build Settings のシーン順と生成済み `SceneListEnum.cs` の比較キャプチャ（未撮影: IMGUI Inspector 制約） | `## クイックスタート` |
| [x] | `EditorTools.md` | `editor/admin-runtime-tab.png` | `Symphony Administrator` の `ランタイム` タブ全体（Play Mode 中） | `## Symphony Administrator` |
| [x] | `EditorTools.md` | `editor/admin-editor-tab.png` | `Symphony Administrator` の `エディタ` タブ全体 | `## Symphony Administrator` |
| [ ] | `EditorTools.md` | `editor/main-toolbar.png` | Unity 6000.3+ Main Toolbar の音符アイコン付き `Symphony Framework > Scene Init`（未撮影） | `## メインツールバー拡張` |
| [x] | `EditorTools.md` | `editor/setup-window.png` | `Window > SymphonyFramework > Setup` の初回画面（`quickstart/setup-window.png` を共有埋め込み済み） | `## セットアップ` |

### P3 モジュール（残り領域）

| 状態 | 対象文書 | 保存先パス（`Documentation~/Images/` 配下） | 撮影内容・手順 | 挿入先見出し |
| :---: | --- | --- | --- | --- |
| [x] | `Modules/ProjectStructureTools.md` | `pst/folder-generator-result.png` | `FolderGenerator` 実行後の Project ウィンドウ（生成フォルダ階層と enum ファイル） | `## Editor機能` |
| [x] | `Modules/BuildValidation.md` | `buildvalidation/settings.png` | `Project Settings > SymphonyFramework > Build Validation` の画面 | `## Editor機能` |
| [ ] | `Modules/BuildValidation.md` | `buildvalidation/error-dialog.png` | 依存不備検出時の Console / ダイアログ画面（未撮影） | `## 確かめ方` |
| [x] | `Modules/AssetStoreToolsPackager.md` | `packager/export-tab.png` | Packager ウィンドウの `Export` タブ（パイプライン選択画面） | `## Editor機能` |
| [x] | `Modules/AssetStoreToolsPackager.md` | `packager/import-tab.png` | Packager ウィンドウの `Import` タブ（未選択初期画面。`New`/`Updated` 表示は未撮影） | `## Editor機能` |

---

## 2. 解説動画用 実機録画クリップ（MP4）

### `#00-A`（`VideoProduction/projects/00-overview/clips/`）

| 状態 | ファイル名 | 想定尺 | 録画内容 |
| :---: | --- | :---: | --- |
| [ ] | `clips/action_demo_digest.mp4` | 約 60 秒 | `ActionGameSample` のタイトル → ステージ 1 → ジャンプ・コイン → ポーズ → ステージ 2 遷移のダイジェスト |
| [ ] | `clips/admin_and_setup.mp4` | 約 40 秒 | `Window > SymphonyFramework > Setup` と `Symphony Administrator` のタブ切替 |

### `#00-B`（`VideoProduction/projects/00b-action-sample/clips/`）

| 状態 | ファイル名 | 想定尺 | 録画内容 |
| :---: | --- | :---: | --- |
| [ ] | `clips/import_and_boot.mp4` | 約 45 秒 | Package Manager > `Samples` > `Action Game Sample` Import → `Setup` 全 ON → 初回自動シーン登録 |
| [ ] | `clips/scene_hierarchy_suite.mp4` | 約 50 秒 | Play Mode 中にタイトル → ステージ 1 → ステージ 2 へ切り替わる Hierarchy（`Hud` が残る様子） |
| [ ] | `clips/pause_and_audio.mp4` | 約 45 秒 | 敵が動いている状態で `Esc` ポーズ（UI 動作・再開）とタイトルでの音量スライダー操作 |
| [ ] | `clips/debug_hud_and_save.mp4` | 約 40 秒 | `Shift + D + P` で Debug HUD 表示（保持シーン名表示）とクリア後の記録更新・再起動時の保持確認 |

### `#00-C`（`VideoProduction/projects/00c-hands-on/clips/`）

| 状態 | ファイル名 | 想定尺 | 録画内容 |
| :---: | --- | :---: | --- |
| [ ] | `clips/upm_and_enum.mp4` | 約 60 秒 | UPM git URL 導入 → `Setup` → Build Settings 追加で `SceneListEnum.cs` が自動生成される瞬間 |
| [ ] | `clips/attributes_live.mp4` | 約 45 秒 | `ReadOnly` / `TagSelector` / `SceneNameSelector` / `SubclassSelector` の Inspector 操作 |
| [ ] | `clips/runtime_playmode.mp4` | 約 60 秒 | `Partitura` 登録・`Attacca` 遷移・`Sonority` BGM・`Manuscript` 保存・Debug HUD 確認 |

### `#01`（`VideoProduction/projects/01-attacca/clips/`）

| 状態 | ファイル名 | 想定尺 | 録画内容 |
| :---: | --- | :---: | --- |
| [ ] | `clips/crossload_demo.mp4` | 約 45 秒 | `CrossLoadAsync`（`LoadFirst` / `Overlap` 等）でシーンが切り替わる Hierarchy と Game View |
| [ ] | `clips/admin_attacca.mp4` | 約 30 秒 | `Symphony Administrator > Attacca` パネルのロード状態・Stretto・Suite 表示 |

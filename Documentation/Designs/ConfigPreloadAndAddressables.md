# 設定データの同梱とAddressablesへの自動登録

Issue: [SymphonyFramework#262](https://github.com/HIBIKI5201/SymphonyFramework/issues/262)

実装: [PR #266](https://github.com/HIBIKI5201/SymphonyFramework/pull/266)

## 目的

設定アセットを `Resources` フォルダなしでビルドへ同梱する。あわせて、指定したフォルダをAddressablesへ自動登録し、登録漏れを防ぐ。

## 公開API

- `CommandLine.SyncAddressables`
- `Constant.SETTINGS_RUNTIME_PATH`
- `Project Settings > SymphonyFramework > Addressable Registration`（既定は無効）

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Editor/Configs/ConfigAssetLocator.cs` | 設定アセットの検索、作成、登録 |
| `Editor/Configs/ConfigBuildProcessor.cs` | ビルドの直前に登録を確かめる |
| `Editor/AddressableRegistration/` | 登録の計画、実行、Analyzeの規則 |
| `Runtime/Configs/ConfigProvider.cs` | Preloaded Assetsからの読み込み |
| `Tests/Editor/ConfigAssetLocatorTests.cs` | 置き場と登録の要否 |
| `Tests/Editor/AddressableRegistrationPlannerTests.cs` | 登録の計画 |

## 依存方向

Addressablesに触れるのはEditorの登録処理だけとし、`SYMPHONY_ADDRESSABLES` で囲む。登録内容の計算は、Addressablesの型を使わないPlannerへ分ける。

## エラー処理

Addressablesを初期化していないプロジェクトには、設定を勝手に作らない。期待どおりの状態なら書き込まない。

## 影響範囲

新しいプロジェクトの設定は `Assets/Settings/SymphonyFramework/` に作られる。既存の `Assets/Resources/SymphonyFramework/` はそのまま読み、移動しない。

## テストの置き場と種別

EditMode。置き場の判断と、登録の計画を確かめる。

## 動作確認手順

1. 新しいプロジェクトで設定が作られ、Preloaded Assetsへ入ることを確かめる。
2. プレイヤービルドで設定が読めることを確かめる。
3. Addressable Registrationを有効にし、登録とAnalyzeの表示を確かめる。

## バージョン判断

機能の追加のため minor（7.6.0）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

上の設計のとおり。登録は、専用グループ `SymphonyFramework` で行う。

### 設計から変えた点

Issueの「配下の大きな実データ」に当たる生成物がFrameworkに無かったため、Addressables側は利用者がフォルダを選ぶ形にした。

### 検証結果

- 2026-12-25にUnity 6000.3.28f1で、全変更をまとめた7.9.0を確認した。コンパイルはエラー0件、警告0件、PlayModeは24件すべて成功した。EditModeは1093件中1087件成功で、失敗のうち5件は検証用PCに残っていた `.meta` だけの旧フォルダによる `RuntimeFolderLayoutTests`、1件は `AddressableRegistrationPlannerTests` のテストの書き方の誤りである。後者は直した後の再実行で成功した。
- Addressables 2.10.3を入れ、`SYMPHONY_ADDRESSABLES` が有効な状態でコンパイルできた。
- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- プレイヤービルドで、`Resources` の外に置いた設定が読めること。
- Addressablesへの実際の登録と、Analyzeの表示。

### 振り返り

既存の設定を自動で移すと、利用側のProject Settingsに予期しない差分が出る。古い置き場を読み続ける形なら、移行の作業が要らない。

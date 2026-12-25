# Editorツールをコマンドラインから実行する

Issue: [SymphonyFramework#206](https://github.com/HIBIKI5201/SymphonyFramework/issues/206)

実装: [PR #265](https://github.com/HIBIKI5201/SymphonyFramework/pull/265)

## 目的

パッケージの出力やenumの生成などを、画面の操作なしに `-batchmode -executeMethod` で実行できるようにする。CIや自動化から、失敗を終了コードで判断できることを条件にする。

## 公開API

`SymphonyFramework.Editor.CommandLine` の静的メソッド。

- `ExportPackages` / `ImportPackages`
- `GenerateEnums` / `GeneratePauseCategories` / `GenerateFolders`
- `InstallPackages` / `ValidateBuild` / `MigrateLegacyNames`

値は `-symphonyPipeline` のような `-symphony` で始まる引数で渡す。自作の出力手順のため、`AssetStoreToolsPackageExportContext.ReportFailure` と `Failures` も加える。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Editor/CommandLine/CommandLine.cs` | 入口 |
| `Editor/CommandLine/Internal/CommandLineArguments.cs` | 引数の解釈 |
| `Editor/CommandLine/Internal/CommandLineImportSession.cs` | assembly reloadをまたぐ取り込みの管理 |
| `Tests/Editor/CommandLine*Tests.cs` | 引数、選択、取り込みの状態の検査 |

## 依存方向

Editorだけに置く。画面とコマンドラインは、同じ処理を呼ぶ。

## エラー処理

失敗は例外にし、終了コード1で終わる。知らない `-symphony` 引数も失敗にする。綴りの誤りを黙って無視しないためである。

## 影響範囲

enumの生成は、書き終えてから戻るようになる。画面からの操作は変わらない。

## テストの置き場と種別

EditMode。引数の解釈、対象の選択、取り込みの完了判定を確かめる。

## 動作確認手順

1. Editorを閉じ、`-batchmode -quit -projectPath <path> -executeMethod SymphonyFramework.Editor.CommandLine.ValidateBuild` を実行する。
2. 終了コードとログを確かめる。
3. 取り込みは `-quit` を付けずに実行し、完了後に閉じることを確かめる。

## バージョン判断

APIの追加のため minor（7.5.0）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

上の設計のとおり。取り込みは、リビジョンの一致で完了を確かめてからEditorを閉じる。

### 設計から変えた点

enumの書き込みを同期に変えた。非同期のままだと `-quit` で途中終了し、失敗も呼び出し側へ届かなかった。

### 検証結果

- 2026-12-25にUnity 6000.3.28f1で、全変更をまとめた7.9.0を確認した。コンパイルはエラー0件、警告0件、PlayModeは24件すべて成功した。EditModeは1093件中1087件成功で、失敗のうち5件は検証用PCに残っていた `.meta` だけの旧フォルダによる `RuntimeFolderLayoutTests`、1件は `AddressableRegistrationPlannerTests` のテストの書き方の誤りである。後者は直した後の再実行で成功した。
- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- 実際のバッチモードの起動と、終了コード。

### 振り返り

`ImportPackage` は呼び出しから戻った後に進む。`-quit` と組み合わせられない処理は、文書でも分けて書く必要がある。

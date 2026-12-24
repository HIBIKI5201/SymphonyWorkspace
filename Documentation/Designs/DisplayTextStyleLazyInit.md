# DisplayTextのGUIStyleを初回描画時に作る

Issue: [SymphonyFramework#223](https://github.com/HIBIKI5201/SymphonyFramework/issues/223)

実装: [PR #263](https://github.com/HIBIKI5201/SymphonyFramework/pull/263)

## 目的

`[DisplayText]` を付けたフィールドを持つPrefabやシーンがあると、Unity Searchの検索インデックスの構築が `NullReferenceException` で失敗する。Drawerの生成時に `EditorStyles.label` を参照しており、GUIスキンを読み込まないワーカーでは値が無いためである。描画しない環境でも例外を出さないようにする。

## 公開API

変更しない。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Editor/AttributeDrawer/DisplayTextDecoratorDrawer.cs` | `GUIStyle` を初回の描画時に作る |
| `Tests/Editor/DisplayTextDecoratorDrawerTests.cs` | 生成しただけでは `GUIStyle` を作らないことを確かめる |

## 依存方向

変えない。Editorの中で完結する。

## エラー処理

例外を握りつぶさず、参照する時期だけを移す。

## 影響範囲

Inspectorの見た目は変わらない。

## テストの置き場と種別

EditMode。ワーカーそのものは再現できないため、生成時に `GUIStyle` を作らないことを条件にする。

## 動作確認手順

1. `[DisplayText]` を使うPrefabがあるプロジェクトで検索インデックスを作り直す。
2. Consoleに例外が出ないことを確かめる。

## バージョン判断

修正だけのため patch（7.3.1）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

- `GUIStyle` の遅延生成。
- `main` へ直接入っていた #261（設定アセットの上書き防止と、`DebugHUDConfig` の既定IDの固定）を `develop` へ取り込んだ。
- 7.3.0 で更新が漏れていたバージョン表記と、識別子の型の変更でコンパイルできなくなっていた `SuiteViewModelTests` を直した。

### 設計から変えた点

Issueの修正に加えて、`develop` に無かった #261 の取り込みと、7.3.0 の更新漏れの修正を含めた。含めないと次のリリースで修正が失われ、テストもコンパイルできないためである。

### 検証結果

2026-12-25にUnity 6000.3.28f1で、#223と#228をまとめた7.4.0のブランチを確認した。コンパイルはエラー0件、警告0件、PlayModeは21件すべて成功した。EditModeは1027件中1022件成功で、失敗した5件はすべて `RuntimeFolderLayoutTests` である。検証用PCに残っていた、`.meta` だけの旧フォルダ（`Runtime/Audio` など6件）を検出したもので、旧フォルダを除いた再実行はしていない。
- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- 実際のプロジェクト（SymphonyKillChord）での検索インデックスの再構築。

### 振り返り

`main` へ直接マージした修正は `develop` へ戻さないと消える。着手時に両者の差を確かめると早く気づける。

# 開発環境でだけ動くログとSymphonyDebugシンボル

Issue: [SymphonyFramework#228](https://github.com/HIBIKI5201/SymphonyFramework/issues/228)

実装: [PR #264](https://github.com/HIBIKI5201/SymphonyFramework/pull/264)

## 目的

開発用のログとツールを、Editor、Development Build、`SymphonyDebug` シンボルを定義したビルドでだけ動かす。Runtimeに散らばる `#if UNITY_EDITOR` を、条件付きメソッドの呼び出しへそろえる。

## 公開API

- `Logger.LogDirectForDebug` / `NewTextForDebug` / `AddTextForDebug` / `LogTextForDebug`
- `Constant.DEBUG_SYMBOL`（`"SymphonyDebug"`）

いずれも `UNITY_EDITOR`、`DEVELOPMENT_BUILD`、`SymphonyDebug` の3つの `[Conditional]` を付ける。条件に合わないビルドでは、引数の評価ごと呼び出しが消える。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Runtime/Debug/Logger.cs` | 開発環境用のログ |
| `Core/Constant.cs` | シンボル名の定数 |
| `Runtime/ 配下の各サービス` | `#if` を条件付きメソッドへ置き換え |
| `Tests/Editor/LoggerDebugSymbolTests.cs` | 条件の指定を確かめる |
| `Tests/Editor/FrameworkLoggingTests.cs` | Runtimeに `#if` が戻らないことを確かめる |

## 依存方向

変えない。

## エラー処理

エラー、例外、セーブデータの復元に失敗した警告は、すべてのビルドに残す。配布後の不具合を追えなくなるためである。

## 影響範囲

リリースビルドでは、通常ログと使い方の警告が出なくなる。

## テストの置き場と種別

EditMode。属性とソースの検査で確かめる。

## 動作確認手順

1. Development Buildでログが出ることを確かめる。
2. リリースビルドで通常ログが出ないことを確かめる。
3. `SymphonyDebug` を定義したリリースビルドで出ることを確かめる。

## バージョン判断

APIの追加のため minor（7.4.0）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

上の設計のとおり。`StopWatch` とPartituraの状態ログも、Development Buildで動くようにした。

### 設計から変えた点

`GetFrameworkAbsolutePath` と `ObjectIdUtil` の `#if` は残した。UnityEditorの型の参照とUnityのバージョン差のためで、条件付きメソッドにはできない。

### 検証結果

2026-12-25にUnity 6000.3.28f1で、#223と#228をまとめた7.4.0のブランチを確認した。コンパイルはエラー0件、警告0件、PlayModeは21件すべて成功した。EditModeは1027件中1022件成功で、失敗した5件はすべて `RuntimeFolderLayoutTests` である。検証用PCに残っていた、`.meta` だけの旧フォルダ（`Runtime/Audio` など6件）を検出したもので、旧フォルダを除いた再実行はしていない。
- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- 各ビルドでのログの有無。

### 振り返り

条件を `SymphonyDebug` だけにすると、Editorでも利用側の設定が必要になる。3つを並べることで、設定なしで要件を満たせた。

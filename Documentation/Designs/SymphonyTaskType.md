# 非同期の戻り値SymphonyTask

Issue: [SymphonyFramework#115](https://github.com/HIBIKI5201/SymphonyFramework/issues/115)

実装: [PR #268](https://github.com/HIBIKI5201/SymphonyFramework/pull/268)

## 目的

`UnityEngine.Awaitable` と `Utility.Awaitable` では書けない用途と、避けられない割り当てを解消する。

| 用途 | 使うAPI |
| --- | --- |
| 最初に終わった1件だけを待つ | `WhenAny` |
| 1つの処理を複数箇所から待つ、保存する | `Preserve`、`SymphonyTaskCompletionSource` |
| 待たずに実行し、失敗は見落とさない | `Forget` |
| 頻繁に呼ぶ非同期メソッドの割り当てを無くす | 戻り値を `SymphonyTask` にする |

## 公開API

- `SymphonyTask` / `SymphonyTask<T>`。asyncメソッドの戻り値に使える値型
- `WhenAll` / `WhenAny` / `Preserve` / `Forget` / `WithoutResult`
- `From` / `AsTask` / `AsAwaitable`
- `SymphonyTaskCompletionSource` / `SymphonyTaskCompletionSource<T>`

通常のタスクは1回だけ待てる。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Runtime/Utility/SymphonyTask/` | 公開型とawaiter、method builder |
| `Runtime/Utility/SymphonyTask/Internal/` | 回収して再利用する状態と、完了の通知 |
| `Tests/Editor/SymphonyTask*Tests.cs` | EditModeテスト21件 |
| `Tests/Runtime/SymphonyTaskRuntimeTests.cs` | フレームをまたぐ待機 |

## 依存方向

Utilityに置き、ほかのサービスへ依存しない。

## エラー処理

- 2回目の `await` は `InvalidOperationException` にする。回収後の状態は世代番号で見分ける。`FromResult` や中断せずに終わったメソッドのように、回収する状態を持たないタスクは例外にならず、同じ値を返す。どちらかは呼び出し側から区別できないため、1回だけ待つことを契約とする。
- `Forget` した処理の例外はConsoleへ出す。キャンセルは出さない。

## 影響範囲

既存APIの戻り値は変えない。`ExecutionContext`（`AsyncLocal`）は引き継がない。

## テストの置き場と種別

EditModeとPlayMode。

## 動作確認手順

1. EditModeとPlayModeのテストを実行する。
2. IL2CPPでビルドし、ジェネリックなmethod builderが動くことを確かめる。

## バージョン判断

公開型の追加のため minor（7.8.0）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

上の設計のとおり。フレーム待ちや時間待ちは独自に持たない。`SymphonyTask` の中でもUnityの `Awaitable` を待てるためである。

### 設計から変えた点

ロードマップの115-0から115-2を1 Roundにまとめた。115-3の試験移行と115-4の既存APIの移行は行っていない。既存APIの戻り値を変える利点が、互換性を失う不利益に見合わないためである。

### 検証結果

- 2026-12-25にUnity 6000.3.28f1で、全変更をまとめた7.9.0を確認した。コンパイルはエラー0件、警告0件、PlayModeは24件すべて成功した。EditModeは1093件中1087件成功で、失敗のうち5件は検証用PCに残っていた `.meta` だけの旧フォルダによる `RuntimeFolderLayoutTests`、1件は `AddressableRegistrationPlannerTests` のテストの書き方の誤りである。後者は直した後の再実行で成功した。
- `SymphonyTask` のテスト21件がUnityでも成功し、再生中の動作も確かめた。
- 追加したEditModeテスト21件を、Unityの型を代用した.NET 8のDebugとReleaseで実行し、すべて成功した。
- 1回の呼び出しあたりの割り当て（.NET 8、Release）は次のとおり。Unityでは測っていない。

| 戻り値 | 中断なし | 1回中断 |
| --- | --- | --- |
| `SymphonyTask<int>` | 0 B | 0 B |
| `Task<int>` | 72 B | 160 B |
| `ValueTask<int>` | 0 B | 168 B |

- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- IL2CPPビルドでの動作と、Unity上での割り当て。

### 振り返り

「Awaitableでは足りない用途」を先に表へまとめたことで、作らないもの（独自のフレーム待ち、既存APIの移行）を決められた。

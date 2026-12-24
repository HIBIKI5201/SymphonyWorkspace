# サンプルをAssets内で編集し書き戻す

Issue: [SymphonyWorkspace#64](https://github.com/HIBIKI5201/SymphonyWorkspace/issues/64)

実装: この設計書と同じPR。

## 目的

`Samples~` はUnityのインポート対象外のため、サンプルを直接開いてテストできない。`Assets/` へ取り込んで編集とテストを行い、結果を `Samples~` へ書き戻せるようにする。取り込みの仕組みは[SampleImporter.md](SampleImporter.md)にある。

## 公開API

なし。ワークスペースのEditorツールだけを変える。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Assets/Editor/Samples/SampleFolderPair.cs` | 取り込み先と `Samples~` の比較とコピー |
| `Assets/Editor/Samples/SampleStateEnum.cs` | 状態の種類 |
| `Assets/Editor/Samples/Tests/SampleFolderPairTests.cs` | 比較とコピーのテスト9件 |
| `Assets/Editor/Scripts/SymphonySampleImporter.cs` | 状態の表示、書き戻し、編集中のサンプルの保護 |
| `Assets/Tests/Samples/SampleSceneSmokeTests.cs` | 取り込んだサンプルのシーンを再生するPlayModeテスト |

## 依存方向

ワークスペースだけに置く。パッケージからは参照しない。比較とコピーはUnityEditorに依存しない型へ分ける。

## エラー処理

両方が変わっているときは、上書きの前に確認を出す。置き換えは、元のフォルダを退避してから行い、失敗したら戻す。版の更新で古い取り込み先を消す前に、書き戻していない編集があれば別の場所へ残す。

## 影響範囲

取り込みの操作は変わらない。最後にそろえた時点の記録を `Library/SymphonySamples` に置く。

## テストの置き場と種別

EditModeとPlayMode。どちらもワークスペース側に置く。

## 動作確認手順

1. サンプルを取り込み、1ファイルを編集する。
2. ウィンドウに「Assets側に、書き戻していない変更があります」と出ることを確かめる。
3. 書き戻し、submoduleの `Samples~` に差分が出ることを確かめる。

## バージョン判断

パッケージを変えないため更新しない。

## この Round で触るバージョン関連ファイル

なし。

## 実施レポート

### 実装した内容

上の設計のとおり。`AGENTS.md` と `Documentation/CONTRIBUTING.md` に手順を加えた。

### 設計から変えた点

なし。

### 検証結果

- `SampleFolderPairTests` 9件を.NETで実行し、すべて成功した。

### 未実施の確認

- `SymphonySampleImporter` のUnityでのコンパイルと、画面の操作。
- `SampleSceneSmokeTests` の実行。

### 振り返り

比較とコピーをUnityから切り離したことで、Editorを使わずにテストできた。

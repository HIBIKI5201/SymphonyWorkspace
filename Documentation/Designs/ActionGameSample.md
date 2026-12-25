# 全モジュールを使う2Dアクションゲームのサンプル

Issue: [SymphonyWorkspace#65](https://github.com/HIBIKI5201/SymphonyWorkspace/issues/65)

実装: [PR #269](https://github.com/HIBIKI5201/SymphonyFramework/pull/269)

## 目的

Runtimeのモジュールを組み合わせる書き方を、1本の動くゲームで示す。機能ごとのサンプルでは、モジュール同士のつなぎ方が分からないためである。

## 公開API

追加しない。Package Managerに `Action Game Sample` が増える。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Samples~/Runtime/ActionGameSample/Scripts/` | C# 12ファイル |
| `Samples~/Runtime/ActionGameSample/*.unity` | 入口、タイトル、HUD、ステージ2つ |
| `Samples~/Runtime/ActionGameSample/*.asset` | カタログと、ステージのSuite 2つ |
| `Samples~/Runtime/ActionGameSample/Sprites、Sounds` | 画像13枚、音6件 |
| `scripts/make_action_sample_assets.py` | 画像と音を作るスクリプト（ワークスペース側） |

## 依存方向

サンプルはパッケージの公開APIだけを使う。

## エラー処理

シーンが未登録のときは、登録するボタンを出す。モジュールが無効のときは、有効にする手順を出す。

## 影響範囲

パッケージの容量が増える。取り込まない限り、利用側のコンパイルには影響しない。

## テストの置き場と種別

サンプルにはテストを置かない。シーンの再生は、ワークスペースの `SampleSceneSmokeTests` で確かめる。

## 動作確認手順

1. Package Managerから `Action Game Sample` を取り込む。
2. `ActionGameSample.unity` を開き、画面のボタンでシーンを登録する。
3. 再生し、タイトル、2ステージ、結果、記録の保存までを確かめる。
4. ポーズ中にゲームだけが止まることを確かめる。

## バージョン判断

サンプルの追加のため minor（7.9.0）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

| モジュール | 使い方 |
| --- | --- |
| Partitura | 状態と音を各シーンへ渡す |
| Attacca | タイトルのロード |
| Suite | ステージの切り替え。共有するHUDは閉じない |
| Manuscript | 記録の保存 |
| Sonority | BGMと効果音 |
| Fermata | ゲームだけを止めるポーズ |
| Debug | 失敗した処理の例外をログへ出す |
| `SymphonyTask` | 全体の流れを1つのasyncメソッドで進める |

### 設計から変えた点

- 当たり判定にPhysics 2Dを使わず、マス目との判定を持たせた。利用側のPhysics設定に左右されないためである。
- シーンとアセットのYAMLは、Unityを使わず `FermataSample.unity` などを元に書いた。画像と音はスクリプトで生成し、CC0とした。

### 検証結果

- 2026-12-25にUnity 6000.3.28f1で再生した。タイトル、ステージ1、ステージ2、結果まで進み、再生中のエラーは0件だった。コイン、敵を踏む動作、針、穴、時間切れ、ポーズ、残機、記録の保存も動いた。プレイヤーを対象の近くへ移して試したもので、コースの通しは確認していない。
- 再生して3件の不具合が見つかり、直した。旗の下側に当たり判定が無い（7.9.1）。タイトルの背景色が直前のステージのまま残る（7.9.1）。ステージの途中でPlay Modeを止めると、`Fermata` と `HUD` の解除が未初期化のエラーになる（7.10.1、Frameworkの修正）。直した後に、ステージ中、ポーズ中、タイトルの3場面で止め、エラーが0件になったことを確かめた。
- サンプルとRuntimeのC#を、Unity 2021.3の参照アセンブリと不足する型の代用品でコンパイルし、エラー0件だった。Unityでのコンパイルの代わりにはならない。
- 移動の計算を再現した探索で、両ステージのゴールと全コインに到達できることを確かめた。敵は考慮していない。
- 残機、時間切れ、記録の更新を.NET 8で確かめた。
- 参照するGUIDがすべて存在することを確かめた。
- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- コースを通しで走ったときの操作感と難しさ、音の聞こえ方。
- Unityで保存し直したときに、シーンとアセットに出る差分。

### 振り返り

YAMLを手で書くと、Unityが補う項目を確かめられない。最初にUnityで開いて保存し直す工程が要る。

到達できることを計算で確かめても、触れたときの判定までは確かめられなかった。Unityで1周遊ぶ確認は省けない。

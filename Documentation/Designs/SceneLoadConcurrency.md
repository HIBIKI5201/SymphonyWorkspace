# シーンロードの並行処理と失敗時の復元

## 目的

監査台帳の SF-20〜SF-28 と、`LoadSceneMode.Single` の2件の問題を解消する。対象はAttacca（統合されたSuiteを含む）。[SceneCrossLoad.md](./SceneCrossLoad.md) の Round 3 までを前提とする。

## 決めたこと

| 項目 | 決定 | 理由 |
| --- | --- | --- |
| 同じシーンの並行ロード（SF-20） | 進行中の処理へ合流する | Unityへ二重に要求すると、同名のシーンが2つ残る |
| キャンセル（SF-20、SF-22） | 呼び出し側の待機だけを終える。待つ側がいなくなったロードは、終わった後に片付ける | Unityのロードは中断できない |
| アンロードのキャンセル（SF-22） | 始まった処理は最後まで進める | `Unloading`のまま止まると、再試行できない |
| 完了の順序（SF-21） | ロード → 注入と初期化 → `Complete` → Active Scene → `WhenLoaded` | 初期化前のシーンを、使えるものとして公開しない |
| 初期化の失敗（SF-21） | シーンを片付け、元の例外を投げる | 使えないシーンが追跡に残らない |
| `Single` | 眠らせてロード → 前を眠らせる → Active Sceneを替える → 起こす → 初期化 → 前をアンロード | 失敗したときに前のシーンへ戻れる。同じ型のサービスも入れ替えられる |
| `Single`とSuite | Suiteが保持するシーンは眠らせず、残す | 消すと、Suiteの保持の記録が実態と食い違う |
| `IInitializeAsync`（SF-23） | `IsDone`は成功だけを表す。実行中の呼び出しは合流する | 失敗を完了と取り違えると、再試行できない |
| 表示用のViewModel（SF-24、SF-28） | 購読者がいる間だけ通知を受け、一覧を作る。`ReactiveProperty`は使わない | 管理パネルを開いていないときの処理を無くす |
| Suiteの失敗（SF-25、SF-26） | 使えなかったシーンの保持を解く。再試行では状態を`Loading`へ戻す | 保持が残ると、後から単体でロードしたシーンをアンロードできない |
| Suiteの層の境界（SF-27） | `SuiteService`は`ISuiteEntryReader`と`SuiteSceneRequest`だけに依存する | ApplicationからInfrastructureとAttaccaの型への参照を無くす |

`Single`だけはActive Sceneを初期化の前に替える。初期化中に生成したオブジェクトが、これから消えるシーンへ入るのを防ぐためである。

## 振る舞いの変更

- 初期化が終わるまで、状態は`Loading`のままになる。`WhenLoaded`とAdditiveのActive Sceneの切り替えも、初期化の後になる。
- `InitializeAsync`の中で自分のシーンの`LoadAsync`か`WaitForLoadAsync`を待つと、終わらない。
- 初期化に失敗したシーンと、待つ側がいなくなったロードのシーンは、自動でアンロードされる。
- `Single`でロードするシーンは、いったん眠ってから起きるため、`OnEnable`が2回走る。
- ルートGameObjectに複数ある`IInjectable`と`IInitializeAsync`は、最初の1つではなく、すべてを処理する。

## 制限

Suiteのロードを始めた時点で、利用側が同じシーンをロードしている途中だった場合、そのシーンはSuiteの持ち物として扱う。

## Unityで確認する項目

> **2026-12-26 の確認結果**: パッケージの d0e0f52（7.11.1 に修正を加えたもの）を Unity 6000.3.28f1 で確認した。コンパイルはエラー0件、EditMode 1,330件と PlayMode 40件はすべて成功した。StandaloneWindows64 向けのスクリプトのコンパイルも、リリースと開発の両方でパッケージのエラーは無かった。以下のうち、画面や操作の目視、実機のビルドは引き続き未実施である。

- コンパイル、EditModeテスト（`SceneLoadConcurrencyTests`、`InitializeAsyncTests`を含む）、PlayModeテスト
- `Single`で、前のシーンの`OnDisable`、次のシーンの`OnEnable`、初期化、前のシーンのアンロードの順に進むこと
- `Single`で初期化に失敗したとき、前のシーンが動き続けること
- Play Mode中に`Attacca`パネルを開閉しても、一覧が更新され続けること
- スクリプトで生成した`.meta` 8件に、Unityが差分を出さないこと

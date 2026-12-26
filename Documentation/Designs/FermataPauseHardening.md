# Fermataの待機・通知の修正と割り当て削減

出典: 監査台帳 SF-36、SF-37、SF-38、Issue [#168](https://github.com/HIBIKI5201/SymphonyFramework/issues/168)

実装: [PR #278](https://github.com/HIBIKI5201/SymphonyFramework/pull/278)

## 目的

ポーズ中に待機が進む不具合と、1件の失敗で一部の対象だけが止まり残る不具合を直す。あわせて、対象の登録と解除のたびに起きる割り当てを減らす。

型別カテゴリー（#168）は 6.10.0〜6.14.0 で実装済みである（[PauseCategory.md](PauseCategory.md)）。残っていたのは、`McpTools.GetPauseJson` がカテゴリー別の状態を返さない点だけで、文書には返すと書かれていた。ここで加える。

## 公開API

シグネチャは変えない。動きは次のように変わる。

| 対象 | 変更前 | 変更後 |
| --- | --- | --- |
| `NextFrameAsync` / `WaitUntilAsync` | ポーズ中は1フレームだけ余分に待つ | 解除されるまで待つ |
| `Pause()` / `Resume()` の例外 | 残りの通知を中断し、`SetPause` の呼び出し元へ伝わる | ログへ出し、残りの対象への通知を続ける |
| `AddPauseChangedHandler` の購読者の例外 | 残りの購読者へ届かずに伝わる | 残りへ届けてから、最初の1件を伝える |
| 破棄済みの対象 | `Pause()` を呼ぶ | 呼ばずに登録を外し、開発環境で警告する |
| 通知の中でのポーズ状態の変更 | 進行中の通知へ割り込む | 状態はすぐ変わり、通知は後ろへ並ぶ |
| `McpTools.GetPauseJson` | 全体だけ | `categories`（`name` / `paused` / `pausableCount`）を加える |

## 設計判断

- **通知はキューに並べる。** 割り込ませると、まだ停止を受け取っていない対象へ再開が先に届き、その後に停止が届いて、解除後も止まったまま残る。
- **対象の例外は握り、購読者の例外は伝える。** 購読者の例外を伝えることは既存の契約（`PauseServiceTests`）である。対象は互いに無関係なので、1件の失敗を全体へ広げない。
- **破棄済みの判定は、公開の入口から関数で渡す。** Application層をUnityの型へ依存させず、EditModeテストで差し替えられる。
- **条件の再評価はしない。** `WaitUntilAsync` は条件が一度成立すれば、ポーズ解除後に再開する。解除時に条件を見直すと、一瞬だけ成立する条件で待ち続ける。
- **ViewModelは購読者が居る間だけServiceへ接続する。** `ReactiveProperty<T>` は使わず、現在値のプロパティとeventで公開する（監査台帳のSF-02、SF-05、SF-38の方針判定）。
- **カテゴリーの解決結果は型ごとに持ち続ける。** 型が実装するinterfaceは実行中に変わらないため、Domain Reloadが無くても古くならない。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Runtime/Fermata/Fermata.cs` / `Fermata.Waiting.cs` | 状態の操作と、待機・遅延処理への分割 |
| `Runtime/Fermata/Internal/Application/FermataService.cs` | 通知のキュー、例外と破棄済みの扱い |
| `Runtime/Fermata/Internal/Application/PausableRegistry.cs` | カテゴリー別の索引 |
| `Runtime/Fermata/Internal/Domain/CategoryResolver.cs` | 解決結果のキャッシュ |
| `Runtime/Fermata/Internal/View/FermataViewModel.cs` | 購読中だけの接続 |
| `Editor/Administrator/UITK/CS/FermataWindow.cs` | 新しい通知への接続 |
| `Editor/Debug/McpTools.cs` | カテゴリー別のJSON |

## 影響範囲

`NextFrameAsync` を呼ぶループは、ポーズ中に進まなくなる。1フレームの遅れだけを前提にしていたコードは止まって見える。`Pause()` の例外を `SetPause` の呼び出し元で捕まえていたコードは、捕まえられなくなる。

## テストの置き場と種別

| テスト | 検証すること |
| --- | --- |
| `PauseServiceTests` | 例外、破棄済み、通知中の解除と状態変更、購読者の例外の順序 |
| `PausableRegistryTests` | 解除と全消去が索引へ反映されること |
| `PauseCategoryResolverTests` | 2回目の解決が同じ一覧を返すこと |
| `PauseViewModelTests` | 購読中だけ接続すること、例外の分離、破棄 |
| `FermataTests` | `DestroyImmediate` した `ScriptableObject` が登録から外れること |
| `McpToolsTests` | カテゴリー別のJSON |
| `FermataAwaitableRuntimeTests`（PlayMode） | 5フレームのポーズ中に待機が完了しないこと |

## 実施レポート

実施日: 2026-12-25 / バージョン: 未定（マージ時に決める）

`release_round.py preflight` は、変更前からある 7.3.0 のCHANGELOGの指摘を除いて通過した。変更した `.cs` は構文解析で誤りが無いことだけを確かめた。

### 未実施の確認

> **2026-12-26 の確認結果**: パッケージの d0e0f52（7.11.1 に修正を加えたもの）を Unity 6000.3.28f1 で確認した。コンパイルはエラー0件、EditMode 1,330件と PlayMode 40件はすべて成功した。StandaloneWindows64 向けのスクリプトのコンパイルも、リリースと開発の両方でパッケージのエラーは無かった。以下のうち、画面や操作の目視、実機のビルドは引き続き未実施である。

Unity Editorの無い環境で実装したため、次は未実施である。

1. コンパイル（エラー0・警告0）
2. EditModeとPlayModeのテスト
3. Play Mode 2往復
4. `Symphony Administrator` の Fermata パネルが、開いたままポーズ操作と対象の増減へ追従すること
5. `McpTools.GetPauseJson()` をPlay Mode中に呼んだ結果
6. スクリプトで生成した `Fermata.Waiting.cs.meta` を、Unityが再生成しないこと

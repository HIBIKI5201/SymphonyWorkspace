# 自動登録を、すべてのStartより前に反映する

作業フォルダー: `Assets/SymphonyFramework`（ブランチ `fix/auto-registration-before-start`）。版は 7.11.2。

## 問題

ビルドしたPlayerの最初のシーンで、`Component` の `Auto Register` による登録が `Start` に間に合わない。Playerビルドテスト（[PlayerBuildTest.md](./PlayerBuildTest.md)）で、Monoの3構成すべてで再現した。`Documentation~/Modules/Partitura.md` の SL-07 は、同じフレームの `Start` より前に登録すると約束している。

## 原因

同期フェーズを `Update.ScriptRunBehaviourUpdate` の直前にだけ入れていた。[ServiceLocateFrameworkLifecyclePhase.md](./ServiceLocateFrameworkLifecyclePhase.md) は、`Start` が必ずこの中で呼ばれると仮定している。実際には、Unityは有効化の後に最初に訪れたスクリプト実行の段階で `Start` を呼ぶ。Playerの最初のシーンでは、それが `Update` より前になる。

## 対処

同じtickを、`Start` を呼びうる次の各段階の直前にも入れる。

| 区分 | 段階 |
| --- | --- |
| `EarlyUpdate` | `ScriptRunDelayedStartupFrame` |
| `FixedUpdate` | `ScriptRunBehaviourFixedUpdate` |
| `Update` | `ScriptRunBehaviourUpdate`（これまでどおり） |
| `PreLateUpdate` | `ScriptRunBehaviourLateUpdate` |

- `OnEnable` での即時登録には戻さない。同じフレームの中で有効化と無効化をしたものを登録しない、今の動作が変わる。
- 保留が無いtickは、すぐに戻る。
- `Update` の段階が無い場合は、これまでどおり例外にする。ほかの段階が無い場合は続ける。利用側がPlayerLoopから外していれば、そこで `Start` も呼ばれない。
- 公開APIは変えない。登録が反映される時点は、早くなることはあっても遅くはならない。

## テスト

- EditMode（`SymphonyFrameworkLifecycleLoopTests`）: 4つの段階それぞれの直前にあること、入れ直しても増えないこと、取り除くと残らないこと。
- PlayMode（`PartituraComponentRuntimeTests`）: `FixedUpdate`、`Update`、`LateUpdate` で有効化しても、`Start` で取得できること。
- Playerビルドテスト: 「Componentの自動登録」が成功すること。最初のシーンの段階はEditorでは再現しないため、これが修正の確認になる。

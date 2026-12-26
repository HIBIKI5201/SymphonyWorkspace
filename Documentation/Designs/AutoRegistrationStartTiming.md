# 自動登録を、すべてのStartより前に反映する

作業フォルダー: `Assets/SymphonyFramework`（ブランチ `fix/auto-registration-before-start`）。版は 7.11.2。

## 問題

ビルドしたPlayerの最初のシーンで、`Component` の `Auto Register` による登録が `Start` に間に合わない。Playerビルドテスト（[PlayerBuildTest.md](./PlayerBuildTest.md)）で、Monoの3構成すべてで再現した。`Documentation~/Modules/Partitura.md` の SL-07 は、同じフレームの `Start` より前に登録すると約束している。

## 原因

同期フェーズを `Update.ScriptRunBehaviourUpdate` の直前にだけ入れていた。[ServiceLocateFrameworkLifecyclePhase.md](./ServiceLocateFrameworkLifecyclePhase.md) は、`Start` が必ずこの中で呼ばれると仮定している。実際には、Unityは有効化の後に最初に訪れたスクリプト実行の段階で `Start` を呼ぶ。Playerの最初のシーンでは、それが `Update` より前になる。

実行中に有効化したオブジェクトでも間に合っていなかった。Editorで `Start` が呼ばれた段階を測った結果は次のとおりで、どれも7.11.1では `Start` の時点で未登録だった（Unity 6000.3.28f1）。

| 有効化した場所 | `Start` が呼ばれた段階 |
| --- | --- |
| `FixedUpdate` | `FixedUpdate.ScriptRunDelayedFixedFrameRate` |
| `Update` | `Update.ScriptRunDelayedDynamicFrameRate` |
| `LateUpdate` | `PostLateUpdate.ScriptRunDelayedDynamicFrameRate` |
| コルーチン | `PreLateUpdate.ScriptRunBehaviourLateUpdate` |

## 対処

同じtickを、`Start` を呼びうる次の各段階の直前にも入れる。

| 区分 | 段階 |
| --- | --- |
| `EarlyUpdate` | `ScriptRunDelayedStartupFrame` |
| `FixedUpdate` | `ScriptRunBehaviourFixedUpdate` |
| `FixedUpdate` | `ScriptRunDelayedFixedFrameRate` |
| `Update` | `ScriptRunBehaviourUpdate`（これまでどおり） |
| `Update` | `ScriptRunDelayedDynamicFrameRate` |
| `PreLateUpdate` | `ScriptRunBehaviourLateUpdate` |
| `PostLateUpdate` | `ScriptRunDelayedDynamicFrameRate` |

- `OnEnable` での即時登録には戻さない。同じフレームの中で有効化と無効化をしたものを登録しない、今の動作が変わる。
- 保留が無いtickは、すぐに戻る。
- `Update` の段階が無い場合は、これまでどおり例外にする。ほかの段階が無い場合は続ける。利用側がPlayerLoopから外していれば、そこで `Start` も呼ばれない。
- 公開APIは変えない。登録が反映される時点は、早くなることはあっても遅くはならない。

## テスト

- EditMode（`SymphonyFrameworkLifecycleLoopTests`）: 7つの段階それぞれの直前にあること、入れ直しても増えないこと、取り除くと残らないこと。
- PlayMode（`PartituraComponentRuntimeTests`）: `FixedUpdate`、`Update`、`LateUpdate`、コルーチンで有効化しても、`Start` で取得できること。
- Playerビルドテスト: 「Componentの自動登録」が成功すること。最初のシーンの段階はEditorでは再現しないため、これが修正の確認になる。

## 実施レポート

2026-12-27、Windows、Unity 6000.3.28f1、パッケージ `e05ce91`。

- EditMode 1336件、PlayMode 44件がすべて成功した。
- Playerビルドテストは、Monoの3構成と `validate-on-build` が成功した。7.11.1で失敗していた「Componentの自動登録」も成功した。
- **IL2CPPは未確認。** 確認したPCにモジュールが無い。
- 最初の案は、遅延実行の3段階を入れていなかった。足したPlayModeテストが失敗し、`Start` が呼ばれた段階を測って見つけた。

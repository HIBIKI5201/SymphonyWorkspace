# Partituraの登録と待機を安全にする

出典: 残タスク統合実装計画（v7.10.2基準）の SF-12、SF-13、SF-15、SF-16、SF-17、SF-18

実装: [PR #279](https://github.com/HIBIKI5201/SymphonyFramework/pull/279)

## 目的

設計監査で見つかった、次の問題を直す。着手時の `develop`（7.10.2）で、6件とも残っていることを確かめた。

| ID | 問題 |
| --- | --- |
| SF-12 | `Component` がシリアライズできない `System.Type` を持ち、ビルドでは `null` になるため自動登録が動かない |
| SF-13 | 表示側がいなくても、登録1件ごとに一覧の並べ替えとObject名の取得を行う |
| SF-15 | 待機callbackを `DynamicInvoke` で呼び、先頭の例外で残りの待機が止まる |
| SF-16 | 待機の一覧が別スレッドから変更され得る。`WhenRegistered` が破棄済みのObjectを渡す。`Destroy` が解放後に登録を除去する |
| SF-17 | 破棄済みの登録が残り、同じ型を登録できなくなる |
| SF-18 | ApplicationがUnityEngineを、ViewがApplicationを直接参照する。`Partitura.cs` が731行ある |

## 公開API

追加と削除は無い。次の結果が変わる。

- `IsRegistered` は、登録したUnity Objectが破棄済みなら `false` を返す。
- 破棄済みの登録が残っている型は登録し直せる。破棄済みの候補の登録は `false` を返す。
- `WhenRegistered` は破棄済みのObjectを渡さず、次の登録を待つ。
- 待機callbackの例外は `TargetInvocationException` に包まれず、残りの待機を実行した後に伝播する。複数なら `AggregateException` になる。

## 設計判断

- **型の解決**: `_target.GetType()` を使う。保存していた `_targetType` は一度もシリアライズされていないため、削除してもデータは失われない。
- **表示側の購読**: `ReactiveProperty<T>` を使わず、読み取りプロパティと `event` にする。台帳の SF-02 と SF-05 で廃止が決まっているためである。
- **DTO**: 台帳の指定どおり `readonly ref struct` にし、`in` で1件ずつ渡す。一覧として保持できないため、View側に `PartituraViewItem` を置く。
- **ServiceのeventをViewModelが直接購読する規約からの変更**: 台帳の SF-18 の「Adaptor経由Push化」に従い、`PartituraPresenter` を挟む。[DesignPhilosophy.md](../DesignPhilosophy.md) の一般規約は変えていない。
- **ログ設定**: `PartituraLogOption` はそのまま残す。Editorが値を注入するRuntime側の入れ物であり、[CodeGuidelines.md](../CodeGuidelines.md) の形に合っている。`#if UNITY_EDITOR` は7.4.0で無くなっていた。
- **通常のクラス**: Unity Objectではない登録は破棄を判定できない。`LifetimeEnum.Scene` でも、シーンのアンロードでは解除しない。

## テストの置き場と種別

- EditMode: `PartituraRegistryTests`、`PartituraServiceTests`、`PartituraPendingRegistrationTests`、`PartituraQueryTests`、`PartituraViewModelTests`、`PartituraTests`
- PlayMode: `PartituraComponentRuntimeTests`

## バージョン判断

公開APIを変えない不具合の修正のため patch。版はほかの残タスクと合わせて、マージの段階で決める。

## 実施レポート

実施日: 2026-12-25

### 実装した内容

上の設計のとおり。`Partitura.cs` は登録、照会、待機、ライフサイクルの4ファイルに分けた（注入は従来から別ファイル）。

### 設計から変えた点

無し。

### 検証結果

差分の通読、構文の検査、`release_round.py preflight` の機械検査だけを行った。

### 未実施の確認

> **2026-12-26 の確認結果**: パッケージの d0e0f52（7.11.1 に修正を加えたもの）を Unity 6000.3.28f1 で確認した。コンパイルはエラー0件、EditMode 1,330件と PlayMode 40件はすべて成功した。StandaloneWindows64 向けのスクリプトのコンパイルも、リリースと開発の両方でパッケージのエラーは無かった。以下のうち、画面や操作の目視、実機のビルドは引き続き未実施である。

- Unityでのコンパイル、EditModeとPlayModeのテスト。
- Play Modeの2往復と、Partituraパネルの表示。
- Playerビルドでの `Component` の自動登録。
- スクリプトで生成した `.meta` 8件を、Unityが書き換えないこと。

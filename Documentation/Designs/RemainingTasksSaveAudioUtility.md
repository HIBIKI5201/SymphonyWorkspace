# 残タスクの実装（セーブ・音声・Utility・旧名の転送）

元の計画: 残タスク統合実装計画（v7.10.2基準）の SF-29〜35、SF-39・40、SF-43〜46

| 対象 | PR |
| --- | --- |
| Manuscript（SF-29〜34） | [#281](https://github.com/HIBIKI5201/SymphonyFramework/pull/281) |
| Sonority（SF-39・40） | [#282](https://github.com/HIBIKI5201/SymphonyFramework/pull/282) |
| Utility（SF-43〜46） | [#284](https://github.com/HIBIKI5201/SymphonyFramework/pull/284) |
| Runtime/Obsolete（SF-35） | [#285](https://github.com/HIBIKI5201/SymphonyFramework/pull/285) |

## 目的

監査で挙がった、データの破損を検出できない、操作が重なると結果が不定になる、割り当てが多い、といった指摘を直す。

## 決めたこと

### Manuscript

- 読み込みの結果（そのまま復元、既定値の作成、控えからの復元、破損）は `LoadWithResultAsync` の `LoadResult<T>` で返す。既存の `LoadAsync` は残す。
- 同じ型への操作は1つずつ順番に通す。待機に `SemaphoreSlim` を使わない。WebGLではスレッドプールを使えないためである。
- 再読み込みと削除ではインスタンスを差し替える。取得済みのインスタンスを持ち続ける利用側は、取り直しが必要になる。
- ファイルへ保存する `FileLoaderStrategy` を加える。

### Sonority

- キーで音を鳴らす `Play` / `TryPlay` と、出力を差し替える `IAudioOutputPort` を加える。
- 同時に鳴らせる数の上限は、1グループにつき16とする。

### Utility

- `Tween` の補間は型ごとに1回だけ選び、ボックス化をなくす。`curve` の値は開始値から終了値までの割合として扱う。
- `VisualElement` の既存のコンストラクタは、生成と同時に初期化を始める動きのままにする。Editorの7画面とUXMLからの生成が依存しているためである。開始を遅らせる場合は、追加したコンストラクタと `CreateAsync` を使う。
- `BackGroundThreadAction` は `async void` で失敗を伝えられないため非推奨にし、`BackgroundThreadActionAsync` へ寄せる。

### 旧名の転送

- `SymphonyFramework.Obsolete` アセンブリへ分け、依存を「転送 → 本体」の一方向にする。
- `LoadRequest` と、それを受け取る `Attacca.LoadAsync` は、`Attacca` の `partial` のため本体に残す。
- `using` の行だけは参照の追加なしで通るよう、6.x の名前空間の目印を本体に残す。

## 影響範囲

- 自前の asmdef から旧名の Facade か `Suite` を使う利用側は、参照へ `SymphonyFramework.Obsolete` を足す必要がある。
- `curve` 付きの `Tween` を使う利用側は、通知される値が変わる。
- 詳細は各PRの本文に書いた。

## 実施レポート

実装、テストの追加、利用者向けの文書とHTMLの更新まで終えた。

確認したこと:

- `.cs` の構文検査はエラー0件
- `.meta` の欠落なし
- `release_round.py preflight` のNGは、以前からある CHANGELOG 7.3.0 の1件だけ

### 未実施の確認

> **2026-12-26 の確認結果**: パッケージの d0e0f52（7.11.1 に修正を加えたもの）を Unity 6000.3.28f1 で確認した。コンパイルはエラー0件、EditMode 1,330件と PlayMode 40件はすべて成功した。StandaloneWindows64 向けのスクリプトのコンパイルも、リリースと開発の両方でパッケージのエラーは無かった。以下のうち、画面や操作の目視、実機のビルドは引き続き未実施である。

- Unityでのコンパイル、EditMode／PlayModeのテスト（追加したテストも未実行）
- `.asmref` を置いた2フォルダが `SymphonyFramework` アセンブリへ入ること
- Addressablesで読み込んだUXMLを解放した後の表示
- Sonorityの実際の発音と、同時発音数の上限
- WebGLを含むPlayerビルドでの `FileLoaderStrategy` の保存と読み込み

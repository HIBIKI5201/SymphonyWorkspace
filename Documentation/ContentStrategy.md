# コンテンツ方針 — 解説動画とドキュメントの存在意義・差別化設計

このドキュメントは、Symphony Framework における **解説動画**（`VideoProduction/` / YouTube）、**ドキュメント**（`Assets/SymphonyFramework/Documentation~/` / GitHub Pages / Unity 同梱 HTML）、および **AI エージェント向け案内**（`AGENTS.md` / `AgentUsage.md`）の 3 メディアについて、それぞれの存在意義・役割分担・差別化施策・運用ライフサイクルを定義する正本です。

Markdown の書式や節順序は [`DocumentationGuidelines.md`](./DocumentationGuidelines.md)、更新トリガーは [`CONTRIBUTING.md`](./CONTRIBUTING.md#6-変更に応じて同時に更新するもの)、動画制作パイプラインの手順は [`VideoProduction/README.md`](../VideoProduction/README.md) を参照してください。

---

## 1. 全体像（なぜ両輪を持つのか）

初見の利用者が **概念を 2〜3 分で掴む負荷** と、実装中の利用者が **正しいシグネチャ・例外・境界条件を 10 秒で引く負荷** は性質が異なります。両方を 1 つの媒体へ詰め込むと、動画は冗長になって最後まで見られず、ドキュメントは解説トークで薄まりリファレンスとして引きづらくなります。

そこで本プロジェクトでは、**「入口とメンタルモデルの動画」** と **「網羅性と検索性のドキュメント」** に役割を完全に分離し、両者をマニフェスト（`videos.json`）と相互導線で結びます。

---

## 2. 存在意義と役割分担

| 観点 | 解説動画（`VideoProduction/`・YouTube） | ドキュメント（`Documentation~/`・Pages・同梱 HTML） | AI エージェント向け（`AGENTS.md`・`AgentUsage.md`） |
| --- | --- | --- | --- |
| **存在意義** | **2〜3 分で「なぜ必要か・どう動くかの絵」を掴む入口メディア** | **実装中に 10 秒で引き、仕様確認・コピペ・問題解決を完結させる正本リファレンス** | **エージェントが規約違反や誤用なく実装・検証するための機械可読な契約** |
| **想定シーン** | 導入前の検討、最初の触り始め、チームへの紹介、移動・作業合間のインプット | コーディング中、エラー・例外発生時、設計上の比較検討、バージョン移行時 | `Assets/` 配下への実装依頼、利用コードの検証実行時 |
| **主役となる内容** | 1. Unity 標準機能だけの課題感<br>2. 音楽用語コンセプト（Attacca / Partitura 等）の直感<br>3. 図解による実行順・優先度・状態遷移のイメージ<br>4. 最小 1 ケースの動作イメージ<br>5. 関連モジュール・詳細ドキュメントへの誘導 | 1. 7.0.0 ソースと 100% 同期した公開 API リファレンス（引数・既定値・戻り値・例外）<br>2. 類似 API / モジュール間の使い分け判断表<br>3. 複数モジュール連携を含む実践コードレシピ<br>4. 例外・症状ベースの逆引きトラブルシュート<br>5. 6.x → 7.0.0 移行表・非推奨一覧・Editor 設定仕様 | 1. 名前空間 → モジュール文書への最短索引<br>2. 守るべき常時制約・禁止事項<br>3. `McpTools` や PlayMode 2 往復などの検証手順 |
| **あえてやらないこと** | ・全オーバーロード / 引数 / 既定値の読み上げ<br>・詳細な例外条件表・設定項目網羅<br>・細かいバージョン移行手順（再収録コストが高いため） | ・動画と重複する長い導入トーク・コンセプトの言い直し<br>・フレームワーク内部実装のクラス図（`ModuleInternals.md` の責務） | ・API 説明や長いコード例の複製（モジュール文書へ委譲） |

---

## 3. 差別化施策（ドキュメントならではの価値）

動画の内容をテキストに書き起こしただけのドキュメントを作らないため、ドキュメント側では次の **コンテンツ施策** と **Web / HTML UX 施策** を標準実装します。

### 3.1 コンテンツ面の差別化

1. **使い分け判断表（任意節 `## 使い分け`）**:
   - 「`Attacca`（シーン名 / `SuiteAsset`） vs `SceneManager`」「`Get` vs `TryGet` vs `GetAsync` vs `PartituraReference`」「`GetSource` vs `TryGetSource`」のように、実務で迷う境界を 1 表で即決できるようにする。
2. **実践レシピ（`## 実践レシピ`）**:
   - 動画が「最小 1 パターンの理解」に絞るのに対し、ドキュメントでは「起動〜遷移〜初期化待機」「独自 `LoaderStrategy` の実装」「ポーズカテゴリー階層と `PausableTweening` 連携」「`UnityEngine` 同名型（`Awaitable` / `Component` / `Logger` / `VisualElement`）のエイリアス運用」など、そのままプロジェクトへ貼れる実践コードを置く。
3. **網羅的 API リファレンス（`## APIリファレンス`）**:
   - 主要クラス・構造体・Enum・例外について、メソッドシグネチャ・既定値・戻り値・送出例外・役割を漏れなく表形式で掲載する。
4. **逆引きトラブルシュート（`## うまくいかないとき`）**:
   - 現象・エラー型名（`NotRegisteredException` / `InitializationException` / `OperationException` / `SuitePlanException` 等）・原因仕様・対処を対応づけ、動画で扱えないエラー解決を完結させる。

### 3.2 Web / 同梱 HTML UX 面の差別化（`scripts/build_module_docs.py`）

動画では不可能な「能動的な検索・ジャンプ・コピー・閲覧補助」を HTML ビルド時に標準組み込みします（外部 CDN やオンライン通信に依存しない構成とし、Unity の `Window > SymphonyFramework > Documentation` から開くローカル `file://` 環境でも全機能が動作します）。

| 機能 | 仕組みと狙い |
| --- | --- |
| **オフライン全文検索（`Ctrl+K` / `⌘+K` / `/`）** | ビルド時に `Documentation~/Html/assets/search-index.js` を生成し、型名・メソッド名・機能 ID・例外名・日本語見出し・本文から即座に該当セクションへジャンプできる |
| **追従 TOC サイドバー（ページ内目次）** | `h2` / `h3` を自動抽出し、デスクトップでは右サイドバー追従・モバイルでは折りたたみ目次として表示。スクロール中の現在位置をハイライトする |
| **ワンクリックコードコピー** | すべてのコードブロックへ言語ラベルと Copy ボタンを付与し、実践レシピをそのままエディタへ貼り付けられるようにする |
| **見出しアンカーコピー（`#`）** | 各 `h2` / `h3` のリンクをワンクリックでコピーし、Issue・PR・チームチャットでのセクション共有を容易にする |
| **前後モジュールナビゲーション** | `MODULE_ORDER` に沿ってモジュール間を順次読み進められる Prev / Next カードをページ末尾へ配置する |
| **YouTube 解説動画埋め込み枠（`videos.json` 連動）** | `Documentation~/videos.json` に定義された動画をページ冒頭直下へ 16:9 レスポンシブ枠として自動差し込みする（下記 §4） |

---

## 4. 相互導線と YouTube 公開運用フロー

### 4.1 ドキュメント → 動画（`Documentation~/videos.json`）

各ページの動画埋め込み枠は Markdown へ生 HTML を書かず、単一のマニフェスト [`Assets/SymphonyFramework/Documentation~/videos.json`](../Assets/SymphonyFramework/Documentation~/videos.json) で一元管理します。

```json
{
  "channelUrl": "",
  "playlistUrl": "",
  "docsBaseUrl": "https://hibiki5201.github.io/SymphonyFramework/",
  "videos": {
    "Modules/Attacca": {
      "episode": "#1",
      "title": "Attacca — 切れ目なく次のシーンへ",
      "duration": "約2分30秒",
      "summary": "SceneManager単体との違い、Additiveロード、優先度、IInitializeAsyncの流れを2分半で解説。",
      "youtubeId": ""
    }
  }
}
```

- **キー規約**: `Documentation~/` からの相対パス（拡張子なし、`index` または `Modules/<Module>`）。存在しない文書キーがあると `scripts/build_module_docs.py` がエラーで停止する。
- **`youtubeId` が空のとき**: 16:9 の公開予約プレースホルダー（シリーズ番号・タイトル・2〜3 分概要・チャンネル導線）を描画する。
- **`youtubeId` を設定したとき**: `https://www.youtube-nocookie.com/embed/{youtubeId}?rel=0` のレスポンシブ `<iframe>` と「YouTube で開く」ボタンを描画する。
- **ローカル `file://` 環境のフォールバック**: Unity 同梱 HTML を `file:///...` で直接開いた環境では埋め込みプレイヤーがブラウザ制約（Error 153 等）を受けやすいため、`docs.js` が `location.protocol === "file:"` を検知して「ローカル閲覧中のため YouTube で開く」カードへ自動で切り替える。

**YouTube 公開後の反映手順**:
1. `Assets/SymphonyFramework/Documentation~/videos.json` の該当モジュールの `youtubeId`（例: `"dQw4w9WgXcQ"`）と、必要なら `playlistUrl` を記入する。
2. `python scripts/build_module_docs.py` を実行して `Documentation~/Html/` を再生成する。
3. 生成物をパッケージ側ブランチへコミットする。

### 4.2 動画 → ドキュメント

- 各台本の終盤（`common/outro.txt` および個別 `script.txt`）で、詳細なオーバーロード・実践コード・逆引きはドキュメント（GitHub Pages / Unity 内の `Window > SymphonyFramework > Documentation`）へ案内する。
- 動画概要欄には対象モジュールページの直リンク（`docsBaseUrl` + `Modules/<Module>.html`）を記載する。

---

## 5. 更新ライフサイクル

| 変更内容 | ドキュメント（`Documentation~/`） | 解説動画（`VideoProduction/`・YouTube） |
| --- | --- | --- |
| 公開 API の追加・変更・削除 | **同じ PR 内で必ず更新し、HTML を再生成する** | 公開 API・型名の大幅変更（メジャー更新）や入口の変更時に台本改訂・再生成を検討する |
| パッチ修正・軽微な挙動調整 | 挙動・注意点が変わる節のみ即時更新する | 原則として再収録しない（詳細はドキュメントを参照させる） |
| 新規モジュール追加 | `Modules/<New>.md` を作成し、`index.md` と `build_module_docs.py` の `MODULE_ORDER` へ追加する | 主要ランタイム機能なら `videos.json` へ予約枠を登録し、続編を制作する |

# コンテンツ方針 — 解説動画とドキュメントの連携・役割設計

このドキュメントは、Symphony Framework における **解説動画**（`VideoProduction/` / YouTube）、**ドキュメント**（`Assets/SymphonyFrameWork/Documentation~/` / GitHub Pages / Unity 同梱 HTML）、および **AI エージェント向け案内**（`AGENTS.md` / `AgentUsage.md`）の 3 メディアについて、それぞれの存在意義・役割分担・UX 設計・運用ライフサイクルを定義する正本です。

Markdown の書式や節順序は [`DocumentationGuidelines.md`](./DocumentationGuidelines.md)、更新トリガーは [`CONTRIBUTING.md`](./CONTRIBUTING.md#6-変更に応じて同時に更新するもの)、動画制作パイプラインの手順は [`VideoProduction/README.md`](../VideoProduction/README.md)、全面刷新の全体計画は [`DocumentationAndVideoOverhaulPlan.md`](./DocumentationAndVideoOverhaulPlan.md) を参照してください。

---

## 1. 全体像（単体完結 × 相互補完）

従来の「動画＝2〜3 分の薄い入口」「ドキュメント＝導入を省いた API 辞書」という完全分離は、動画が中途半端になりドキュメントも取っ付きにくくなる原因になりました。

本プロジェクトでは方針を転換し、**「読む派はドキュメント単体で 0→1 導入から実装まで完結でき、見る派は動画単体で全体像と実機動作が腹落ちする」** という **単体完結 × 相互補完** を基本原則とします。コンセプトや導入手順が動画とドキュメントの両方に載ることは許容・推奨します。

---

## 2. 存在意義と役割分担

| 観点 | 解説動画（`VideoProduction/`・YouTube） | ドキュメント（`Documentation~/`・Pages・同梱 HTML） | AI エージェント向け（`AGENTS.md`・`AgentUsage.md`） |
| --- | --- | --- | --- |
| **存在意義** | **実機映像と図解で「全体像・設計意図・Unity 上の動き」を腹落ちさせる学習メディア** | **0→1 チュートリアルから逆引きレシピ・網羅的 API リファレンスまで完結する正本** | **エージェントが規約違反や誤用なく実装・検証するための機械可読な契約** |
| **想定シーン** | 導入前の全体把握、`ActionGameSample` でのスタートアップ、空プロジェクトからのハンズオン、モジュール単位の深掘り | 導入手順の確認、コーディング中の仕様参照、エラー解決、設計比較、バージョン移行 | `Assets/` 配下への実装依頼、利用コードの検証実行 |
| **主役となる内容** | 1. 実ゲーム（`ActionGameSample`）の PlayMode 動作と Hierarchy/Inspector 実画面<br>2. 音楽用語とモジュール連携のメンタルモデル<br>3. スライド図解＋実機操作＋コード解説のハイブリッド進行<br>4. よくつまずくポイントの実演 | 1. **チュートリアル**（`QuickStart.md` / `SamplesGuide.md`）<br>2. **逆引きハウツー**（`Recipes.md` / 各モジュール実践レシピ）<br>3. **解説・設計**（`GlossaryAndArchitecture.md` / `Architecture.md` / Before-After 比較）<br>4. **API リファレンス＆逆引きトラブルシュート**（長大な表は `:::details` で折りたたみ） | 1. 名前空間 → モジュール文書への最短索引<br>2. 守るべき常時制約・禁止事項<br>3. `McpTools` や PlayMode 検証手順 |
| **あえてやらないこと** | ・全オーバーロード / 引数 / 既定値の読み上げ<br>・細かいバージョン移行の網羅表（再収録コストが高いため） | ・フレームワーク内部実装のクラス図（`ModuleInternals.md` の責務） | ・API 説明や長いコード例の複製（モジュール文書へ委譲） |

---

## 3. ドキュメントの 4 層構造と HTML UX 設計

### 3.1 Diátaxis ベースの 4 層情報設計

1. **チュートリアル（学ぶ）**: `QuickStart.md`（15 分で動かす 0→1 導入）、`SamplesGuide.md`（2D アクションサンプル `ActionGameSample` 解剖）
2. **ハウツー（解決する）**: `Recipes.md`（複数モジュール連携の逆引きレシピ）、各モジュール文書の「実践レシピ」「うまくいかないとき」
3. **解説・設計（理解する）**: `index.md`、`GlossaryAndArchitecture.md`（音楽用語チートシート＆全体連携図）、`Architecture.md`
4. **リファレンス（調べる）**: 各モジュール文書の「API リファレンス」、`EditorTools.md`、`Migration7.md`、`Deprecations.md`

### 3.2 同梱 HTML のダーク特化 UX（`scripts/build_module_docs.py`）

Unity の `Window > SymphonyFramework > Documentation` から開くローカル `file://` 環境および GitHub Pages で外部 CDN 依存ゼロで動作します。背景は **ダークテーマ固定（`#0d1117` ベース）** とし、ダーク環境での視認性と情報階層を最適化します。

| 機能 | 仕組みと狙い |
| --- | --- |
| **3 カラムレイアウト＋常設左サイドバー** | 左にカテゴリ別全ページナビ、中央に本文、右に追従 TOC を配置。タブレット／モバイルではドロワーと折りたたみ TOC へ自動切替 |
| **オフライン C# シンタックスハイライト** | ビルド時に純 Python トークナイザで `csharp` / `json` / `bash` / `yaml` を GitHub Dark 配色で着色 |
| **画像・GIF・コールアウト・折りたたみ・比較タブ** | `![alt](path)`、`> [!NOTE]`〜`[!CAUTION]`、`:::details`、`:::tabs`、`:::cards` を標準サポートし、スクショと Before/After 比較で直感的に理解できる構成にする |
| **Mermaid ダークテーマ統一** | `scripts/mermaid-dark.json` を適用して SVG を生成し、ダーク背景に馴染む図解を描画 |
| **オフライン全文検索（`Ctrl+K` / `⌘+K` / `/`）** | ビルド時に `Documentation~/Html/assets/search-index.js` を生成し、型名・メソッド名・機能 ID・例外名・本文を即座に検索 |
| **YouTube 解説動画埋め込み枠（`videos.json` 連動）** | ページ冒頭に 1 本または複数本の動画・チャプター一覧・`verifiedVersion` を自動描画（`file://` 時はローカル閲覧用カードへ自動フォールバック） |

---

## 4. 解説動画の 3 トラック構成と尺ルール

一律「2〜3 分」の尺制限は廃止し、役割に応じた適正尺と **スライド図解＋Unity 実機キャプチャ＋PlayMode 動作** のハイブリッド演出を採用します。

| トラック | ラインナップ | 想定尺 | 役割 |
| --- | --- | :---: | --- |
| **Track A：スタートアップ＆入口** | `#00-A` 全体概要＆実機デモ<br>`#00-B` 2D アクションサンプル（`ActionGameSample`）スタートアップ解説<br>`#00-C` 初心者ハンズオン（ゼロから組む実践入門） | 8〜15 分 | 導入判断〜サンプル解読〜空プロジェクトからの自走までを完結させる最優先トラック |
| **Track B：コアモジュール深掘り** | `#01` Attacca（`Movimento`/`Stretto`）〜 `#07` Debug | 5〜8 分/本 | 概念図→Unity 実画面＆PlayMode→コード解説→つまずきポイントの順で定着させる |
| **Track C：開発支援・Editor・Utility** | `#08` InspectorAttributes & AutoEnumGenerator<br>`#09` Administrator & ProjectStructureTools & BuildValidation<br>`#10` Utility 厳選ピックアップ | 5〜8 分/本 | 導入直後から効く時短・自動化ツールを実画面で紹介 |

---

## 5. 相互導線と `videos.json` 運用フロー

### 5.1 ドキュメント → 動画（`Documentation~/videos.json`）

各ページの動画枠は [`Assets/SymphonyFrameWork/Documentation~/videos.json`](../Assets/SymphonyFrameWork/Documentation~/videos.json) で一元管理します。1 ページに単一オブジェクトまたは配列で複数動画を定義できます。

```json
{
  "channelUrl": "",
  "playlistUrl": "",
  "docsBaseUrl": "https://hibiki5201.github.io/SymphonyFramework/",
  "videos": {
    "index": [
      {
        "episode": "#00-A",
        "title": "SymphonyFramework 全体概要＆実機デモ",
        "duration": "約10分",
        "verifiedVersion": "7.11.1",
        "summary": "ActionGameSample の実機映像を交え、全モジュールの関係と導入メリットを一気通貫で解説します。",
        "youtubeId": "",
        "chapters": [
          { "time": "0:00", "label": "素のUnityで起きる5つのつらさ" }
        ]
      }
    ]
  }
}
```

- **キー規約**: `Documentation~/` からの相対パス（拡張子なし、`index`, `SamplesGuide`, `Modules/<Module>` 等）。存在しない文書キーがあるとビルドが停止します。
- **鮮度管理（`verifiedVersion` / `outdatedNote`）**: API 破壊的変更が発生したモジュール動画は、`outdatedNote` を記載するとドキュメント上の動画カードに更新中バッジが表示されます。

### 5.2 動画 → ドキュメント

- 各台本の終盤で、最新 API・実践レシピ・逆引きはドキュメント（GitHub Pages / `Window > SymphonyFramework > Documentation`）へ案内します。
- YouTube 概要欄には対象ドキュメント直リンクとチャプタータイムスタンプを必ず記載します。

---

## 6. 更新ライフサイクル

| 変更内容 | ドキュメント（`Documentation~/`） | 解説動画（`VideoProduction/`・YouTube） |
| --- | --- | --- |
| 公開 API の追加・変更・削除 | **同じ PR 内で必ず更新し、`python scripts/build_module_docs.py` で HTML を再生成する** | 破壊的変更時は `videos.json` に `outdatedNote` を付け、台本改訂・差し替え計画へ積む（旧動画は `[旧版]` を付けて限定公開移行） |
| パッチ修正・軽微な挙動調整 | 挙動・注意点が変わる節のみ即時更新する | 原則として再収録しない（詳細はドキュメントを参照させる） |
| 新規モジュール追加 | `Modules/<New>.md` を作成し、`index.md` と `build_module_docs.py` の `MODULE_ORDER` へ追加する | 主要機能なら `videos.json` へ予約枠を登録し、続編を制作する |

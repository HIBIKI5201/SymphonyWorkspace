# SymphonyFramework ドキュメント・解説動画 全面刷新計画書

- **作成日**: 2026-12-26
- **対象バージョン**: SymphonyFramework v7.11.1+（Unity 6 / 6000.0+）
- **対象範囲**:
  - パッケージ同梱ドキュメント（`Assets/SymphonyFrameWork/Documentation~/`）
  - HTML ビルド基盤（`scripts/build_module_docs.py`）
  - コンテンツ運用規約（`Documentation/ContentStrategy.md`, `Documentation/DocumentationGuidelines.md`）
  - 解説動画制作パイプラインおよび公開ラインナップ（`VideoProduction/`, `Assets/SymphonyFrameWork/Documentation~/videos.json`）

---

## 1. エグゼクティブサマリー

### 1.1 背景と課題
現状の SymphonyFramework のドキュメントおよび解説動画には、以下の 3 つの構造的な課題が存在する。

1. **ドキュメントの視認性が低い**: 画像・コールアウト・折りたたみ・C# シンタックスハイライトが存在せず、左サイドバー常駐ナビもない。ダーク背景上に真っ白な Mermaid 図と彩度の高い紫のテーブルヘッダが並ぶため、長文・長表の可読性が大きく損なわれている。
2. **ドキュメントの内容が薄く、初学者が全体像と使い方を掴めない**: 「動画と重複する導入・コンセプト説明の禁止」「列挙は表」「冒頭 50 行ルール」といった現行規約により、各ページが背景説明のない硬い API 辞書になっている。0→1 のハンズオンチュートリアルや、音楽用語（`Partitura`, `Attacca`, `Suite`, `Movimento`, `Stretto`, `Manuscript`, `Sonority`, `Fermata`）の全体マップが存在しない。
3. **動画が短すぎて中途半端・かつ一部 API が陳腐化している**: 1 本 2〜3 分の上限により、`00-overview` はスライド 5 枚・セリフ 8 行のみでコードも Unity 画面も登場しない。静止スライドのみで構成されており、`01-attacca` の台本は旧 `LoadRequest` API のままで現行 `Movimento` / `Stretto` 設計と乖離している。

### 1.2 刷新の基本方針と固定制約
- **ダーク背景固定**: テーマ切替（ライトモード）は実装せず、**ダーク背景（`#0d1117` ベース）を固定**とした上で、コントラスト・視線誘導・コード可読性・Mermaid 配色をダーク環境専用に最適化し切る。
- **オフライン・パッケージ同梱の維持**: `Window > SymphonyFramework > Documentation` からのローカル `file://` 閲覧と GitHub Pages 公開の両立を維持する。外部 CDN 依存の JS/CSS は導入せず、ビルド時生成（ゼロランタイム依存）を貫く。
- **単体完結×相互補完**: 「動画＝薄い入口、ドキュメント＝乾いた辞書」という従来の分断を廃止し、**ドキュメントだけでも 0→1 で導入・実装でき、動画だけでも全体像と実機動作が腹落ちする**構成へ転換する。
- **CI・リリース手順との互換維持**: `scripts/build_module_docs.py --check` および `release_round.py` の自動検証フローを壊さず、画像実在チェックや動画バージョン鮮度チェックを組み込んで強化する。

---

## 2. 現状の詳細監査（As-Is 分析）

### 2.1 ビルド基盤（`scripts/build_module_docs.py`）の制約一覧

| 領域 | 現状の実装 | 発生している問題 |
| :--- | :--- | :--- |
| Markdown 記法制限 | `UNSUPPORTED_PATTERNS`（80〜88行）で `![`（画像）、`<...`（生HTML）、`~~`（取り消し線）、`*`（イタリック）をビルドエラーで禁止 | Unity Inspector のスクリーンショット、動作 GIF、折りたたみ、Note/Warning 枠が一切使えない |
| レイアウト | `.doc-layout` が `minmax(0, 1fr) 15.5rem` の 2 カラム。他ページ遷移は上部ヘッダの `.nav-dropdown` のみ | 全ドキュメントの階層構造が一望できず、複数モジュールを行き来しながら学ぶ体験が悪い |
| シンタックスハイライト | `<pre><code class="language-csharp">` にプレーンテキスト出力のみ | C# コードの型・キーワード・属性・コメントが単色で視認しにくい |
| Mermaid 図 | `figure.mermaid-diagram` の背景を `#ffffff` に固定（492〜502行） | ダーク背景の中に真っ白な矩形が浮き、視覚的ノイズと目の疲労が大きい |
| テーブル装飾 | `thead th` が `--accent`（`#ab7df8`）ベタ塗り＋黒文字（524〜531行） | テーブルが多用されるページで紫の帯が連続し、本文やコードより目立ってしまう |
| ブロック引用 | `>` 記法のパーサ自体が未実装（通常段落扱い） | 注意事項・設計意図・ヒントを本文から視覚的に分離できない |
| 動画埋め込み | `videos.json` は 1 ページ 1 動画のみ、チャプター情報や対応バージョン欄なし | `index.md` に「全体概要」と「ハンズオン」を並置できず、API 更新時の乖離も検知できない |

### 2.2 ドキュメント構成・ボリューム棚卸し

#### ルート文書（`Assets/SymphonyFrameWork/Documentation~/`）
| ファイル | 現状サイズ | 現状の課題 |
| :--- | ---: | :--- |
| `index.md` | 15.7 KB | 2 列機能表からいきなり UPM JSON と生フォルダツリーへ飛ぶ。全体図・用語チートシート・学習導線がない |
| `Architecture.md` | 6.2 KB | 概念説明が簡潔すぎ、実際のゲームループ上で各モジュールがどう連携するかの具体像が弱い |
| `EditorTools.md` | 26.6 KB | 情報量は多いがスクショがゼロのため、`Symphony Administrator` の画面構成が文章から想像しにくい |
| `Migration7.md` | 22.3 KB | v6→v7 移行には有用だが、Before/After 比較タブがなく縦に長い |
| `Deprecations.md` | 10.5 KB | 廃止一覧としては機能しているが、代替先へのジャンプ導線とコールアウト強調が弱い |
| `AgentUsage.md` / `AgentVerification.md` | 5.4 / 5.6 KB | AI エージェント向け運用ガイド。一般ユーザー向け導線と左サイドバーで明確に分離すべき |

#### モジュール文書（`Assets/SymphonyFrameWork/Documentation~/Modules/` 全 13 本）
| 順序 | ファイル | サイズ | 動画状況 | 現状の主な不足 |
| :---: | :--- | ---: | :--- | :--- |
| 1 | `Partitura.md` | 16.6 KB | `#3` 公開済（2分30秒） | なぜ素の Singleton や DI コンテナではなく Partitura なのかの比較・実機構成図 |
| 2 | `Attacca.md` | 28.7 KB | `#1` 公開済（**旧API乖離**） | 情報量は最大だが長大で折りたたみなし。`Movimento`/`Stretto` の図解と最小サンプル導入を冒頭へ |
| 3 | `Suite.md` | 14.6 KB | `#2` 公開済（2分30秒） | Depends On グラフの実例スクショ（Inspector 設定画面）と `Attacca` との使い分け早見表 |
| 4 | `Manuscript.md` | 17.8 KB | `#4` 公開済（2分30秒） | セーブデータ定義〜読込〜保存の 1 本通しサンプルと LoaderStrategy 差し替え例 |
| 5 | `Sonority.md` | 13.3 KB | `#5` 公開済（2分） | `AudioConfig` と AudioMixer 設定の Unity 画面スクショ、再生〜フェード実例 |
| 6 | `Fermata.md` | 15.3 KB | `#6` 公開済（2分30秒） | ポーズ UI 連動の具体シナリオ（BGM は止めずに敵だけ止める等）のコード＆図解 |
| 7 | `Debug.md` | 14.0 KB | `#7` 公開済（2分） | Development Build HUD の実画面スクショ、ログ出力結果サンプル |
| 8 | `Utility.md` | 20.8 KB | **未制作** | 機能数が多く表が羅列状態。ユースケース別インデックスと Before/After 例が必要 |
| 9 | `InspectorAttributes.md` | 8.1 KB | **未制作** | **スクショ不在が致命的**。各属性を付けたときの Inspector 表示例が必須 |
| 10 | `AutoEnumGenerator.md` | 7.0 KB | **未制作** | 生成トリガー・設定画面・生成結果 `.cs` の実例が薄く、メリットが伝わりにくい |
| 11 | `AssetStoreToolsPackager.md` | 18.0 KB | **未制作** | エディタウィンドウ画面スクショとパッケージ出力手順のステップ化が必要 |
| 12 | `ProjectStructureTools.md` | 6.2 KB | **未制作** | 全モジュール中最薄。生成されるフォルダ構造の実例と運用メリットの補足が必要 |
| 13 | `BuildValidation.md` | 9.1 KB | **未制作** | ビルド検証エラー時の表示例と、カスタム検証ルール追加の具体例が不足 |

### 2.3 既存動画シリーズ（`VideoProduction/`・`videos.json`）の監査結果
- **制作パイプライン**: Python スクリプト（`slide_kit.py`, `synthesize.py`, `render_video.py`, `make_ymmp.py`）で静止 PNG スライド＋VOICEVOX 冥鳴ひまり（スタイル ID 14）音声＋立ち絵 PNG を合成。
- **現状の致命的課題**:
  1. `00-overview`（`hl0UhqqjGB4`, 約 2 分）はスライド 5 枚・セリフ 8 行で、「6 モジュールの名前を読み上げて git URL で入れられます」で終了しており、視聴者がフレームワークの価値・画面・コードを一切理解できない。
  2. `01-attacca`（`j8qJpjppmsU`, 約 2 分 30 秒）の台本は旧 `LoadRequest` の説明のまま放置されており、現行ドキュメント（`Movimento` / `Stretto`）と矛盾している。
  3. 8 本すべてが静止スライドのみで、実際の Unity Editor 操作、`Symphony Administrator` ウィンドウ、`ActionGameSample` の PlayMode 動作が 1 秒も映らない。
  4. `Utility` / `InspectorAttributes` / `AutoEnumGenerator` / `EditorTools` / `BuildValidation` / `ActionGameSample` の動画が存在しない。

---

## 3. 新コンテンツ戦略（`ContentStrategy.md`・`DocumentationGuidelines.md` 改定仕様）

### 3.1 Diátaxis ベースの 4 層情報設計
従来の「全ページを API リファレンス調の表で統一する」方針を撤廃し、読者の目的に応じて 4 層を明確に分離する。

| 層 | 読者の目的 | 配置先 | 文体・必須要素 |
| :--- | :--- | :--- | :--- |
| **1. チュートリアル（学ぶ）** | まず動かして感覚を掴みたい | `QuickStart.md`, `SamplesGuide.md` | 手順番号＋毎ステップの Unity スクショ＋コピペで動く完全コード |
| **2. ハウツー（解決する）** | 特定の実装を最短で組みたい | `Recipes.md`, 各モジュールの実践レシピ節 | 「〜したいとき」の見出し、Before/After 比較タブ、落とし穴の Warning 枠 |
| **3. 解説・設計（理解する）** | 全体像や設計思想を腹落ちさせたい | `index.md`, `GlossaryAndArchitecture.md`, `Architecture.md` | Mermaid ダーク図解、音楽用語チートシート、なぜその設計にしたかの背景 |
| **4. リファレンス（調べる）** | 正確な型・引数・例外を確認したい | 各モジュール文書の API 節, `Deprecations.md`, `Migration7.md` | 網羅的な表（長大な一覧は `:::details` で折りたたみ可能）、例外・制約の明記 |

### 3.2 ドキュメントと動画の新しい役割分担
- **「重複禁止」ルールを廃止**: コンセプトや導入手順がドキュメントと動画の両方に載ることを許容（むしろ推奨）する。読む派はドキュメント単体で完結でき、見る派は動画単体で全体像と操作手順を掴める状態を目指す。
- **動画の尺ルールを刷新**: 「一律 2〜3 分」を廃止し、役割に応じた適正尺（概要 8〜12 分／ハンズオン 10〜15 分／モジュール深掘り 5〜8 分）を設定する。

### 3.3 モジュール文書の新しい標準テンプレート（7 セクション構成）
`DocumentationGuidelines.md` の「冒頭 50 行ルール」「列挙は表のみ」を改定し、全 13 モジュールを以下の標準骨格で統一する。

1. **概要と解決する課題（What & Why）**: このモジュールが何の苦痛を消すのかを 2〜3 文＋要点カード／コールアウトで提示。
2. **素の Unity との比較（Before / After）**: `:::tabs` による比較コードまたは比較表で導入メリットを一目で示す。
3. **最小構成クイックスタート（3〜5 分で動かす）**: Unity Editor 側の設定スクショ＋最小の完全動作コード。
4. **仕組みとライフサイクル（図解）**: Mermaid（ダークテーマ）で状態遷移・依存関係・初期化順を可視化。
5. **実践レシピ＆他モジュール連携**: 実ゲームでよくある組み合わせ（例：`Attacca` × `Partitura` × `Fermata`）を 2〜3 パターン掲載。
6. **API リファレンス**: 主要 API は本文に表示し、詳細パラメータ表や全エラーコード一覧など長大なセクションは `:::details` で折りたたんでページの縦幅を抑える。
7. **トラブルシューティング＆関連リンク**: よくあるエラーと対処法（`> [!WARNING]` 活用）、関連モジュール、対応動画へのリンク。

---

## 4. ドキュメント基盤・UI/UX 刷新仕様（`scripts/build_module_docs.py`）

### 4.1 ダークテーマ固定のビジュアルデザイン設計
ライトモード切替は作らず、ダーク専用として視覚疲労の低減と情報階層の明確化に全振りする。

- **カラーパレット調整**:
  - ベース背景 `--bg: #0d1117`、サーフェス `--surface: #161b22`、強調サーフェス `--surface-elevated: #1c222d`、アクセント `--accent: #ab7df8` を維持。
  - **テーブルヘッダの改善**: 現行の `thead th { background: var(--accent); color: #0d1117; }` を廃止し、`background: #1f2633; color: var(--fg); border-bottom: 2px solid var(--accent);` へ変更。視認性を保ちつつ、表が多いページの圧迫感を解消する。
  - **セマンティックカラー追加（コールアウト・コード用）**:
    - Note: `#4493f8`（青） / Tip: `#3fb950`（緑） / Important: `#ab7df8`（紫） / Warning: `#d29922`（黄） / Caution: `#f85149`（赤）
- **Mermaid ダークテーマ統一**:
  - `mmdc` 実行時に `scripts/mermaid-dark.json`（`theme: "dark"`, `darkMode: true`, `background: "#161b22"`, `primaryColor: "#21262d"`, `primaryBorderColor: "#ab7df8"`, `primaryTextColor: "#e6edf3"`, `lineColor: "#8b949e"`）を渡す。
  - `mermaid_figure()` の SVG ダイジェスト算出に `mermaid-dark.json` の内容を含め、テーマ変更時に自動で再生成されるようにする。
  - `figure.mermaid-diagram` の背景を `#ffffff` から `var(--surface)`（`#161b22`）へ変更し、ダークページに完全に馴染ませる。

### 4.2 3 カラム・レスポンシブレイアウト設計
- **PC 幅（`> 1280px`）**: `[左サイドバー 16rem] | [メイン本文 minmax(0, 54rem)] | [右ページ内TOC 14.5rem]` の 3 カラム構成。
- **タブレット幅（`960px〜1280px`）**: 左サイドバー＋メイン本文の 2 カラム（右 TOC は本文上部の折りたたみ `.doc-toc-mobile` へ退避）。
- **モバイル幅（`< 960px`）**: ヘッダのメニューボタンで左サイドバーをドロワー表示。
- **左サイドバーの固定ナビ構造**:
  1. **はじめに**: トップ (`index.md`) / クイックスタート (`QuickStart.md`) / 全体像＆音楽用語マップ (`GlossaryAndArchitecture.md`) / サンプル解説 (`SamplesGuide.md`)
  2. **コアモジュール**: `Partitura` / `Attacca` / `Suite` / `Manuscript` / `Sonority` / `Fermata` / `Debug`
  3. **開発支援・ユーティリティ**: `Utility` / `InspectorAttributes` / `AutoEnumGenerator`
  4. **Editor・ビルド・配布**: `EditorTools` / `ProjectStructureTools` / `BuildValidation` / `AssetStoreToolsPackager`
  5. **実践・移行・運用**: 逆引きレシピ (`Recipes.md`) / アーキテクチャ (`Architecture.md`) / v7 移行 (`Migration7.md`) / 非推奨 API (`Deprecations.md`) / AI エージェント連携 (`AgentUsage.md`, `AgentVerification.md`)

### 4.3 Markdown 拡張記法と `UNSUPPORTED_PATTERNS` 見直し
`build_module_docs.py` のパーサを拡張し、表現力を大幅に引き上げる。

| 記法 | 構文例 | 変換先 HTML / 仕様 |
| :--- | :--- | :--- |
| **画像・GIF** | `![Symphony Administrator の設定画面](../Images/editor/admin-window.png)` | `<figure class="doc-figure"><img ... loading="lazy" /><figcaption>alt文字列</figcaption></figure>`。ビルド時に `Documentation~/Images/` から `Html/Images/` へ同期コピーし、未存在画像は `DocumentError` で検知 |
| **コールアウト** | `> [!NOTE]` / `> [!TIP]` / `> [!IMPORTANT]` / `> [!WARNING]` / `> [!CAUTION]` | `<aside class="callout callout-note">` 等。アイコンラベル＋左ボーダー色分け。通常の `> ...` は `<blockquote>` として対応 |
| **折りたたみ** | `:::details 全プロパティ一覧（28件）` 〜 `:::` | `<details class="doc-details"><summary>...</summary><div class="doc-details-body">...</div></details>`。ネスト内も Markdown パース対応 |
| **比較タブ** | `:::tabs` 内に `:::tab Before (素のUnity)` / `:::tab After (Attacca)` | オフライン動作の軽量タブ UI（`docs.js` で切替）。同一ページの複数タブや `file://` でも完全動作 |
| **インライン装飾** | `*italic*`, `~~strikethrough~~` | `<em>`, `<del>` へ変換。`UNSUPPORTED_PATTERNS` から画像・取り消し線・イタリックを解除し、危険な生 HTML タグと壊れた参照リンクのみ禁止を継続 |
| **カードグリッド** | `index.md` 用の `:::cards` 〜 `:::`（または定型リスト変換） | モジュール一覧や学習パスを 2〜3 列のカードグリッドとして描画し、トップページの視認性を抜本改善 |

### 4.4 ビルド時オフライン C# シンタックスハイライト
- 外部 CDN（Prism.js / Highlight.js の CDN）は `file://` オフライン要件に反するため、**`build_module_docs.py` 内に純 Python 製の軽量トークナイザ**を実装する（対象言語：`csharp` / `cs`, `json`, `bash` / `sh`, `yaml`）。
- GitHub Dark 準拠のトークン配色（キーワード `#ff7b72`、型・クラス名 `#ffa657` / `#79c0ff`、文字列 `#a5d6ff`、コメント `#8b949e`、数値 `#79c0ff`、属性 `[...]` `#d2a8ff`）を `<span class="tok-kw">` 等でビルド時出力する。
- コードコピーボタンは `codeEl.textContent` を取得するため、`<span>` 挿入後もコピー機能はそのまま正常動作する。

### 4.5 `videos.json` スキーマ拡張
1 ページに複数動画を配置でき、かつ API 鮮度を管理できるよう `videos.json` を拡張する（既存の単一オブジェクト形式との後方互換も維持）。

```json
{
  "channelUrl": "https://www.youtube.com/@...",
  "playlistUrl": "https://www.youtube.com/playlist?list=...",
  "docsBaseUrl": "https://hibiki5201.github.io/SymphonyFramework/",
  "videos": {
    "index": [
      {
        "episode": "#00",
        "title": "SymphonyFramework 全体概要＆実機デモ（10分でわかる全体像）",
        "duration": "約10分",
        "verifiedVersion": "7.11.1",
        "summary": "ActionGameSampleの実機映像を交え、全モジュールの関係と導入メリットを一気通貫で解説します。",
        "youtubeId": "...",
        "chapters": [
          { "time": "0:00", "label": "素のUnityで起きる5つのつらさ" },
          { "time": "2:00", "label": "ActionGameSample 実機デモ" }
        ]
      }
    ]
  }
}
```

### 4.6 画像・GIF アセット管理規約
- 保存先: `Assets/SymphonyFrameWork/Documentation~/Images/<category>/<filename>.png|webp|gif`
- 解像度上限: 幅 1280px 以下、1 ファイル原則 500KB 以下（GIF は 1.5MB 以下、必要に応じてフレームレート 10〜15fps に圧縮）。
- 撮影環境統一: Unity Editor はダークテーマ、フォントサイズ標準、対象ウィンドウのみクリーンにトリミングし、注目箇所は `#ab7df8` または `#f85149` の枠線で明示する。

---

## 5. ドキュメントコンテンツ刷新計画（全ページ別改修マトリクス）

### 5.1 新設ドキュメント（4 ページ）

| 新設ファイル | 目的 | 必須コンテンツ |
| :--- | :--- | :--- |
| `QuickStart.md` | 0→1 導入チュートリアル | UPM 導入 → `Symphony Administrator` 初期設定（スクショ） → `AutoEnumGenerator` でシーン Enum 生成 → `Attacca` でシーン遷移 → `Sonority` で BGM 再生 → `Partitura` でスコア共有、までを 15 分で完走する手順 |
| `GlossaryAndArchitecture.md` | 全体像＆音楽用語チートシート | 音楽用語（`Partitura`, `Attacca`, `Suite`, `Movimento`, `Stretto`, `Manuscript`, `Sonority`, `Fermata`）と一般的ゲーム開発用語の 1 枚対応表＋ゲーム起動〜インゲーム〜リザルトを貫く Mermaid 全体連携図 |
| `Recipes.md` | 逆引きハウツー集 | 「タイトル→インゲーム→リザルトをフェード付きで繋ぎたい」「ポーズ中も UI 音だけ鳴らしたい」「セーブデータを暗号化・クラウド対応に差し替えたい」等、複数モジュールを跨ぐ実践レシピ 8〜10 本 |
| `SamplesGuide.md` | 2Dアクションサンプル解説（スタートアップ） | Package Manager の Samples から導入する `ActionGameSample`（5 シーン構成：`ActionGameSample` / `_Title` / `_Hud` / `_Stage1` / `_Stage2`）と主要スクリプト（`_Controller`, `_Session`, `_SaveData`, `_Audio`, `_PauseCategory`, `_Catalog`）の役割をスクショ＋図解で解剖し、スタートアップ動画（`#00-B`）と連動させるガイド |

### 5.2 既存ルート文書の改修方針

| ファイル | 改修内容 |
| :--- | :--- |
| `index.md` | ヒーローセクション（1 文のコンセプト＋「15分で動かす」「2Dアクションサンプルから学ぶ」CTA）→ 音楽用語＆全体連携図 → 動画（全体概要＋2Dアクションサンプル解説＋初心者ハンズオン） → カテゴリ別モジュールカード一覧 → インストール手順へ刷新 |
| `Architecture.md` | `GlossaryAndArchitecture.md` と役割を整理し、初期化順序（`RuntimeInitializeOnLoadMethod`〜`IInitializeAsync`）・ライフサイクル・依存ルールを図解中心に厚くする |
| `EditorTools.md` | `Symphony Administrator` の各タブ画面スクショを追加し、機能ごとに `:::details` で詳細設定を整理 |
| `Migration7.md` | v6 vs v7 のコード差分を `:::tabs` で見やすく比較可能にし、破壊的変更を `> [!WARNING]` で視認性強化 |
| `Deprecations.md` | 各非推奨項目に「代替 API への直リンク」と「移行コード断片」を付記 |
| `AgentUsage.md` / `AgentVerification.md` | 左サイドバーで「AI エージェント連携」カテゴリへ分離し、一般読者の動線から切り離しつつ内容を最新化 |

### 5.3 全 13 モジュールの個別改修計画

| 優先度 | モジュール | 重点改修内容 | 必須ビジュアル（図・スクショ） |
| :---: | :--- | :--- | :--- |
| **P1** | `Attacca.md` | 長大な本文を 7 セクション構造＋`:::details` で整理。`Movimento`（移動単位）と `Stretto`（遷移演出・オプション）の役割を冒頭で図解し、素の `SceneManager` との Before/After タブを追加 | `Movimento`/`Stretto` 連携 Mermaid 図、Additive ロード時の Hierarchy スクショ、遷移フェード GIF |
| **P1** | `Partitura.md` | Singleton 地獄・シーン跨ぎ参照切れの課題から入り、`Register` / `Get` / `TryGet` / `IInjectable` の使い分けフローチャートを追加 | サービス登録〜注入ライフサイクル図、Inspector 設定スクショ |
| **P1** | `Suite.md` | `Attacca` 単体ロードとの使い分け早見表を追加。`Depends On` グラフと参照カウント保護の挙動を具体例で解説 | `Suite` ScriptableObject の Inspector スクショ、依存グラフ Mermaid 図 |
| **P1** | `Manuscript.md` | セーブデータ型定義→`LoadAsync`→`Get`→`SaveAsync` の通しサンプルと、`LoaderStrategy` 差し替え（JSON / 暗号化 / クラウド）の実装例を追加 | キャッシュ＆Loader 構造図、生成ファイル例 |
| **P1** | `Sonority.md` | `AudioMixer` 作成〜`AudioConfig` 紐付け〜`AudioGroupTypeEnum` 自動生成〜再生・音量制御の 1 本通しガイドを整備 | `AudioConfig` Inspector スクショ、AudioMixer 構成図 |
| **P2** | `Fermata.md` | 複数要因（メニュー＋演出＋ヒットストップ等）のポーズ合成と、`IPausable` カテゴリー別制御・ポーズ除外待機の実ゲーム例を追加 | カテゴリー別ポーズ判定フロー図、実機ポーズ動作 GIF |
| **P2** | `Debug.md` | HUD・Logger・StopWatch・McpTools を 4 セクションに明快分離し、それぞれの最小コードと出力結果を掲載 | Development Build HUD 実画面スクショ、ログファイル出力例 |
| **P2** | `InspectorAttributes.md` | **全属性の Before/After Inspector スクショ**を掲載し、一目で効果がわかるカタログ形式へ全面刷新 | 主要属性ごとの Unity Inspector スクショ一式 |
| **P2** | `AutoEnumGenerator.md` | 「手書き文字列のタイポをゼロにする」価値から導入し、設定〜自動生成トリガー〜生成後コード〜利用例までを実画面で解説 | Administrator 内の自動生成設定スクショ、生成前後コード比較 |
| **P3** | `Utility.md` | 機能群を用途別カテゴリ（拡張メソッド / コレクション / 非同期 / 数学等）でインデックス化し、代表的 API に Before/After コードを付与 | 用途別クイックナビ表 |
| **P3** | `ProjectStructureTools.md` | フォルダ生成ルール・テンプレート構造の全体図とチーム開発での活用手順を追記してボリュームを倍増 | 生成されるフォルダツリー実例スクショ、設定ウィンドウスクショ |
| **P3** | `BuildValidation.md` | デフォルト検証項目の一覧化、エラー検知時の Unity Console スクショ、カスタムバリデータ実装レシピを追加 | ビルド検証ダイアログ／Console スクショ |
| **P3** | `AssetStoreToolsPackager.md` | 配布パッケージ作成のステップ・バイ・ステップ手順と出力前チェックリストを整理 | Packager ウィンドウスクショ、出力構成図 |

---

## 6. 動画シリーズ刷新計画（構成・尺・制作パイプライン）

### 6.1 新ラインナップ全体設計（3 トラック構成）

従来の「全 8 本・各 2〜3 分・スライドのみ」を解体し、視聴者の習熟度に応じた 3 トラックへ再編する。

#### Track A：スタートアップ＆入口（最優先制作・3 本）
| ID | タイトル案 | 想定尺 | 形式 | 目的 |
| :--- | :--- | :---: | :--- | :--- |
| `#00-A` | **SymphonyFramework 全体概要＆実機デモ — 10 分でわかる全体像と導入メリット** | 8〜10 分 | スライド図解＋Unity 実機デモ＋コード | 旧 `#0` を完全置換。フレームワークの全体像・音楽用語の意味・導入メリットを一気通貫で腹落ちさせる |
| `#00-B` | **【スタートアップ】2Dアクションサンプル（`ActionGameSample`）完全解説 — 動くゲームで学ぶ導入＆設計** | 10〜12 分 | Unity 実機プレイ＋Hierarchy/Inspector＋コード解説 | **スタートアップの中核回**。Package Manager からサンプルを入れて動かし、5 シーンと各モジュールが実ゲームでどう噛み合っているかを一望する |
| `#00-C` | **【初心者ハンズオン】ゼロから組む SymphonyFramework 実践入門** | 12〜15 分 | Unity Editor 実機操作メイン＋要所図解 | Sinfonia GameJam 向け 12 分チュートリアル構想を公式入門編として統合。空プロジェクトから自分の手で組み上げる |

#### Track B：コアモジュール深掘り（5〜8 分／本・7 本）
| ID | 対象モジュール | 想定尺 | 現行からの主な変更点 |
| :--- | :--- | :---: | :--- |
| `#01` | `Attacca`（`Movimento` / `Stretto`） | 6〜8 分 | **最優先更新**。旧 `LoadRequest` を廃止し現行 `Movimento`/`Stretto` API へ全面刷新＋PlayMode 遷移デモ映像を追加 |
| `#02` | `Suite` | 5〜7 分 | Inspector での `Depends On` 設定実演＋Hierarchy 上の段階ロード映像を追加 |
| `#03` | `Partitura` | 6〜8 分 | シーン跨ぎサービス共有の実機デモ＋`IInjectable` 自動注入のコード実演を追加 |
| `#04` | `Manuscript` | 5〜7 分 | セーブファイル生成〜読み込み〜`LoaderStrategy` 差し替えの実機デモを追加 |
| `#05` | `Sonority` | 5〜7 分 | `AudioConfig` と AudioMixer の設定実演＋実際の音声・ボリューム変化デモを追加 |
| `#06` | `Fermata` | 5〜7 分 | 敵だけ止めて UI や BGM を動かすカテゴリー別ポーズの実機映像を追加 |
| `#07` | `Debug` | 5〜7 分 | HUD 表示・Logger・StopWatch・McpTools の実画面操作を追加 |

#### Track C：開発支援・Editor・ユーティリティ（5〜8 分／本・新規追加 3 本）
| ID | 対象 | 想定尺 | 内容 |
| :--- | :--- | :---: | :--- |
| `#08` | `InspectorAttributes` & `AutoEnumGenerator` | 6〜8 分 | 導入直後から効く時短機能 2 つを Unity Inspector 実画面で見せる人気化しやすい回 |
| `#09` | `Symphony Administrator` & `ProjectStructureTools` & `BuildValidation` | 6〜8 分 | チーム開発・プロジェクト基盤整備の自動化ワークフローを実演 |
| `#10` | `Utility` 厳選ピックアップ | 5〜7 分 | よく使う拡張メソッド・便利機能を Before/After コードで紹介 |

### 6.2 最優先 3 本（Track A）の詳細構成案（チャプター設計）

#### `#00-A` 全体概要＆実機デモ編（目標尺：約 8〜10 分）
1. **0:00〜1:00｜導入・問題提起**: Unity で中規模以上のゲームを作ると必ずぶつかる 5 つの壁（シーン遷移と初期化順、Singleton 地獄、セーブ肥大化、AudioMixer 配線、ポーズ管理）を提示。
2. **1:00〜2:30｜`ActionGameSample` ダイジェスト**: 実際に 2D アクションゲームを動かし、タイトル→ステージ読込→ポーズ→セーブ→ステージ 2 遷移の「完成イメージ」を先に見せる。
3. **2:30〜5:30｜全体マップと音楽用語の解読**: 6 コアモジュール（`Partitura`, `Attacca`, `Suite`, `Manuscript`, `Sonority`, `Fermata`）＋ `Debug` の役割を 1 枚の構造図で解説（なぜ音楽用語なのか、一般用語だと何に当たるかを明示）。
4. **5:30〜7:30｜コードと Editor の雰囲気**: `Symphony Administrator` の画面と、3〜5 行で書ける代表コード（`Attacca` 遷移、`Partitura.Get`、`Sonority` 再生）を実画面で見せる。
5. **7:30〜9:00｜導入方法とスタートアップ導線**: UPM 導入と、次に進むべき「2Dアクションサンプル解説（`#00-B`）」「初心者ハンズオン（`#00-C`）」「ドキュメント（`QuickStart.md` / `SamplesGuide.md`）」への案内。

#### `#00-B` 2Dアクションサンプル（`ActionGameSample`）スタートアップ解説編（目標尺：10〜12 分）
1. **0:00〜1:30｜導入＆起動（最速で動かす）**: Package Manager の Samples タブから `Action Game Sample` をインポートし、`ActionGameSample.unity` を開いてそのまま PlayMode で遊ぶ。
2. **1:30〜3:30｜5 シーン構成と `Attacca` の動き**: `ActionGameSample.unity`（常駐）＋ `_Title` / `_Hud` / `_Stage1` / `_Stage2` が Additive に切り替わる様子を Hierarchy 実画面と `ActionGameSample_Controller.cs` で解説。
3. **3:30〜5:30｜シーンを跨ぐ共有と進行管理（`Partitura`）**: `ActionGameSample_Session.cs` と `ActionGameSample_Catalog.asset` がどのようにサービス登録・参照され、`_Hud` や `_Player` と疎結合に繋がっているかをコードで追う。
4. **5:30〜7:30｜ポーズ制御と音声（`Fermata` × `Sonority`）**: `ActionGameSample_PauseCategory.cs` を使ったカテゴリー別ポーズ（プレイヤー・敵を止めつつメニュー操作を活かす実機デモ）と、`ActionGameSample_Audio.cs` の BGM/SE 制御を確認。
5. **7:30〜9:30｜セーブデータとステージ構成（`Manuscript`）**: `ActionGameSample_SaveData.cs` の定義・保存・読込の流れと、`ActionGameSample_Stage1Asset` / `_Stage2Asset` のデータ駆動設計を紹介。
6. **9:30〜11:00｜自分のゲームに流用するコツ**: サンプルのどこをテンプレートとして真似すると失敗しないか（Controller / Session / PauseCategory の分離パターン）をまとめ、ゼロから組む `#00-C` へ橋渡し。

#### `#00-C` 初心者ハンズオン編（目標尺：12〜15 分・GameJam 企画統合）
1. **0:00〜1:30｜ゴール提示と UPM 導入**: 空プロジェクトから 12 分で作るミニ構成の完成形を見せ、Package Manager から導入。
2. **1:30〜3:30｜`Symphony Administrator` と `AutoEnumGenerator`**: 初期セットアップ、シーン・オーディオ Enum の自動生成を実演。
3. **3:30〜5:30｜`InspectorAttributes` で開発効率を上げる**: 代表属性をスクリプトに付けて Inspector が変わる瞬間をライブ表示。
4. **5:30〜8:00｜`Partitura` と `Attacca` でシーンを繋ぐ**: サービス登録・取得と、シーン遷移の最小コードを書いて PlayMode で動作確認。
5. **8:00〜10:30｜`Sonority` と `Manuscript` で音とセーブを足す**: `AudioConfig` 設定〜BGM 再生、スコアの保存と再読込を実演。
6. **10:30〜12:30｜`Debug HUD` で実行時確認＆まとめ**: Development HUD を開いて状態を確認し、次のステップ（各モジュール深掘り回・ドキュメント）へ誘導。

### 6.3 制作パイプライン（`VideoProduction/`）のアップグレード仕様
現行の「静止スライド PNG＋VOICEVOX 冥鳴ひまり＋立ち絵」基盤を活かしつつ、実機映像と融合できるハイブリッド構成へ拡張する。

- **素材構成の拡張**: 各 `projects/<id>/` 配下に `clips/` フォルダを追加し、OBS または Unity Recorder で録画した MP4（1920x1080 / 60fps、UI 拡大率調整済み）を配置可能にする。
- **台本フォーマット拡張**: `script.txt`（または `storyboard.json`）で、シーンごとに以下を指定できるようにする。
  - `mode: "slide"`（従来の `slide_kit.py` 生成 PNG）
  - `mode: "clip"`（`clips/xxx.mp4` の再生区間 `start`〜`end`、再生速度、注目領域ズーム／枠線オーバーレイ）
  - `mode: "pip"`（Unity 実機映像をメインにしつつ、右下に立ち絵・上部にコード要点を重ねるレイアウト）
- **`make_ymmp.py` / `render_video.py` の改修**: `clip` シーンの音声尺に合わせたトリミング／フリーズフレーム補完、YouTube 概要欄用のチャプタータイムスタンプ（`0:00 ...`）の自動出力、および `videos.json` の `chapters` フィールドへの自動書き出し機能を追加する。
- **既存動画の移行運用**: 新版を公開したエピソードは、旧動画のタイトル先頭に `[旧版]` を付けて限定公開へ移行し、概要欄最上部に新版 URL を貼る。`videos.json` の `youtubeId` と `verifiedVersion` を新版へ切り替えて HTML を再ビルドする。

---

## 7. 実行ロードマップ（4 フェーズ・WBS・完了基準）

### Phase 1：方針改定とドキュメント基盤の改修（土台づくり）
- **対象ファイル**:
  - `Documentation/ContentStrategy.md`（4 層構造・重複容認・新動画尺ルールへ改定）
  - `Documentation/DocumentationGuidelines.md`（7 セクション標準テンプレート・画像／コールアウト規約へ改定）
  - `scripts/build_module_docs.py`（ダーク固定 UI 刷新、左サイドバー、画像/GIF、コールアウト、`:::details`、`:::tabs`、C# シンタックスハイライト、Mermaid ダークテーマ、`videos.json` 拡張）
  - `scripts/mermaid-dark.json`（新規作成）
- **完了基準（DoD）**:
  - `python scripts/build_module_docs.py` と `--check` がエラーゼロで通ること。
  - ローカル `file://` と HTTP サーバーの両方で、3 カラム表示・左サイドバー・検索モーダル・C# ハイライト・Mermaid ダーク図・画像・コールアウト・タブ・折りたたみが崩れず動作すること。

### Phase 2：入口の全面刷新（最もユーザー体験が変わるフェーズ）
- **対象ファイル**:
  - `Assets/SymphonyFrameWork/Documentation~/index.md`（全面刷新）
  - `Assets/SymphonyFrameWork/Documentation~/QuickStart.md`（新規作成＋Unity スクショ撮影）
  - `Assets/SymphonyFrameWork/Documentation~/GlossaryAndArchitecture.md`（新規作成＋全体 Mermaid 図）
  - `Assets/SymphonyFrameWork/Documentation~/SamplesGuide.md`（新規作成：2D アクションサンプル解説・動画 `#00-B` 連動）
  - `VideoProduction/projects/00-overview/`（`#00-A` 新 8〜10 分版台本・実機録画・編集・公開）
  - `VideoProduction/projects/00b-action-sample/`（`#00-B` 2D アクションサンプル解説 10〜12 分版・新規制作・公開）
  - `Assets/SymphonyFrameWork/Documentation~/videos.json`（`#00-A` / `#00-B` 登録・チャプター反映）
- **完了基準（DoD）**:
  - 初見の開発者が、`index.md` → `SamplesGuide.md`（＋動画 `#00-B`）または `QuickStart.md` だけで、`ActionGameSample` の起動・構造理解から最小実装まで自走できること。
  - `#00-A` と `#00-B` の 2 本を視聴するだけで、全モジュールの役割と実ゲームでの使われ方が腹落ちすること。

### Phase 3：中核モジュール文書と実機ハンズオン動画の刷新
- **対象ファイル**:
  - ドキュメント P1 群の全面改稿：`Attacca.md`, `Partitura.md`, `Suite.md`, `Manuscript.md`, `Sonority.md`
  - ドキュメント P2 群のスクショ追加＆改稿：`Fermata.md`, `Debug.md`, `InspectorAttributes.md`, `AutoEnumGenerator.md`, `EditorTools.md`
  - 動画制作：`#00-C` 初心者ハンズオン編（12〜15 分・GameJam 統合）および `#01` `Attacca`（`Movimento`/`Stretto` 準拠）の制作・公開
- **完了基準（DoD）**:
  - P1・P2 全ページが新 7 セクションテンプレートに準拠し、必要な Unity 画面スクショ・Before/After タブ・Mermaid 図を備えていること。
  - `Attacca` のドキュメントと動画間の API 乖離（`LoadRequest` 残存）が完全に解消されていること。

### Phase 4：残りモジュールの完全網羅と鮮度維持の自動化
- **対象ファイル**:
  - ドキュメント P3 群の拡充：`Utility.md`, `ProjectStructureTools.md`, `BuildValidation.md`, `AssetStoreToolsPackager.md`, `Recipes.md`, `Architecture.md`, `Migration7.md`, `Deprecations.md`
  - 動画制作：Track B の残り（`#02`〜`#07` の実機版リメイク）および Track C（`#08`〜`#11`）の順次公開
  - 自動検証：`scripts/build_module_docs.py --check` への画像・動画鮮度チェック追加、リリース手順への組み込み
- **完了基準（DoD）**:
  - 全 13 モジュールすべてに実用的なサンプル・図解・スクショ（該当 UI がある場合）が揃い、動画ラインナップも全主要領域をカバーしていること。

---

## 8. 品質保証・鮮度維持ガバナンス

せっかく刷新しても、API 変更のたびに再び乖離・陳腐化しては意味がないため、以下の仕組みをビルドとリリースに組み込む。

1. **ビルド時自動チェック（`scripts/build_module_docs.py --check` 拡張）**
   - リンク先 `.md` および見出しアンカーの存在検証（既存維持）
   - 画像・GIF ファイルの実在検証およびファイルサイズ上限警告（例：1MB 超で警告）
   - `Documentation~/Images/` 配下の未使用（孤立）画像ファイルの検知
   - `videos.json` の `verifiedVersion` とパッケージ現行バージョンのメジャー／マイナー差分チェック（乖離時に警告出力）
2. **動画台本の API シンボル検証スクリプト（`VideoProduction/tools/check_script_sync.py` 新設）**
   - 各 `script.txt` 内に登場するクラス名・メソッド名（バッククォートや特定識別子）を抽出し、`Deprecations.md` の廃止済み API や存在しないシンボル（例：`LoadRequest`）が含まれていないか自動検査する。
3. **リリース時チェックリスト（`release_round.py` / `CONTRIBUTING.md` 連携）**
   - 公開 API の追加・変更・廃止を含む PR では、該当 `Modules/<Name>.md` の更新と `build_module_docs.py` の再実行を必須条件にする。
   - 破壊的変更が入ったモジュールは、`videos.json` に「API 更新あり」注記フラグを立て、動画差し替え完了までドキュメント上の動画カードに注意バッジを自動表示できるようにする。

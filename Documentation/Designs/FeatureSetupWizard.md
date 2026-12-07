# FeatureSetupWizard

初回インポート時に全機能を無効で始め、セットアップウィンドウで有効にする機能を選ばせる。あわせて、Editorウィンドウの見た目（トンマナ）を1つのテーマへ統一する。

## 目的

現状、パッケージを入れた瞬間に Runtime の全サブシステム（Manuscript / Fermata / Partitura / Attacca / Suite / Sonority / Debug HUD）が `Orchestrator` から無条件に初期化され、Editor 側でも初回に自動生成enumが作られる。利用者は「何が動いているか」を選べず、使わない機能の永続オブジェクトや生成物まで抱える。

- 新規導入では全機能を無効で始め、セットアップウィンドウで有効にする機能を選ぶ
- 既存プロジェクトの更新では挙動を変えない（全機能有効のまま。ウィンドウも出さない）
- Editor画面は現在、UI Toolkit のダークテーマ（Symphony Administrator）と、Unity標準のIMGUI（Project Settings 5画面、Asset Store Tools Packager の2ウィンドウ）が混在している。これを Administrator のデザイン言語へ揃える

## 機能の一覧と依存

| 機能 | 種別 | 依存 | 無効時の挙動 |
| --- | --- | --- | --- |
| Manuscript（セーブ） | Runtime | なし | 初期化しない。公開APIは既存どおり `NotInitializedException` |
| Fermata（ポーズ） | Runtime | なし | 同上 |
| Partitura（サービス共有） | Runtime | なし | 同上。`TryAutoInject` などの Try 系は既存どおり false |
| Attacca（シーン遷移） | Runtime | なし | 同上。`AfterSceneLoad` の初期シーン処理も行わない |
| Suite（シーンブロック） | Runtime | **Attacca** | 同上。Attacca が無効なら Suite も無効として扱う |
| Sonority（オーディオ） | Runtime | なし | 同上 |
| Debug HUD | Runtime | なし | 同上 |
| Auto Enum Generator | Editor | なし | 初回のenum生成と自動更新を行わない |
| Build Validation | Editor | なし | ビルド前のUXML・フォント検証を行わない（既定でも無効） |

アセット保護（`AssetProtector`）、ログのファイル出力、ツールバー、ドキュメント表示はパッケージ自身の保全・閲覧機能であり、対象外とする。Asset Protection は開発者ごとの設定（UserSettings）で、プロジェクト共有の選択に混ぜない。

依存の解決（Suite → Attacca）は純粋関数で持ち、ウィンドウでは Suite を ON にすると Attacca も ON になり、Attacca を OFF にすると Suite も OFF になる。Runtime 側も同じ関数で正規化し、不整合なアセットでも Suite だけが初期化されることはない。

## 新規導入と既存プロジェクトの判定

`FeatureConfig.asset` が存在しない状態で Editor が初期化されたときに1回だけ判定する。

| `FeatureConfig` | 既存の Runtime Config（`SceneLoadConfig` など4つ） | 判定 | 結果 |
| --- | --- | --- | --- |
| 無い | どれも無い | 新規導入 | 全機能 OFF、`IsSetupCompleted = false`、Auto Enum Generator の自動更新も OFF |
| 無い | どれかある | 既存プロジェクトの更新 | 全機能 ON、`IsSetupCompleted = true`。Editor 設定は触らない |
| ある | — | 判定済み | 何もしない |

判定は `ConfigManager.AllConfigCheck()` が Runtime Config を生成する**前**に行う（生成後では常に「どれかある」になる）。判定そのものは `FeatureSetupPolicy.Decide(bool hasFeatureConfig, bool hasAnyLegacyConfig)` という Unity API に触れない純粋関数へ切り出してテストする。

Runtime で `FeatureConfig` が見つからない場合（Resources から消された等）は**全機能有効として扱う**。既存の挙動を壊さない側へ倒す。

## セットアップウィンドウ

- `Window > SymphonyFramework > Setup`（`SetupWindow`、`internal sealed`、UI Toolkit）
- `IsSetupCompleted == false` のとき、Editor 初期化完了後に1回だけ自動で開く。`Application.isBatchMode` では開かない（CIを止めない）
- 構成: ヘッダー（タイトルとバージョン）→「Runtime モジュール」カード → 「Editor 機能」カード → フッター（`すべてON` / `すべてOFF` / `適用して閉じる`）
- 各行は機能名・1行説明・依存の注記・トグル・`ドキュメント` ボタン（既存の `Documentation.Open(DocumentPageEnum)` を使う）
- `適用して閉じる` で `FeatureConfig` と Editor Config へ保存し、`IsSetupCompleted = true` にして `EditorOrchestrator.RequestPackageSetup()` を呼ぶ（Auto Enum Generator を ON にした場合の初回生成をここで行う）
- 適用せずに閉じた場合は `IsSetupCompleted` を立てない。次回 Editor 起動時にもう一度開く
- 開いたまま Project Settings 側で値を変えた場合に追従させるため、`OnFocus` で Config から読み直す
- Project Settings の `SymphonyFramework` ルート画面に「機能の選択」節と `セットアップを開く` ボタンを足し、いつでも戻れるようにする

## テーマの統一

Administrator が使っている `SymphonyWIndow.uss` のうち、共通部分（配色、`.symphony-root`、`.title`、`.base`、`.text`、`.button`、`.document-button`）を `Editor/UITK/SymphonyTheme.uss` へ切り出し、Administrator 固有（`save-binding-*`）だけを元のファイルに残す。新しい部品として次を追加する。

| クラス | 用途 |
| --- | --- |
| `.symphony-header` / `.symphony-subtitle` | ウィンドウ上部の見出しと補足 |
| `.symphony-section-title` | カード内の小見出し（Project Settings の `boldLabel` 相当） |
| `.symphony-row` / `.symphony-row__label` / `.symphony-row__description` | ラベル＋値の行 |
| `.symphony-toggle` | アクセント色のトグル |
| `.symphony-help` / `--info` / `--warning` | HelpBox 相当 |
| `.symphony-footer` / `.button--primary` | 下部の操作列と主操作ボタン |

C# 側に `SymphonyTheme`（`internal static`）を置き、`Apply(VisualElement root)` でUSSを読み込み `.symphony-root` を付ける。UXML から読み込む既存パネルは `Style src` のGUIDで参照しているため、既存USSのGUIDは変えない。

対象画面と移行方法（2026-12-07 に依頼者が「UI Toolkit で全面書き直し」を選択）:

| 画面 | 現状 | 移行 | Round |
| --- | --- | --- | --- |
| Symphony Administrator（7パネル） | UITK・独自テーマ | 共通テーマを参照するよう分割するだけ。見た目は変えない | 1 |
| Setup（新規） | — | 共通テーマで新規作成 | 1 |
| Project Settings 5画面（ルート / Manuscript / Pause Category / Build Validation / Asset Store Tools Packager） | IMGUI・Unity標準 | `SettingsProvider.activateHandler` で UI Toolkit のツリーを組み立てる形へ全面的に書き直す。値の編集は `PropertyField` + `SerializedObject.Bind` を基本にし、保存の契機（`Save(true)`、`SetDirty`）は既存の IMGUI 実装と同じ箇所で行う | 2 |
| Asset Store Tools Packager / 確認ウィンドウ | IMGUI・Unity標準 | `CreateGUI` で UI Toolkit のツリーを組み立てる形へ全面的に書き直す。タブは共通テーマのタブ部品、一覧は `ListView` / `TreeView` | 3 |

Round 2 では Project Settings の構成もモジュール単位にそろえる。`Project Settings > SymphonyFramework > Pause Category` は `Project Settings > SymphonyFramework > Fermata` へ改め、カテゴリーの定義をその中の節にする。Fermata をセットアップでOFFにしている間は、節の上に「Fermata は無効です（Setup で有効化）」と表示する。設定の場所が変わるため、同じ Round で EditorTools.md と `Modules/Fermata.md` を直す。

全面書き直しでは、見た目以外の挙動（保存の契機、Input System の Drawer の扱い、ウィンドウを開いたままの追従）が変わる危険がある。各 Round の設計で、書き直す前の IMGUI 実装が持つ挙動を一覧にし、動作確認手順へ1行ずつ対応させる。

Inspector（PropertyDrawer、`SuiteAsset` の Inspector）は Unity の Inspector の一部として表示されるため対象外とする。

## Round 4: Symphony Administrator の拡張（2026-12-07 追加依頼）

依頼者の追加要望: ほぼ全てのモジュールを Administrator で確認できるようにし、環境設定に当たる項目は Project Settings へ誘導する。ウィンドウが長くなるため、パネルごとの表示を Project Settings の SymphonyFramework ルートで切り替えられるようにし、機能をカテゴリーに分けて別々に表示できるようにする。

### カテゴリーとパネル

Administrator の上部にカテゴリーのタブを置き、選んだカテゴリーのパネルだけを並べる。

| カテゴリー | パネル | 内容 | 新規／既存 |
| --- | --- | --- | --- |
| ランタイム（Play Mode中の状態） | Fermata / Partitura / Attacca / Suite / Manuscript / Debug HUD | 既存パネル | 既存 |
| ランタイム | Sonority | 登録済みオーディオグループと音量の表示。設定は `AudioConfig` へ誘導 | 新規 |
| エディタ（Editorツールの状態と操作） | Auto Enum Generator | 既存パネル | 既存 |
| エディタ | Features | 有効なモジュールの一覧と `セットアップを開く` | 新規 |
| エディタ | Build Validation | 有効状態の表示、手動検証ボタン、設定画面へのリンク | 新規 |
| エディタ | Asset Protection | 現在の保護モードの表示、設定画面へのリンク | 新規 |
| エディタ | Asset Store Tools Packager | 設定済みパスの表示、ウィンドウを開くボタン、設定画面へのリンク | 新規 |
| エディタ | Log | ログファイルの場所と `開く` | 新規 |

**既存モジュールに属するEditor側の設定は、そのモジュールのパネルに含め、別パネルへ分けない**（2026-12-07 依頼者の指摘）。Pause Category は Fermata パネル、Debug HUD Shortcut は Debug HUD パネル、ローダーと管理対象の型は Manuscript パネル、`AudioConfig` は Sonority パネル、`SceneLoadConfig` は Attacca パネルから、それぞれ該当の設定画面へ移す。エディタのカテゴリーに置くのは、どのRuntimeモジュールにも属さないEditor機能だけにする。

環境設定に当たる値（Input Action、保護モード、Packager のパスなど）は Administrator では編集させず、各パネルの `設定を開く` ボタンから `SettingsService.OpenProjectSettings(<該当パス>)` で Project Settings の該当画面へ移す。編集経路を1つに保ち、Round 2 で書き直す Project Settings 画面を正本にするためである。

セットアップで無効にしたモジュールのパネルは、表示設定にかかわらず「無効（Setup で有効化）」の1行だけを表示する。

### 表示の切り替え

- `Project Settings > SymphonyFramework` のルート画面に「Administrator」節を置き、パネルごとの表示トグルとカテゴリーごとの一括切り替えを並べる
- 保存先は開発者ごとの `UserSettingConfig`（`UserSettings/`）。画面の見え方は個人の好みであり、チームの共有設定に混ぜない
- 既定は全パネル表示
- Administrator を開いたまま表示設定を変えた場合も追従する（`UserSettingConfig` の変更通知を Administrator が購読し、パネルの表示だけを切り替える）

### Round の位置と版

- Round 2（Project Settings の UI Toolkit 化）の後に行う。ルート画面へ節を足すため、書き直し後の構成へ載せる方が手戻りが無い
- **マイナー（7.2.0）**。新しいパネルと設定項目の追加
- テスト: カテゴリーとパネルの対応表、表示設定の既定値と保存、無効モジュールの判定は Unity UI に触れない型へ切り出して EditMode で検証する。パネルの見た目は人の確認項目へ回す

## 公開API

追加なし。新しい型はすべて `internal`（DesignPhilosophy「公開範囲」: Config、Composition、Editor UI は `internal`）。

## ファイル構成

Round 1:

| パス | 種別 | 名前空間 |
| --- | --- | --- |
| `Runtime/Configs/Internal/FeatureConfig.cs` | 新規。Runtime Config（Resources） | `SymphonyFramework.Config` |
| `Runtime/Configs/Internal/FeatureKindEnum.cs` | 新規。機能の列挙 | `SymphonyFramework.Config` |
| `Runtime/Configs/Internal/FeatureSelection.cs` | 新規。有効機能の集合と依存の正規化（純粋） | `SymphonyFramework.Config` |
| `Runtime/Composition/Internal/Orchestrator.cs` | 変更。無効な機能を初期化しない | `SymphonyFramework.Composition` |
| `Editor/Setup/FeatureSetupPolicy.cs` | 新規。新規導入の判定（純粋） | `SymphonyFramework.Editor` |
| `Editor/Setup/FeatureSetupInitializer.cs` | 新規。判定と初期値の書き込み、自動表示の予約 | `SymphonyFramework.Editor` |
| `Editor/Setup/SetupWindow.cs` | 新規。EditorWindow | `SymphonyFramework.Editor` |
| `Editor/UITK/SymphonyTheme.uss`, `SymphonyTheme.cs` | 新規。共通テーマ | `SymphonyFramework.Editor` |
| `Editor/Administrator/UITK/SymphonyWIndow.uss` | 変更。共通部分を取り除き、`@import` で共通テーマを読む | — |
| `Editor/Configs/ConfigManager.cs`, `Editor/PackageInitializer.cs`, `Editor/Orchestrator/Internal/EditorOrchestrator.cs` | 変更。判定の順序、初回enum生成の条件、自動表示 | `SymphonyFramework.Editor` |
| `Editor/SettingProvider/SettingProvider.cs` | 変更。「機能の選択」節 | `SymphonyFramework.Editor` |

Round 2: Project Settings 5画面を UI Toolkit で書き直す。Round 3: Asset Store Tools Packager の2ウィンドウを UI Toolkit で書き直す。各 Round の詳細な設計は着手時にこの文書へ追記する。

## 依存方向

- `FeatureConfig` は Infrastructure（Config）。`Orchestrator`（Composition）だけが読む。各サブシステムは自分が有効かを知らない
- Editor は `InternalsVisibleTo` で `FeatureConfig` を読み書きする（既存の `SceneLoadConfig` と同じ経路。`SymphonyFramework` → `SymphonyFramework.Editor` の `InternalsVisibleTo` は `Runtime/AssemblyInfo.cs` で確認済み）
- 自動表示は `EditorOrchestrator`（`[InitializeOnLoad]` の唯一の所有者）が予約する。`EditorApplication.delayCall` へは名前付きメソッドを登録し、`Shutdown` で解除する（「解除不能な匿名callbackを登録しない」）

## エラー処理

- 無効な機能の公開APIを呼んだ場合は既存どおり `NotInitializedException`。メッセージへ「セットアップで無効になっている可能性があります（Window > SymphonyFramework > Setup）」を足す。メッセージ文言の変更は公開契約を変えない
- `FeatureConfig` が読めない場合は全機能有効（上記）

## 影響範囲

- 公開API・シリアライズ形式: 変更なし（新しい Config アセットが1つ増えるだけ）
- 既存プロジェクト: 判定表のとおり全機能有効で移行するため挙動は変わらない
- 新規導入: Runtime の全サブシステムが初期化されない状態から始まる。**README のクイックスタートと各モジュール文書の冒頭に「Setup で有効にする」手順を足す**
- `Assets/Resources/SymphonyFramework/FeatureConfig.asset` がプロジェクト共有の差分として増える

## テストの置き場と種別

EditMode（`Tests/Editor/`）:

| テスト | 書き方 |
| --- | --- |
| `FeatureSetupPolicyTests.Decide_NoConfigs_ReturnsFreshInstall` ほか3ケース | 純粋関数へ真偽の組を渡して戻り値を比較 |
| `FeatureSelectionTests.Normalize_SuiteWithoutAttacca_DisablesSuite` | `FeatureSelection` を作って `Normalize` 後の `IsEnabled` を見る |
| `FeatureSelectionTests.Enable_Suite_AlsoEnablesAttacca` / `Disable_Attacca_AlsoDisablesSuite` | 同上 |
| `FeatureConfigTests.Defaults_AllDisabled_AndSetupNotCompleted` | `ScriptableObject.CreateInstance<FeatureConfig>()` の既定値を見る |
| `FeatureConfigTests.EnableAll_MarksAllEnabled` | 同上 |
| `SymphonyThemeTests.ThemeStyleSheet_IsLoadable` | `AssetDatabase.LoadAssetAtPath<StyleSheet>` が null でない（既存 `AdministratorUxmlStyleSrcTests` と同じ形） |
| `SetupWindowTests.CreateGUI_BuildsRowForEveryFeature` | `EditorWindow.CreateInstance<SetupWindow>()` に `CreateGUI` を呼ばせ、`rootVisualElement.Query<Toggle>()` の数が `FeatureKindEnum` の要素数と一致する |

PlayMode（`Tests/Runtime/`）: Orchestrator の分岐は `[RuntimeInitializeOnLoadMethod]` の中で1回だけ走り、テストから設定を差し替えて再実行できないため自動化しない。分岐の判定は `FeatureSelection` へ寄せて EditMode で検証し、Orchestrator 側は「判定結果で `if` するだけ」に留める。

## 動作確認手順

自動で確認できる項目（`verify_round.py`）: コンパイル、EditMode / PlayMode 全数、Play Mode 2往復。

人が確認する項目:

1. 空のプロジェクトへ導入 → Setup ウィンドウが自動で開き、全トグルが OFF。`Assets/Scripts/SymphonyFramework/` が作られていない
2. 何も選ばずに閉じて Play → Console に例外が出ない。Hierarchy の `Orchestrator` は存在するがサービス用の子オブジェクトが無い
3. Setup を開き Suite を ON → Attacca も ON になる。適用 → Play でシーン遷移が動く
4. Editor を再起動 → ウィンドウは開かない
5. 既存プロジェクト（このワークスペース）へ更新 → ウィンドウは開かず、全機能が ON
6. Setup を開いたまま Project Settings 側で切り替え → フォーカスで追従する
7. Administrator・Setup・Project Settings・Packager を並べてスクリーンショットを撮り、配色・見出し・カードが揃っている

## バージョン判断

- Round 1: **マイナー（7.1.0）**。公開APIの追加・変更は無く、既存プロジェクトの挙動も変えない。新規導入時の初期状態が変わるのは新機能の追加として扱う
- Round 2: **パッチ（7.1.1）**。Project Settings の見た目と構築方法だけの変更で、公開APIと保存形式は変えない
- Round 3: **パッチ（7.1.2）**。Packager ウィンドウの見た目と構築方法だけの変更

## この Round で触るバージョン関連ファイル

`package.json` の `version`、`Core/Constant.cs` の版定数、`CHANGELOG.md` の見出し、`README.md` の「現在のバージョン」。加えて `Documentation~/EditorTools.md`（一覧に Setup を追加、Framework設定の節）、`README.md` のクイックスタート。

## 実施レポート（Round 1）

実施日: 2026-12-07 / バージョン: 7.1.0 / PR: HIBIKI5201/SymphonyFramework#254

### 実装した内容

- 機能の選択: `Runtime/Configs/Internal/FeatureKindEnum.cs`、`FeatureSelection.cs`（依存の正規化。Suite → Attacca）、`FeatureConfig.cs` を追加
- Runtime: `Runtime/Composition/Internal/Orchestrator.cs` を変更し、有効なモジュールだけを初期化するようにした。Attacca が無効なら `AfterSceneLoad` を行わず、Suite が無効なら初期 Suite をロードしない
- 判定と生成: `Editor/Setup/FeatureSetupPolicy.cs`（純粋関数）、`FeatureSetupDecisionEnum.cs`、`FeatureSetupInitializer.cs` を追加。`ConfigManager.AllConfigCheck()` は既存の Runtime Config を生成する前に `EnsureConfig()` を呼ぶ
- Editor 機能: `Editor/Setup/EditorFeatureKindEnum.cs`、`EditorFeatureUtility.cs`（`AutoEnumGeneratorConfig` と `BuildValidationConfig` を正本として読み書きする）を追加
- ウィンドウ: `Editor/Setup/SetupWindow.cs` を追加。`EditorOrchestrator` は、セットアップが未完了なら Editor セッションごとに1回だけ `delayCall`（名前付き）で開く予約をする
- 初回の enum 生成: `PackageInitializer.EnumInitialize` は、セットアップ完了かつ Auto Enum Generator が有効なときだけ生成する
- テーマ: `Editor/UITK/SymphonyTheme.uss` / `SymphonyTheme.cs` を追加。`SymphonyWIndow.uss` は `@import url("../../UITK/SymphonyTheme.uss")` と Administrator 固有の部品だけにした（GUID は変えていない）
- Project Settings のルートに Features 節を追加し、`NotInitializedException(Type)` のメッセージに案内を加えた
- 文書: index.md（初期設定）、EditorTools.md（一覧、セットアップ節、設定ファイル表、Framework設定、設定アセットの自動生成）、Architecture.md（起動と終了）、README、CHANGELOG、生成 HTML を更新した

### 設計から変えた点

- `Tween.PausableTweening` が Fermata を読むことが実装中に分かった。Fermata を OFF にすると `NotInitializedException` になることを EditorTools.md と Setup の説明文に書いた。挙動は変えていない
- `SetupWindow` の UI 構築を `CreateGUI` から `BuildGUI()` へ切り出した。表示前のインスタンスでもテストから構築できるようにするためである
- 依頼者の判断で、トンマナの統一方法を「外枠だけテーマ化」から「UI Toolkit で全面的に書き直す」へ変えた（Round 2・3）。Administrator の拡張（Round 4）も追加になった

### 検証結果

依頼者の PC（Unity 6000.3.10f1）で Remote Control から実行した。

- `verify_round.py`: exit 0。コンパイルはエラー0件・警告0件。EditMode は 992/992 合格、PlayMode は 2往復とも 21/21 合格
- 追加したテスト: FeatureSelectionTests 10件、FeatureConfigTests 4件、FeatureSetupPolicyTests 4件、SetupWindowTests 3件。すべて合格
- `release_round.py preflight`（クラウド）: Enter Play Mode Options の項目以外はすべて OK だった。その項目は、ワークスペースの main が古いことによるもので、PC 側では 3 であることを確認した
- 画面: Setup、Administrator、Project Settings のスクリーンショットで崩れが無いことを確認した。チェック済みのトグルが見えにくい問題が見つかったので、USS を直して再確認した
- 既存プロジェクト（このワークスペース）では、全項目が 1、`_isSetupCompleted: 1` の FeatureConfig.asset が作られ、Setup は自動で開かなかった

### 未実施の確認

- 動作確認手順の 1〜4（空のプロジェクトへの新規導入、全機能 OFF での Play、Suite → Attacca の連動を適用してから Play、再起動しても開かないこと）
- 6（Setup を開いたまま Project Settings 側で切り替えたときの追従）
- `.meta` は `generate_meta.py` で生成した。Unity が差分を出さないことは PC の検証で確認した

### 振り返り（提案。まだ適用していない）

1. **ワークスペースのサンプル自動取り込みが、版を上げるたびに旧版のフォルダを残して二重定義になる**（`Assets/Samples/Symphony Framework/<version>/`）。`SymphonySampleImporter` が取り込み時に別の版のフォルダを消すようにすることを提案する
2. **ワークスペースの main が 7.0.0 に追従していない。** 7.0.0 対応のスクリプトは `feature/7.0.0-docs-overhaul` にしか無い。そのブランチの `release_round.py` でも、版の確認が `Core/SymphonyConstant.cs`（7.0.0 で `Core/Constant.cs` へ改名）を参照していて、preflight が落ちる。スクリプトの修正と main への取り込みを提案する
3. PC 側の Claude Code はファイルの削除を自動許可しない。検証の後片付けで消す必要が出たときは、最初から依頼者へ頼む手順にする

## 実施レポート: Round 2〜4（2026-12-08）

### 実施内容

| Round | 版 | PR | 内容 |
| --- | --- | --- | --- |
| 2 | 7.1.1 | HIBIKI5201/SymphonyFramework#255 | Project Settings の5画面（ルート / Fermata / Manuscript / Build Validation / Asset Store Tools Packager）を UI Toolkit で作り直した。Pause Category ページは Fermata ページへ統合した。共通部品は `SettingsPageUtility` と `StringListElement` |
| 3 | 7.1.2 | HIBIKI5201/SymphonyFramework#256 | Packager ウィンドウと出力確認ウィンドウを UI Toolkit で作り直した。Export / Import はタブで切り替える。テーマにタブ、選択リスト、要約の行、縮み防止のスタイルを追加した |
| 4 | 7.2.0 | HIBIKI5201/SymphonyFramework#257 | Administrator にランタイム / エディタのタブを付け、6パネルを追加した（Sonority / Features / Build Validation / Asset Protection / Packager / Log）。各パネルに `設定を開く` を付けた。パネルの表示・非表示は Project Settings ルートの `Administrator` 節で切り替え、`UserSettingConfig` に保存する。Setup で無効にしたモジュールは1行の案内だけを表示する |

### 計画からの変更

- Round 2 の途中で依頼者が判断した: Pause Category は独立した Project Settings ページにせず、Fermata のページに含める。既存モジュールの導線を分けないため
- Round 3: Project Settings の縦スクロールが二重に見えた件を調べたところ、ScrollView は1つだけで、見間違いだった
- Round 4: 新しいパネルはUXMLではなくコードで組み立てた。表示はスタイルと見出しの class を既存パネルにそろえた

### 検証結果

すべて依頼者の PC（Unity 6000.3.10f1）で `verify_round.py` を実行した。

| Round | コンパイル | EditMode | PlayMode | 画面 |
| --- | --- | --- | --- | --- |
| 2 | エラー・警告0件 | 1002/1002 | 21/21 | 5画面を撮影。崩れ3点を直して再撮影した |
| 3 | エラー・警告0件 | 1005/1005 | 2往復とも 21/21 | 確認ウィンドウがつぶれる件と、狭い幅で見切れる件を直して再撮影した |
| 4 | エラー・警告0件 | 1013/1013 | 2往復とも 21/21 | タブ、全パネルの `設定を開く` の移動先、開いたままでの表示切り替えの追従を操作して確かめた。ラベルの重なりと見出しの形を直して再撮影した |

### 未実施の確認

- Round 1 から持ち越した、空のプロジェクトへの新規導入の手順
- Round 3 の最後の調整（875bcca。確認ウィンドウの Steps 欄を折り返すラベルにした）は PC で撮影していない

### 振り返り（提案）

1. Round 1 の振り返り1（サンプル取り込みの二重定義）は、SymphonyWorkspace#73 で `SymphonySampleImporter` を直した。ただし依頼者の作業ブランチ（`feature/7.0.0-docs-overhaul`）に main が入っていないため、Round 2〜4 でも毎回手での削除が必要だった。main をそのブランチへ取り込むことを提案する
2. PlayMode テストの後に Domain Reload が起き、そのときにサンプルの自動取り込みが走って、PlayMode の2往復目が始められなかった（確認できた事象）。同じタイミングで Enter Play Mode Options が 3 から 1 に戻ることも確認した。ただし 1（DisableDomainReload）と 3 は、どちらも Play Mode 開始時の Domain Reload を無効にする値なので、1 に戻ることが Reload の原因とは言えない。Reload を何が起こしているかは確認していない。サンプルの二重定義そのものは、振り返り1の取り込みで解消できる
3. 見た目の崩れは、毎回スクリーンショットで初めて見つかった。UI Toolkit の画面を追加するときは、最小幅と縮み（flex-shrink）の確認を最初の撮影の観点へ入れる
4. Manuscript パネルで、型名が左端で切れることと、下部の大きな空白は、今回の範囲外のため残っている

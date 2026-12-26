# シーンのクロスロード

> **状態: 2026-12-25 に合意。Round 1 から 3 まで、パッケージの [PR #277](https://github.com/HIBIKI5201/SymphonyFramework/pull/277) で実装済み（Unityでの確認待ち）。** 対象はパッケージ 7.10.2 以降の `Attacca`。

シーンAからBへの切り替えを1つの操作にし、Aのアンロードと Bのロードの順序を選べるようにする。

この文書での「クロスロード」は、音のクロスフェードのように、片方が終わりきる前にもう片方を始めるシーンの切り替えを指す。順序の選択肢には、重ねない切り替え（先にアンロード）も含める。

## 3つのデータ型の役割

Attacca まわりのデータ型を、音楽用語の粒度にそろえて次の3層で整理する。

- **`Movimento`**: シーン1つのデータ（`SceneName` と `Priority` を持つ readonly struct・既存）
- **`Suite`**（`SuiteAsset`）: 複数シーンの集合・依存関係データ（ScriptableObject・既存）
- **`Stretto`**: 上記2つのクロスロードリクエストデータ（遷移元・遷移先に `Movimento` または `SuiteAsset` と順序を持つ readonly struct・新規）

補足:

- `SceneTarget` のような中間ラッパー型は置かない。遷移元・遷移先の組み合わせは `Movimento` × `SuiteAsset` の 4通り（2×2）だけで完結する。
- 複数シーンを片側に渡したいときは `SuiteAsset` を使う。`Movimento[]` や `string[]` は受け取らない。
- アンロード側（`from`）に渡された `Movimento` の `Priority` は使用せず、`SceneName` のみを参照する。
- 文字列だけで手早く書きたい場面向けには、`Attacca.CrossLoadAsync(string, string, ...)` の薄いショートカットのみ併設し、内部で `new Stretto(new Movimento(from), new Movimento(to), order)` へ委譲する。

## 目的

今の `Attacca` でも `LoadAsync` と `UnloadAsync` を並べれば切り替えられる。足りないのは次の3点である。

1. **重なっている間に、サービスの登録が消える。** `Partitura` は1つの型に1つのインスタンスしか登録しない。AとBが同じ型を `OnEnable` で登録していると、Bの登録は `false` で拒まれ、その後Aが消えるときに登録が解除される。結果、**どちらも登録されていない状態になる**。
2. **表に出す瞬間を選べない。** Additiveでロードしたシーンは、ロードが終わった時点で映り、動き出す。裏で用意しておき、合図で切り替えることができない。
3. **失敗したときの後始末が利用側の仕事になる。** Bのロードに失敗したらAへ戻す、途中でやめたらBを片付ける、という処理を毎回書くことになる。

`LoadSceneMode.Single` は代わりにならない。対象以外の追跡中シーンを**すべて**消すため、常駐シーンも残らない。

## ユースケース

| # | 場面 | 求めること | 合う順序 |
| --- | --- | --- | --- |
| 1 | ステージ1 → ステージ2。暗転を挟む | 暗転を短くしたい。両方のシーンが同じ型のサービスを登録している | `LoadFirst` |
| 2 | 大きなステージ間の移動。メモリが厳しい端末 | 2つを同時にメモリへ載せない。ロード画面を出してよい | `UnloadFirst` |
| 3 | ロード画面を出したまま切り替える | 画面は隠れているので、待ち時間の合計を短くしたい | `Parallel` |
| 4 | 廊下を抜けて次のエリアへ入る | 両方のエリアが同時に見えて動く。抜けたら前のエリアを消す | `Overlap` |
| 5 | タイトルの裏でゲームを用意し、ボタンで即座に始める | ロードが済んでも、合図まで映さず動かさない | `LoadFirst` ＋ 段階操作 |
| 6 | 前の画面を残しながら、次の画面へ溶けるように替える | 切り替えの瞬間に演出を挟む | `LoadFirst` ＋ 段階操作 |
| 7 | 扉の前まで来たが引き返した | 用意したBを捨て、Aを何事もなく続ける | `LoadFirst` / `Overlap` ＋ 取り消し |
| 8 | 共通シーンを持つ `Suite` 同士の切り替え | 共通のシーンは落とさず、差分だけ入れ替える | どの順序でも可 |

**対象外**

- 同じシーンの読み直し（リトライ）。`Attacca` はシーン名で追跡するため、同名の2つを同時に持てない。
- フィールドを残したまま戦闘シーンを重ねる場面。Aを消さないので、今の `LoadAsync` で足りる。
- フェードなどの演出そのもの。フレームワークは演出を挟む場所だけを用意する。

## 順序の選択肢

A = 前のシーン、B = 次のシーン。

| 値 | 流れ | 画面 | メモリ | Bのロードに失敗したとき |
| --- | --- | --- | --- | --- |
| `LoadFirst`（既定） | Bを眠らせてロード → Aを眠らせBを起こす → Aをアンロード | ロード中もAが映る | A＋B | **Aがそのまま続く** |
| `UnloadFirst` | Aをアンロード → Bをロード | 途中は何も映らない | 大きい方だけ | AもBも無い |
| `Parallel` | Aを眠らせる → AのアンロードとBのロードを同時に始める | 途中は何も映らない | 間をとる（A＋Bに達することもある） | AもBも無い |
| `Overlap` | Bを起きたままロード → AとBが両方動く → Aをアンロード | 両方映る | A＋B | **Aがそのまま続く** |

- **既定は `LoadFirst`。** 失敗してもゲームが止まらず、サービスの登録も衝突しない。
- `UnloadFirst` と `Parallel` は、呼ぶ前に利用側が画面を隠す。
- `Parallel` が `UnloadFirst` よりどれだけ速いかは**未計測**。Unityは非同期処理をキューで扱うため、差が小さい可能性がある。実装時に測り、結果をモジュール文書へ書く。
- `Overlap` では、両方のシーンが同じ型を登録しないこと、カメラ・`AudioListener`・`EventSystem` を常駐シーンに置くことを利用側が守る。

### 「眠らせる」とは

シーンのルートGameObjectを非アクティブにする。元から非アクティブだったものは記録し、起こすときに触らない。

- Bは、Unityの `SceneManager.sceneLoaded` で眠らせる。このイベントは `OnEnable` の後、`Start` の前に来る（[Unityの資料](https://docs.unity.com/en-us/engine/6000.3/manual/scripting/managing-update-order/execution-order)）。**`Awake` と `OnEnable` は1回走り、続けて `OnDisable` が走る。`Start` は起こすまで走らない。**
- 切り替えでは **Aを眠らせてからBを起こす**。Aの `OnDisable` で登録が外れ、Bの `OnEnable` で登録が通る。`Partitura` が勧める「`OnEnable` で登録、`OnDisable` で解除」の書き方なら、変更なしで動く。
- **依存注入と `IInitializeAsync` は、Bを起こした後に行う。** 眠っている間に注入すると、Aのサービスが渡るか、`NotRegisteredException` になるためである。よって、重い `IInitializeAsync` は切り替えの後の待ち時間として残る。

`AsyncOperation.allowSceneActivation = false` は使わない。待っている間、アンロードを含む他の非同期処理もすべて止まる（[Unityの資料](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/asyncoperation/allowsceneactivation)）。

## 使い方

呼び出すスクリプトとフェード用のUIは、切り替えで消えないシーンに置く。`_fader` は利用側の部品とする。

### 1行で切り替える

```csharp
// 基本（Movimento 同士）
await Attacca.CrossLoadAsync(new Movimento("Stage1"), new Movimento("Stage2", priority: 10));

// 文字列ショートカット（内部で Movimento にラップして委譲）
bool succeeded = await Attacca.CrossLoadAsync("Stage1", "Stage2");
```

### 順序を選ぶ（ユースケース 2・3）

```csharp
await _fader.FadeOutAsync();

var stretto = new Stretto(
    new Movimento("Stage1"),
    new Movimento("Stage2"),
    CrossLoadOrderEnum.UnloadFirst);
bool succeeded = await Attacca.CrossLoadAsync(stretto, progress: _loadingBar);

// 先に消す順序では戻る先が無いため、失敗時の行き先を用意する。
if (!succeeded) { await Attacca.LoadAsync("Title"); }

await _fader.FadeInAsync();
```

### Suiteと組み合わせる（ユースケース 8）

```csharp
// Movimento × SuiteAsset、SuiteAsset × SuiteAsset の 4通りオーバーロードで直接記述可能
await Attacca.CrossLoadAsync(new Movimento("Title"), _stage1Suite);
await Attacca.CrossLoadAsync(_stage1Suite, _stage2Suite);
```

### 暗転を最短にする（ユースケース 1）

ロードが終わるまでゲームを続け、入れ替えの間だけ暗転する。

```csharp
var stretto = new Stretto(new Movimento("Stage1"), new Movimento("Stage2"));
if (!await Attacca.PrepareCrossLoadAsync(stretto)) { return; }

await _fader.FadeOutAsync();
await Attacca.EnterCrossLoadAsync();     // Aを眠らせ、Bを起こして初期化する
await _fader.FadeInAsync();
await Attacca.CompleteCrossLoadAsync();  // Aをアンロードする
```

ユースケース5は、`Prepare` の後でボタンを待つだけで同じ形になる。

### 溶けるように替える（ユースケース 6）

Aの最後の画面を1枚の絵として残し、その下でBへ替える。カメラを2つ動かす必要が無い。

```csharp
var stretto = new Stretto(new Movimento("Stage1"), new Movimento("Stage2"));
if (!await Attacca.PrepareCrossLoadAsync(stretto)) { return; }

await Awaitable.EndOfFrameAsync();
Texture2D lastFrame = ScreenCapture.CaptureScreenshotAsTexture();
_overlay.Show(lastFrame);

await Attacca.EnterCrossLoadAsync();
await _overlay.FadeOutAsync();
Destroy(lastFrame);
await Attacca.CompleteCrossLoadAsync();
```

### 廊下でつなぎ、引き返せるようにする（ユースケース 4・7）

```csharp
// 扉に近づいた。前のエリアは動いたまま、次のエリアも見え始める。
await Attacca.PrepareCrossLoadAsync(
    new Stretto(new Movimento("AreaA"), new Movimento("AreaB"), CrossLoadOrderEnum.Overlap));

// 通り抜けた。
await Attacca.CompleteCrossLoadAsync();

// 引き返した場合は、代わりにこちらを呼ぶ。AreaBを片付け、AreaAはそのまま続く。
await Attacca.CancelCrossLoadAsync();
```

## 公開API

```csharp
namespace SymphonyFramework.AttaccaModule
{
    public static partial class Attacca   // Attacca.CrossLoad.cs
    {
        // 一括（Stretto / 4通りオーバーロード / 文字列ショートカット）
        public static Awaitable<bool> CrossLoadAsync(
            Stretto stretto,
            IProgress<float> progress = null,
            CancellationToken token = default);

        public static Awaitable<bool> CrossLoadAsync(
            Movimento from,
            Movimento to,
            CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst,
            IProgress<float> progress = null,
            CancellationToken token = default);

        public static Awaitable<bool> CrossLoadAsync(
            SuiteAsset from,
            SuiteAsset to,
            CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst,
            IProgress<float> progress = null,
            CancellationToken token = default);

        public static Awaitable<bool> CrossLoadAsync(
            Movimento from,
            SuiteAsset to,
            CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst,
            IProgress<float> progress = null,
            CancellationToken token = default);

        public static Awaitable<bool> CrossLoadAsync(
            SuiteAsset from,
            Movimento to,
            CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst,
            IProgress<float> progress = null,
            CancellationToken token = default);

        public static Awaitable<bool> CrossLoadAsync(
            string fromSceneName,
            string toSceneName,
            CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst,
            IProgress<float> progress = null,
            CancellationToken token = default);

        // 段階（LoadFirst と Overlap だけ）
        public static Awaitable<bool> PrepareCrossLoadAsync(
            Stretto stretto,
            IProgress<float> progress = null,
            CancellationToken token = default);
        public static Awaitable<bool> EnterCrossLoadAsync();
        public static Awaitable<bool> CompleteCrossLoadAsync();
        public static Awaitable<bool> CancelCrossLoadAsync();

        // 照会
        public static bool TryGetStrettoInfo(out StrettoInfo info);
    }

    /// 切り替え1回分の内容。Movimento または SuiteAsset の 4通りと順序を保持する。
    public readonly struct Stretto : IEquatable<Stretto>
    {
        public Stretto(Movimento from, Movimento to, CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst);
        public Stretto(SuiteAsset from, SuiteAsset to, CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst);
        public Stretto(Movimento from, SuiteAsset to, CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst);
        public Stretto(SuiteAsset from, Movimento to, CrossLoadOrderEnum order = CrossLoadOrderEnum.LoadFirst);

        public bool HasFromSuite { get; }
        public bool HasToSuite { get; }
        public Movimento FromMovimento { get; }
        public Movimento ToMovimento { get; }
        public SuiteAsset FromSuite { get; }
        public SuiteAsset ToSuite { get; }
        public CrossLoadOrderEnum Order { get; }
    }

    public enum CrossLoadOrderEnum { LoadFirst = 0, UnloadFirst = 1, Parallel = 2, Overlap = 3 }
    public enum StrettoStateEnum { Preparing, Ready, Entering, Entered, Completing, Canceling }
    public readonly struct StrettoInfo  // State, Progress, Order, 前後のシーン名
}
```

- **名前は `Stretto`（ストレット）を推す。** フーガで、主題が終わる前に次の声部が入ってくる手法を指す（[Wikipedia](https://en.wikipedia.org/wiki/Stretto)）。`Movimento` がシーン1つ、`Suite` がシーンの組、`Stretto` がその間のつなぎ方になる。メソッド名は `LoadAsync` と並べて探せるよう、英語の `CrossLoadAsync` にする。
- **中間ラッパー型（`SceneTarget`）を置かない理由。** 遷移元・遷移先として扱いたい対象は `Movimento` と `SuiteAsset` の2種類のみであり、その組み合わせは4通り（2×2）で閉じる。中間型を挟むよりも `Stretto` の4コンストラクタおよび `Attacca` の4オーバーロードで直接受ける方が構造が明快になる。
- **操作は `Stretto` ではなく `Attacca` に置く。** 副作用のある操作は公開エントリポイントから始める、という `DesignPhilosophy.md` の「公開範囲」に合わせる。

## 動作の約束

### 段階操作

| 今の状態 | `Enter` | `Complete` | `Cancel` |
| --- | --- | --- | --- |
| `Ready` | Bへ替える（`Overlap` ではActive Sceneだけを替える） | `Enter` をしてからAをアンロード | BをアンロードしAを続ける |
| `Entered` | 何もせず `true` | Aをアンロード | Aを起こし直し、Bをアンロード |
| それ以外 | `InvalidOperationException` | 同左 | `Preparing` ならロードの終了を待ってから片付ける。それ以外は同左 |

- 一括の `CrossLoadAsync` は、`LoadFirst` と `Overlap` では `Prepare` → `Enter` → `Complete` を続けて行う。
- 段階操作へ `UnloadFirst` / `Parallel` を渡すと `ArgumentException`。用意の時点でAが無くなり、段階を分ける意味が無い。
- **進行中のクロスロードは1つだけ。** 2つ目を始めると `InvalidOperationException`。
- 進行中は、対象のシーンやSuiteへの単体の `LoadAsync` / `UnloadAsync` と、`LoadSceneMode.Single` のロードを、警告を出して `false` で断る。

### シーンの範囲

- 消すのは `from` に書いたシーンだけ。常駐シーンには触れない。
- `from` と `to` の両方にあるシーンは、どの順序でも落とさず、眠らせない。
- `from` と `to` が同じなら `ArgumentException`。`Movimento` 同士は `SceneName` だけで比べる（`Priority` だけが違う `Stage1` → `Stage1` も拒否する）。`SuiteAsset` 同士は同じアセットかどうかで比べる。
- `Stretto` のコンストラクタは、`null` の `SuiteAsset` を `ArgumentNullException`、未初期化の `Movimento` を `ArgumentException` で拒否する。コンストラクタを通らない `default(Stretto)` は、`Attacca` のメソッドが `ArgumentException` で拒否する。
- `HasFromSuite` / `HasToSuite` は、どのコンストラクタで作ったかを記録した値とする。`FromSuite != null` で判定すると、アセットが破棄された後に `Movimento` と取り違える。`false` の側の `FromSuite` / `ToSuite` は `null`、`true` の側の `FromMovimento` / `ToMovimento` は `default`。
- 切り替え前からロード済みだった `to` のシーンは、失敗や取り消しでも片付けない。
- Suiteは今の保持の規則に従う。他のSuiteが保持するシーン、Suiteの外でロードされたシーン、永続指定のシーンは、消さず、眠らせない。

### Active Scene

眠っているBはActiveにしない。`Enter` で、Aに属するシーンがActiveならBの中で最も優先度の高いものへ替える。Aに属さないシーンがActiveなら、今と同じ優先度の比較に従う。

### ロード状態

眠っているBの `LoadInfo.State` は `Loading` のままにする。`WhenLoaded` と `WaitForLoadAsync` は、Bを起こした後に完了する。「初期化が終わるまでロードは完了しない」という今の約束に合わせる。

### 失敗と取り消し

| 起きること | `LoadFirst` / `Overlap` | `UnloadFirst` / `Parallel` |
| --- | --- | --- |
| Bのロードに失敗 | Bを片付け、`false`。Aは続く | Bを片付け、`false`。Aは戻らない |
| Bの注入・初期化に失敗 | Bを片付け、Aを起こし直し、`InitializationException` | Bを片付け、`InitializationException` |
| Aのアンロードに失敗 | Bで続行し、`false`。Aは眠ったまま残り、`UnloadAsync` で再試行できる | `UnloadFirst` はBを始めずAを起こし直して `false`。`Parallel` はBを残して `false` |
| トークンのキャンセル | `Enter` の前なら、ロードの終了を待ってBを片付け、`OperationCanceledException`。以後は見ない | 開始前だけ見る |
| 引数の誤り、Suiteが保持するシーン名を `from` に指定 | 何も始めない（前者は例外、後者は警告と `false`） | 同左 |

- **キャンセルしてもUnityのロードは止まらない。** 今の `LoadAsync` は待つのをやめて追跡から外すため、後からシーンが現れる。クロスロードではロードの終了を待ってから片付ける。
- Aを起こし直すと `OnEnable` がもう一度走る。止まったコルーチンは再開しない。

## 内部の設計

```
Attacca（入口）
  └ CrossLoadService（Application・新規）… 順序、巻き戻し
       ├ SuiteService … 依存順のロード、保持
       │    └ LoadService
       └ LoadService … 1シーンの状態と処理
            └ ILoader / UnityLoader … Unityの操作、眠らせる・起こす
```

| ファイル（`Runtime/Attacca/`） | 内容 |
| --- | --- |
| `Attacca.CrossLoad.cs`、`Stretto.cs`、`StrettoInfo.cs`、`CrossLoadOrderEnum.cs`、`StrettoStateEnum.cs` | 新規。公開API |
| `Internal/Application/CrossLoadService.cs`、`Internal/Domain/CrossLoadEntity.cs` | 新規。順序の実行と、進行中の1件の状態 |
| `Internal/Adaptor/LoadQuery.cs` | `StrettoInfo` の生成を加える |
| `Internal/Application/LoadService.cs` | ロードと仕上げ（Active選択、完了通知、注入・初期化）を分け、仕上げを後回しにできるようにする |
| `Internal/Application/ILoader.cs`、`Internal/Infrastructure/UnityLoader.cs` | 眠らせたロード、眠らせる・起こす、つなぎの空シーン |
| `Runtime/Suite/Internal/` の `SuiteService`、`SuiteRegistry`、`IBlockLoader`、`LoadServiceLoader` | 眠らせたロードを通す。起こすときは依存の段階順。実際に消えるシーンの照会 |

`LoadService` と `SuiteService` は `CrossLoadService` を参照しない。型はすべて `Runtime` の中に収まり、Core → Runtime → Editor の向きは変わらない。

気をつける点は3つある。

- **つなぎの空シーン。** Unityは最後の1シーンをアンロードできない（`LoadService` の起動処理にも同じ対策がある）。`UnloadFirst` / `Parallel` でAしか無い場合は、`SceneManager.CreateScene` で空のシーンを作ってからAを消し、Bの用意ができたら片付ける。Bに失敗した場合は残し、次に成功したクロスロードで片付ける。
- **共通シーンの一時保持。** `UnloadFirst` でSuiteを先に消すと、共通シーンの保持が一度空になる。`CrossLoadService` が切り替えの間だけ保持者として加わり、終わったら抜ける。
- **注入のタイミング。** `Partitura` の `Component` による自動登録は、`OnEnable` と `Start` の間の同期フェーズでまとめて反映される。Bを起こしたら1フレーム待ってから注入する。

## 制約

モジュール文書の「守ること」へ書く。

- サービスは `OnEnable` で登録し、`OnDisable` で解除する。`Awake` / `OnDestroy` で行うと、`LoadFirst` でもBの登録が拒まれる。
- `Awake` で `DontDestroyOnLoad` へ移したオブジェクトは眠らない。
- GameObjectに属さないデータ（NavMesh、ライトマップなど）は眠らない見込み。実装時にUnityで確かめる。
- アセットのメモリはアンロードだけでは空かない。必要なら利用側が `Resources.UnloadUnusedAssets` を呼ぶ。
- 呼び出すスクリプトをAに置くと、完了の時点で自身が破棄されている。

## 影響範囲

既存の公開APIとシリアライズ形式は変えない。

調査中に、今の `LoadSceneMode.Single` について次の2点をコードから見つけた。**この設計には含めず、別の修正として扱うことを勧める。**

- Suiteが保持しているシーンも消す。`LoadService` の中で直接アンロードするため、`Attacca.UnloadAsync` にある保持の確認を通らない。
- 新しいシーンの `IInitializeAsync` より前に、前のシーンを消す。初期化が失敗すると戻る先が無い。

## テスト

| 種別 | パス | 書き方 |
| --- | --- | --- |
| EditMode | `Tests/Editor/CrossLoadServiceTests.cs` | 呼び出しを記録する偽の `ILoader` で、順序ごとの呼び出し列、共通シーンの除外、失敗・取り消し後の状態を比べる。例: `CrossLoad_LoadFirstLoadFails_KeepsPreviousScene` |
| EditMode | `Tests/Editor/StrettoTests.cs` | 4つのコンストラクタ、同値比較、`default` や `null` の拒否、`Priority` だけが違う同じシーンの拒否、`from` 側 `Movimento` の `Priority` が無視されることの確認 |
| EditMode | `Tests/Editor/SuiteServiceTests.cs`（追加） | 一時保持の間に共通シーンのアンロードが要求されないこと |
| PlayMode | `Tests/Runtime/SceneDormancyRuntimeTests.cs` | `SceneManager.CreateScene` で作ったシーンを眠らせて起こし、`Start` の回数、元から非アクティブなルートの維持、同じ型の登録が入れ替わることを確かめる |

実際のシーンファイルを使う確認は、`AttaccaSample` へ4つの順序を選ぶボタンを足して行う。人が見る項目は、`LoadFirst` でBが1フレームも映らないこと、シーンがAだけの状態から `UnloadFirst` / `Parallel` が動くこと、`Parallel` と `UnloadFirst` の所要時間の差。

## 進め方とバージョン

後方互換な追加なのでマイナー更新。

| Round | 内容 | 版 |
| --- | --- | --- |
| 1 | `Movimento` 同士の一括切り替え（文字列ショートカット含む）、4つの順序、眠らせる仕組み | 7.11.0 |
| 2 | `SuiteAsset` への対応（残る3通りの組み合わせ）、一時保持 | 7.12.0 |
| 3 | 段階操作、`TryGetStrettoInfo`、Administratorの表示、サンプル | 7.13.0 |

各Roundで `package.json`、`Core/Constant.cs`、`CHANGELOG.md`、`README.md` の版と、`Documentation~/Modules/Attacca.md` を更新する。Round 2 は `Suite.md`、Round 3 は `EditorTools.md` も更新する。版は実装時の `develop` に合わせて読み替える。

実際には3つの Round を1つのPRにまとめ、版も1つにした（下の実施レポートを参照）。

## 実施レポート

### Round 1（7.11.0、2026-12-25）

`Attacca.CrossLoadAsync` の `Stretto` / `Movimento` 2つ / シーン名2つの3つの入口と、4つの順序、眠らせる仕組みを実装した。

設計から変えた点と、設計に無かった点:

- 切り替え中に断る操作へ、`RegisterLoadedScene` と `LoadSceneMode.Single` のロードを加えた。
- 進捗は、どの順序でも次のシーンのロードの進み具合（0〜1）だけを表す。

確認したこと:

- Unity APIの代用品を使い、順序、巻き戻し、`Stretto`、既存の `SceneLoadService` のテスト54件を .NET 上で実行し、すべて成功した。
- Runtime全体と今回のテストを Unity 2021.3 のDLLと代用品でコンパイルし、変更したファイルにエラーが無いことを確認した。

### Round 2 と 3（2026-12-25）

`SuiteAsset` を含む3通りの切り替え、共通シーンの一時保持、段階操作、`TryGetStrettoInfo`、Administrator の表示、Attacca Sample のボタンを実装した。Unityでの確認を後回しにして実装を終える方針になったため、Round 1 と同じPRへ積み、7.12.0 と 7.13.0 には分けていない。版はマージのときに決める。

設計から変えた点と、設計に無かった点:

- 次がSuiteの場合は、`UnloadFirst` / `Parallel` / `Overlap` でも全シーンを眠らせてロードし、依存の段階順に起こす。先の段階の初期化が終わる前に、後の段階の `Start` が走らないようにするため。
- 先に消す順序で次のSuiteに失敗した場合は、前後の共通シーンも片付ける。前後のどちらのSuiteも手放し、持ち主がいなくなるため。
- 一括の `CrossLoadAsync` の途中では、段階操作を `InvalidOperationException` で断る。
- 用意の途中で `CancelCrossLoadAsync` を呼ぶと、待っている `PrepareCrossLoadAsync` は `false` を返す。
- `StrettoInfo` のシーン名は `FromSceneNames` / `ToSceneNames` の一覧にした。

確認したこと:

- Unity APIの代用品を使い、切り替え、Suite、`Stretto`、ロードのテスト130件を .NET 上で実行し、すべて成功した。

### 未実施の確認

> **2026-12-26 の確認結果**: パッケージの d0e0f52（7.11.1 に修正を加えたもの）を Unity 6000.3.28f1 で確認した。コンパイルはエラー0件、EditMode 1,330件と PlayMode 40件はすべて成功した。StandaloneWindows64 向けのスクリプトのコンパイルも、リリースと開発の両方でパッケージのエラーは無かった。以下のうち、画面や操作の目視、実機のビルドは引き続き未実施である。

- Unity 6 でのコンパイル、EditModeテスト、PlayModeテスト（`SceneDormancyRuntimeTests` を含む）
- `LoadFirst` で次のシーンが1フレームも先に映らないこと
- シーンが1つだけの状態から `UnloadFirst` と `Parallel` が動くこと
- `Parallel` と `UnloadFirst` の所要時間の差
- `AttaccaTests` など、Unityが要るテストに足した分
- 段階操作を Attacca Sample のボタンで進めたときの見え方
- Administrator の Attacca パネルの表示
- 眠らせたシーンの NavMesh とライトマップの扱い
- スクリプトで生成した `.meta` 16件に、Unityが差分を出さないこと

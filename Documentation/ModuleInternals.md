# モジュールの内部構造

この文書は、フレームワーク本体を開発する人向けに、各モジュールの内部のクラス構成をまとめたものです。利用者向けのモジュール文書（`Assets/SymphonyFramework/Documentation~/Modules/`）には、使うための情報だけを載せ、内部構造はここへ置きます。

- 置き場所を分けた経緯は [Designs/UserFacingModuleDocuments.md](./Designs/UserFacingModuleDocuments.md) にあります。
- 層の考え方は [DesignPhilosophy.md](./DesignPhilosophy.md) にあります。
- 内部構造を変えたときは、この文書の該当する節を同じ変更で直します。

## 全体

### アセンブリの参照

```mermaid
flowchart LR
    Consumer["利用側アセンブリ"] --> Runtime["SymphonyFramework"]
    Consumer -. "自動生成enum・ポーズカテゴリーを使う場合" .-> Enum["SymphonyFramework.Enum"]
    Enum --> Runtime
    Consumer -. "旧名を使っている間だけ" .-> Obsolete["SymphonyFramework.Obsolete"]
    Obsolete --> Runtime
    Editor["SymphonyFramework.Editor"] --> Runtime
    Editor --> Core["SymphonyFramework.Core"]
    Runtime --> Core
    Runtime --> Addressables["Unity.Addressables"]
    Runtime --> ResourceManager["Unity.ResourceManager"]
```

- `SymphonyFramework`: Runtime API、Component、設定型、Utilityを含むメインアセンブリ。
- `SymphonyFramework.Core`: RuntimeとEditorが共有する定数・基盤。利用側が通常直接参照する必要はない。
- `SymphonyFramework.Editor`: Editor専用の設定画面、管理ウィンドウ、Drawer、Generator。Playerビルドには含まれない。
- `SymphonyFramework.Enum`: 利用プロジェクトのScene、Tag、Layer、Audio Groupとポーズカテゴリーのinterfaceが生成されるアセンブリ。`IPausable` 継承のため `SymphonyFramework` を参照する片方向依存。利用側からは自動生成型を使う場合だけasmdefへ参照を追加する。

- `SymphonyFramework.Obsolete`: 旧名のFacadeからの転送だけを持つ。本体からは参照しない。`Attacca`の`partial`である`LoadRequest`関連と、6.xの名前空間の目印は、`.asmref`で本体側へ含める。8.0.0で削除する。

参照方向は`Editor → Runtime → Core`です。RuntimeまたはCoreからEditorへ逆参照しません。

### 起動と終了

`Orchestrator`がComposition Rootです。利用側でBootstrapを作る必要はありません。

```mermaid
sequenceDiagram
    participant Unity
    participant Orchestrator as Orchestrator
    participant Systems as Subsystems
    participant Scene as Initial Scene

    Unity->>Orchestrator: BeforeSceneLoad
    Orchestrator->>Orchestrator: 前回の状態をShutdown
    Orchestrator->>Orchestrator: DontDestroyOnLoadオブジェクト生成
    Orchestrator->>Systems: Manuscript → Fermata → Partitura → Attacca（Suiteを含む） → Sonority → Debug HUDを初期化
    Unity->>Scene: 最初のシーンをロード
    Unity->>Orchestrator: AfterSceneLoad
    Orchestrator->>Systems: SceneLoadConfigを渡してシーン管理開始
    Note over Orchestrator,Systems: 終了時は初期化と逆順にResetRuntimeState
```

Play ModeのDomain Reloadが無効でも状態を持ち越さないよう、開始時に既存状態を破棄し、終了時は初期化済みサブシステムを逆順で解放します。

### 公開Facadeと拡張点

```mermaid
classDiagram
    class Partitura {
        <<static>>
        Register()
        RegisterWithAutoDispose()
        Unregister()
        Get()
        TryGet()
        Inject()
        CreateInstance()
        GetRegistrationInfos()
        TryGetRegistrationInfo()
    }
    class RegistrationInfo {
        <<readonly struct>>
        ServiceType
        Instance
        LifetimeEnum
    }
    class IInjectable {
        <<interface>>
        Inject()
    }
    class Attacca {
        <<static>>
        LoadAsync()
        UnloadAsync()
        SetActiveScene()
        GetSceneInfos()
        TryGetSceneInfo()
        GetSuiteInfos()
        TryGetSuiteInfo()
    }
    class SuiteAsset {
        <<ScriptableObject>>
        SuiteName
        Entries
    }
    class Movimento {
        <<readonly struct>>
        SceneName
        Priority
    }
    class LoadInfo {
        <<readonly struct>>
        SceneName
        State
        Priority
        Progress
        IsActive
    }
    class IInitializeAsync {
        <<interface>>
        InitializeAsync()
    }
    class Manuscript {
        <<static>>
        Get()
        LoadAsync()
        SaveAsync()
        DeleteAsync()
    }
    class Content {
        <<abstract>>
    }
    class LoaderStrategy {
        <<abstract>>
        LoadJsonAsync()
        SaveJsonAsync()
        DeleteCoreAsync()
        SerializeToJson()
        OverwriteFromJson()
    }
    class Sonority {
        <<static>>
        GetSource()
        TryGetSource()
        SetVolume()
    }
    class Fermata {
        <<static>>
        SetPause()
        Register()
        WaitForSecondsAsync()
    }
    class IPausable {
        <<interface>>
        Pause()
        Resume()
    }

    Partitura --> RegistrationInfo : 登録状態のスナップショット
    Partitura --> IInjectable : 注入
    Attacca --> Movimento : ロード対象と優先度
    Attacca --> LoadInfo : 追跡状態のスナップショット
    Attacca ..> Partitura : ルートへ自動注入
    Attacca --> IInitializeAsync : 完了を待機
    Attacca --> SuiteAsset : 依存関係を持つシーンの組
    Manuscript --> Content : 型単位でキャッシュ
    Manuscript --> LoaderStrategy : 永続化を委譲
    Fermata --> IPausable : 状態を通知
```

Facadeは利用側の入口、interfaceと抽象classは利用側が実装する拡張点です。ConfigとManagerの内部実装はFacadeの背後に隠し、利用側へ公開しません。

### シーンロード時の連携

```mermaid
flowchart TD
    Request["Attacca.LoadAsync"] --> Load["シーンを非同期ロード"]
    Load --> Roots["ルートGameObjectを走査"]
    Roots --> Inject{"IInjectableを実装?"}
    Inject -- Yes --> Resolve["Partituraから依存を解決して注入"]
    Inject -- No --> Initialize
    Resolve --> Initialize{"IInitializeAsyncを実装?"}
    Initialize -- Yes --> Await["InitializeAsyncの完了を待機"]
    Initialize -- No --> Complete["優先度を評価してロード完了"]
    Await --> Complete
    Resolve -. "失敗" .-> Exception["InitializationException"]
    Await -. "失敗" .-> Exception
```

この連携が必要なシーンではUnity標準の`SceneManager.LoadScene`を直接使わず、`Attacca`を入口にします。

## Partitura

PartituraのRuntime内部では、登録Command、読み取り変換、表示状態、Unity所有処理を分離しています。

```mermaid
flowchart LR
    Locator["Partitura"] -->|Command| Service["PartituraService"]
    Service --> Registry["PartituraRegistry"]
    Registry --> Entity["RegistrationEntity"]
    Locator -->|Query| Query["PartituraQuery"]
    Query --> Registry
    Query --> Info["RegistrationInfo"]
    Query --> Dto["PartituraDto"]
    Service -->|状態変更event| ViewModel["PartituraViewModel"]
    ViewModel -->|ReactiveProperty| Window["PartituraWindow"]
    Service --> HostContract["IHost"]
    Host["HostComponent"] --> HostContract
    Host --> Unity["Component / Transform / Destroy"]
    Orchestrator["Orchestrator"] -->|生成・注入| Host
```

`PartituraQuery`だけがRegistry／Entityを読み取り、利用側には`RegistrationInfo`、Viewには内部Dtoを返します。`PartituraWindow`はViewModelを購読し、登録状態が変わったときだけ再描画します。

通常登録が型重複で失敗しても候補payloadを解放しません。`RegisterWithAutoDispose`を選んだ場合だけ、失敗した候補を`HostComponent`が`IDisposable`またはComponentとして解放します。RegistryとEntityはUnity APIを参照しません。

## Attacca

Attaccaの内部では、Commandと読み取りを分離しています。

```mermaid
flowchart LR
    Loader["Attacca"] -->|Command| Service["LoadService"]
    Service --> Registry["LoadRegistry"]
    Registry --> Entity["LoadEntity"]
    Loader -->|Query| Query["LoadQuery"]
    Query --> Registry
    Query --> Info["LoadInfo"]
    Service -->|状態変更event| ViewModel["LoadViewModel"]
    ViewModel -->|ReactiveProperty| Window["AttaccaWindow"]
```

`LoadQuery`だけがRegistry／Entityを読み取り、利用側には`LoadInfo`、Viewには内部Dtoを返します。`AttaccaWindow`はViewModelを購読し、RuntimeのRegistryやEntityを直接参照しません。

## Suite

Suite は Attacca の機能の1つです。公開の入口は `Attacca` で（7.9 までの `Suite` クラスは、8.0.0 で削除する転送として残しています）、Suite を扱う部分は `Attacca.Suite.cs` に分けています。`Attacca.Initialize` がシーン用の `LoadService` を組み立てた後に、それを土台にして Suite の内部状態を組み立てます。

| 層 | 型 | 役割 |
| --- | --- | --- |
| Adaptor | `Attacca`（`Attacca.Suite.cs`） | `SuiteAsset` を受け取る公開API |
| Application | `SuiteService` | 層順のロードと保持規則の実行 |
| Application | `SuiteRegistry` | ブロックの追跡と、シーンごとの保持元の記録 |
| Domain | `SuiteLoadEntity` | ブロック1件の実行計画と状態 |
| Domain | `SuiteGraphPlanner` | 依存グラフの検証とトポロジカル層の算出 |

内部の依存は `SuiteService` → `LoadService` の一方向です。`SuiteService` は `LoadServiceLoader` を通してシーンをロードし、`LoadService` は Suite の型を参照しません。シーン名を指定した `Attacca.UnloadAsync` は、公開の入口で `SuiteRegistry` を調べ、保持中のシーンを拒否します。

起動時の Suite（`SceneLoadConfig` の「初期化時にロードするSuite」）も `Attacca` が組み立てます。シーン名の集合と `LoadInitialSuitesAsync` を `LoadService` へ渡し、「初期シーン → Suite → 残りの整理」の順に実行します。

## Manuscript

Save DataのRuntime内部も同じ形で、処理順、読み取り変換、表示状態を分離しています。

```mermaid
flowchart LR
    Facade["Manuscript"] -->|Command| Service["ManuscriptService"]
    Service --> Registry["EntryRegistry"]
    Registry --> Entity["EntryEntity"]
    Facade -->|Query| Query["ManuscriptQuery"]
    Query --> Registry
    Query --> Info["EntryInfo"]
    Query --> Dto["ManuscriptDto"]
    Service --> Runner["LoaderOperationRunner"]
    Detached["DetachedContentService"] --> Runner
    Runner --> Gate["KeyedOperationGate"]
    Runner --> Loader["LoaderStrategy"]
    Service -->|状態変更event| ViewModel["ManuscriptViewModel"]
    ViewModel -->|変更通知event| Window["ManuscriptWindow"]
    Window -->|問い合わせ・Command| ViewStore["ManuscriptViewStore"]
    ViewStore -->|問い合わせ| Query
    ViewStore -->|Command| Service
    ViewStore -->|Window専用インスタンスのCommand| Detached
```

`LoaderOperationRunner`は、ローダーの解決、操作の直列化、失敗時の例外変換をまとめます。同じ型への操作は`KeyedOperationGate`が1つずつ順番に通します。同じ型の読み込みが重なった場合は、`LoadOperation`が1回の読み込みを共有します。

再読み込みと削除では、既存のインスタンスを書き換えずに新しいインスタンスへ差し替えます。

`ManuscriptQuery`だけがRegistry／Entityを読み取り、利用側には`EntryInfo`、Viewには内部Dtoを返します。`ManuscriptWindow`は表示状態を`ManuscriptViewModel`から購読し、操作と問い合わせは`ManuscriptViewStore`へ送ります。状態が変わったときにバインド元を評価し、解決した状態が変わった場合、または接続中のRegistry正本が差し替わった場合だけInspectorを再バインドします。

`ManuscriptViewStore`は表示状態を持たず、問い合わせをQueryへ、Commandを`ManuscriptService`へ委譲します。Window専用インスタンスのLoad／Save／Deleteは`DetachedContentService`へ渡され、通常操作と同じLoaderと例外変換を使いますが、Registryを読み書きせず、状態変更eventも発行しません。

永続化データが存在するかどうか（`Exists`）はQueryに含めません。ローダーへのI/Oであり、状態が変わるたびに全型分の問い合わせが走るためです。

## Sonority

Audioは読み取り経路の利用者（Editor WindowとMCP診断）が無いため、QueryとViewModelを持ちません。

```mermaid
flowchart LR
    Facade["Sonority"] -->|Command| Service["SonorityService"]
    Service --> Port["IAudioOutputPort"]
    Output["UnityAudioOutput"] --> Port
    Output --> SourceContract["ISourceProvider"]
    Output --> Registry["GroupRegistry"]
    Registry --> Entity["GroupEntity"]
    Output --> Voices["VoicePool"]
    Output --> HostContract["ISourceHost"]
    Host["SourceHost"] --> HostContract
    Host --> Factory["ISystemObjectFactory"]
    Output --> Config["AudioConfig / AudioMixer"]
```

`SonorityService`と`GroupEntity`はUnity APIへ触れません。Unityの音声へ触れる処理は`UnityAudioOutput`に集め、`Sonority.SetOutput`で別の出力へ差し替えられます。`AudioSource`を直接返すAPIは、出力が`ISourceProvider`を実装している場合だけ使えます。

`SourceHost`は**最初にAudioSourceを求められた時点で初めてGameObjectを生成します。** AudioMixerが未割り当てなどでAudioSourceを1つも作らない場合、GameObjectも作られません。

## Fermata

Pauseも同じ形で、状態の保持、購読の管理、表示状態を分離しています。

```mermaid
flowchart LR
    Facade["Fermata"] -->|Command| Service["FermataService"]
    Service --> State["StateEntity"]
    Service --> Registry["PausableRegistry"]
    Facade -->|Query| Query["FermataQuery"]
    Query --> State
    Query --> Registry
    Query --> Info["Info"]
    Query --> Dto["FermataDto"]
    Service -->|状態変更event| ViewModel["FermataViewModel"]
    ViewModel -->|ReactiveProperty| Window["FermataWindow"]
```

`StateEntity`が「状態が実際に変化したか」を判定するため、同じ値の再設定では`OnPauseChanged`を発行しません。

`OnPauseChanged`（利用側が購読する公開event）の購読者例外は握りません。`OnStateChanged`（表示専用）だけは発行側で捕捉してログへ出し、ViewModelの失敗をゲーム側のポーズ処理へ波及させません。

## Build Validation

| 型 | 役割 |
| --- | --- |
| BuildValidationConfig / BuildValidationSettingProvider | 設定の保存とProject Settings画面 |
| BuildValidationMenu / BuildValidationBuildProcessor | 手動実行とビルド前処理の入口 |
| UxmlDependencyValidator / UxmlSourceReference | Unity上の依存検査と、Unity APIを使わない参照文字列の解析 |
| FontSettingsValidator / FontSnapshot | SerializedObjectからの読み取りと、取得した値だけによる規則判定 |
| BuildValidationReport | エラー一覧と結果メッセージ |

実装はすべてEditorアセンブリ内にあり、検証用の公開APIは追加しません。自動初期化や常時ポーリングも行いません。

# Suite の Attacca への統合

## 目的

シーンのロードの入口が `Attacca` と `Suite` の2つに分かれており、利用側は同じ目的の操作を別のクラスから選ぶ必要がある。入口を `Attacca` の1つにし、渡すもの（シーン名、`Movimento`、`SuiteAsset`）で動作を選べるようにする。

`LoadRequest` という名前は処理の都合を表しており、音楽用語でそろえた他の名前と合わない。`Attacca` の相棒になる名前へ改める。

## 決定事項

- **改名後の名前は `Movimento`（イタリア語で「楽章」）。** 利用者が候補から選んだ。`Attacca`（切れ目なく次の楽章へ）でつなぐ1つの楽章を表す。
- **Suite の設定トグルは無くす。** Attacca を有効にすると Suite も使える。
- **SemVer は minor（7.10.0）。** 旧APIは警告付きで残し、8.0.0 で削除する。
- **`SuiteAsset` などの型は `SymphonyFramework.SuiteModule` に残す。** 名前空間を移すと、非推奨の期間を挟めずに利用側のコンパイルが壊れるため、8.0.0 で改めて判断する。

## 公開API

```csharp
Attacca.LoadAsync(SuiteAsset suite, IProgress<float> progress = null, CancellationToken token = default);
Attacca.UnloadAsync(SuiteAsset suite, IProgress<float> progress = null, CancellationToken token = default);
Attacca.IsLoaded(SuiteAsset suite);
Attacca.TryGetSuiteInfo(SuiteAsset suite, out SuiteInfo suiteInfo);
Attacca.TryGetSuiteInfo(string suiteName, out SuiteInfo suiteInfo);
Attacca.GetSuiteInfos();

public readonly struct Movimento // 旧 LoadRequest
```

`SuiteAsset` を渡す照会は、アセットの一致も調べる。同じ名前の別アセットが追跡中でも、その状態を返さない。

## ファイル構成

- `Runtime/Attacca/Attacca.Suite.cs`: Suite を受け取る操作。`Attacca` を関心事で分けた partial。
- `Runtime/Attacca/Movimento.cs`: `LoadRequest.cs` から改名。
- `Runtime/Suite/`: `SuiteAsset` などの型と内部実装。位置は変えない。
- `Runtime/Obsolete/SymphonyFramework.SuiteModule/Suite.cs`: 旧 `Suite` の転送。
- `Runtime/Obsolete/SymphonyFramework.AttaccaModule/`: 旧 `LoadRequest` と、それを受け取る `Attacca` のオーバーロード。
- `Editor/Administrator/`: `AttaccaWindow` の中へ `SuiteWindow` を入れ、Suite パネルを一覧から外す。

## 依存方向

`Attacca` が `LoadService` と `SuiteService` の両方を組み立てる。`SuiteService` → `LoadService` の一方向は保ち、`LoadService` は Suite の型を参照しない。Orchestrator が2つを関数で橋渡ししていた仕組み（`SetSuiteHoldQuery`）は不要になるため削除する。

## エラー処理

これまでの `Suite` と同じ。引数の誤りと依存グラフの誤りは例外、シーンのロード失敗は `false`。

## 影響範囲

- `Suite.*` と `LoadRequest` は警告（CS0618）付きで動く。
- **Attacca が有効で Suite が無効だったプロジェクトでは、Suite が初期化されるようになる。** 「初期化時にロードするSuite」を設定していれば、起動時にロードする。
- `null` を型なしで渡す呼び出し（`Attacca.UnloadAsync(null)`）は、オーバーロードを決められずコンパイルエラーになる。
- Administrator の Suite パネルの表示設定は使われなくなる。

## テストの置き場と種別

EditMode の `Tests/Editor/` に置く。

- `AttaccaSuiteTests`: 引数の検証、未初期化、照会、旧 `Suite` からの転送。
- `MovimentoTests`: 値の保持と、旧 `LoadRequest` からの変換。
- `FeatureSelectionTests` / `FeatureConfigTests`: Suite のトグルが無いこと、旧設定の読み込み。
- `SuiteWindowTests`: Attacca パネルの中に Suite 欄があること。

## 実施レポート

- コンパイル: コンテナで、パッケージの Core と Runtime、変更したテストの一部をスタブとともにコンパイルし、この変更による新しいエラーが無いことを確認した。
- テストの実行: コンテナに Unity が無いため、実行していない。

### 未実施の確認

- Unity 6000.3 でのコンパイル（Editor のコードとサンプルを含む）
- EditMode と PlayMode のテスト
- Symphony Administrator の Attacca パネルの表示
- Suite Sample と Action Game Sample の再生

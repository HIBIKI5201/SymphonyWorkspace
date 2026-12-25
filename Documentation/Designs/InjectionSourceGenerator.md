# Partituraの注入をSource Generatorで生成する

Issue: [SymphonyFramework#129](https://github.com/HIBIKI5201/SymphonyFramework/issues/129)

実装: [PR #267](https://github.com/HIBIKI5201/SymphonyFramework/pull/267)

## 目的

`IInjectable<T...>` への注入と `Partitura.CreateInstance` を、実行時のリフレクションから、コンパイル時に生成したコードへ置き換える。事前の検討は[RoslynSourceGeneratorPrototype.md](RoslynSourceGeneratorPrototype.md)にある。

## 公開API

生成コードの登録先として `InjectionRegistry` を加える。生成コードは利用側のアセンブリに入るため `public` にするが、利用者が直接呼ぶ必要はない。

## ファイル構成

| パス | 内容 |
| --- | --- |
| `Generators/SymphonyFramework.Generators.dll` | `RoslynAnalyzer` ラベルを付けたGenerator。全プラットフォームで無効 |
| `Generators/Source~/` | Generatorのソース。Unityのインポート対象外 |
| `Runtime/Partitura/InjectionRegistry.cs` | 型ごとの注入と生成の処理を保持する |
| `Runtime/Partitura/Partitura.Injection.cs` | 登録があれば使い、無ければリフレクションで処理する |
| `Tests/Editor/InjectionRegistryTests.cs` | 登録と結果の一致 |
| `Tests/Runtime/InjectionRegistryRuntimeTests.cs` | Play Mode開始時の登録 |

## 依存方向

GeneratorはRuntimeから参照しない。生成コードが `InjectionRegistry` を参照する。

## エラー処理

生成できない型（`private` の入れ子の型など）は、診断を出さずリフレクションに戻す。結果は変わらない。

## 影響範囲

利用側のコードと設定は変わらない。Frameworkを参照するアセンブリごとに、生成ファイルが1つ増える。

## テストの置き場と種別

EditModeとPlayMode。登録の有無で同じ結果になることを確かめる。

## 動作確認手順

1. サンプルを再生し、注入が動くことを確かめる。
2. IL2CPPでビルドし、同じ結果になることを確かめる。

## バージョン判断

公開型の追加のため minor（7.7.0）。

## この Round で触るバージョン関連ファイル

`package.json`、`CHANGELOG.md`、`README.md`、`Core/Constant.cs`、`Documentation~/index.md`、生成物の `Documentation~/Html/`。

## 実施レポート

### 実装した内容

上の設計のとおり。Generatorの `dotnet build` は、AGENTS.md §7 の例外（`Source~/` に置く配布物のビルド）に沿っている。

### 設計から変えた点

- ロードマップの129-1の仮実装は作らず、129-2の本実装へ進んだ。
- enumの生成は対象から外した。入力がProject Settingsにあり、コンパイル時のソースに無いためである。
- Fermataのカテゴリー判定とManuscriptのデータ生成も変えていない。型ごとに結果を保持しており、効果が小さい。

### 検証結果

- 2026-12-25にUnity 6000.3.28f1で、全変更をまとめた7.9.0を確認した。コンパイルはエラー0件、警告0件、PlayModeは24件すべて成功した。EditModeは1093件中1087件成功で、失敗のうち5件は検証用PCに残っていた `.meta` だけの旧フォルダによる `RuntimeFolderLayoutTests`、1件は `AddressableRegistrationPlannerTests` のテストの書き方の誤りである。後者は直した後の再実行で成功した。
- 生成コードによる注入が、Unityの再生中に動くことを確かめた。
- Roslyn 4.3で、継承、ジェネリック、入れ子、既定値、`[Obsolete]` を含む入力から生成し、生成コードがコンパイルできることと、リフレクションと同じ結果になることを確かめた。
- パッケージの `.meta` は `scripts/generate_meta.py` で生成した。
- `release_round.py preflight` に残る指摘は、リリース済みの 7.3.0 の CHANGELOG で Add と Fix が同居している1件だけである。


### 未実施の確認

- IL2CPPビルドでの動作。
- 129-3で挙げた、Unity上での生成時間と初回の注入時間の比較。

### 振り返り

リフレクションを残したことで、生成できない型を利用者へ直させずに済んだ。

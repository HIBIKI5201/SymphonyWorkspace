# コンストラクタ注入の診断

Issue: [SymphonyFramework#109](https://github.com/HIBIKI5201/SymphonyFramework/issues/109)

実装: [PR #279](https://github.com/HIBIKI5201/SymphonyFramework/pull/279)

## 目的

`Partitura.CreateInstance` は6.8.0で、生成処理のコンパイル時生成は7.7.0（#129）で入った。[ロードマップ](../IssueImplementationRoadmap.md)の109-1と109-2のうち、残っていたのは**失敗する型をコンパイル時に知らせる診断**と、その文書である。

## 公開API

無し。`SymphonyFramework.Generators.dll` に `ConstructorInjectionAnalyzer` を加える。

| ID | 条件 |
| --- | --- |
| `SYMPHONY0001` | 抽象型、interface、値型 |
| `SYMPHONY0002` | `public` なコンストラクタが無い |
| `SYMPHONY0003` | 引数が最多の `public` コンストラクタが2つ以上ある |
| `SYMPHONY0004` | 必須の引数をたどると循環する |

## 設計判断

- **エラーではなく警告にする。** エラーにすると、例外を前提にした既存の利用側コードがコンパイルできなくなる。厳しくしたいプロジェクトは、IDごとに重大度を上げられる。
- **未登録の依存は診断しない。** 登録は実行時に行われ、別のアセンブリからも行えるため、コンパイル時には決まらない。実行時の `NotRegisteredException` に任せる。
- **循環は、他に生成手段が無い型だけをたどる。** `public` なコンストラクタを1つだけ持つ具象クラスに限り、既定値のある引数はたどらない。誤った警告を出さないためである。
- **GeneratorではなくAnalyzerで出す。** `#pragma warning disable` が効き、生成処理のキャッシュにも影響しない。
- 対象型の指定に属性は使わない。`CreateInstance` の呼び出しから決まるためである。

## バージョン判断

後方互換な追加のため minor。警告が新しく出る場合がある。版はマージの段階で決める。

## 実施レポート

実施日: 2026-12-25

### 実装した内容

上の設計のとおり。DLLは、変更前のソースから配布中のDLLと同じハッシュを再現できることを確かめたうえで、作り直した。

### 設計から変えた点

無し。

### 検証結果

Roslyn 4.3で、警告すべき型8件と、警告してはいけない呼び出し10件（既定値、interface、別のコンストラクタ、record、ジェネリックなど）、`#pragma` による抑止を確かめ、すべて期待どおりだった。生成コードも従来どおり出力され、コンパイルできた。

### 未実施の確認

> **2026-12-26 の確認結果**: パッケージの d0e0f52（7.11.1 に修正を加えたもの）を Unity 6000.3.28f1 で確認した。コンパイルはエラー0件、EditMode 1,330件と PlayMode 40件はすべて成功した。StandaloneWindows64 向けのスクリプトのコンパイルも、リリースと開発の両方でパッケージのエラーは無かった。以下のうち、画面や操作の目視、実機のビルドは引き続き未実施である。

- UnityがAnalyzerを読み込み、Consoleへ警告を出すこと。
- `PartituraInjectionTests` の `#pragma` がUnityのコンパイルでも効き、警告が0件になること。

# PlayerBuildTest

## 目的

Playerビルドの成否と、Playerでの動作を、必要なときに1コマンドで確かめる。

EditModeとPlayModeのテストはEditorの中で動くため、次の違いを見つけられない。

- Player向けのコンパイルとコードストリッピング、IL2CPPへの変換
- Preloaded Assetsからの設定の読み込み（Editorでは別の経路で読む）
- Development Buildとリリースで変わるログとDebug HUD
- 再起動をまたぐファイルの保存

対象はパッケージの [#289](https://github.com/HIBIKI5201/SymphonyFramework/issues/289) に挙がっているWindowsの確認である。

## 構成

| パス | 役割 |
| --- | --- |
| `scripts/player_build_test.py` | 入口。プロジェクトの用意、Unityの起動、Playerの起動、結果の集計 |
| `scripts/player_build_test/ProjectAssets/` | テスト用プロジェクトの `Assets/` へ入れるスクリプト |
| `ProjectAssets/Editor/PlayerBuilder.cs` | 設定とシーンの用意、ビルド |
| `ProjectAssets/PlayerProbe.cs` | Playerの中で動く確認 |
| `Assets/Editor/Scripts/PlayerBuildTestMenu.cs` | `Tools > PlayerBuildTest` のメニュー |
| `Build/PlayerTest/`（git管理外） | 生成したプロジェクト、Player、結果 |

パッケージには何も足さない。ワークスペースだけの開発用ツールである。

## 設計判断

### ワークスペースをビルドせず、別プロジェクトを作る

- ワークスペースのPlayer向けコンパイルは、外部パッケージ `com.unity.springbone` の不具合で失敗する（[#89](https://github.com/HIBIKI5201/SymphonyWorkspace/issues/89)）。検証用の依存がパッケージの確認を止める形になっている。
- Unityは同じプロジェクトを2つ開けない。別プロジェクトなら、作業中のEditorを閉じずに実行できる。
- 利用者の環境はパッケージを入れたプロジェクトであり、`Assets/` 直下へ置くワークスペースより近い。
- ワークスペースの設定（Scripting Backendなど）を書き換えずに済む。

この方法では、ワークスペース自体がビルドできることは確かめられない。それは #89 で扱う。

### パッケージは参照せず、複製して入れる

`manifest.json` の `file:` で参照すると、テスト用のUnityが作業中のフォルダへ `.meta` や設定を書き込める。複製なら作業中のファイルに触れず、ビルド中に編集しても結果が混ざらない。変わったファイルだけを写すため、2回目以降は再インポートが少ない。

複製には未コミットの変更も含む。何を確かめたかは、結果にコミットと未コミットの件数で残す。

依存パッケージは `package.json` の宣言だけに任せる。宣言の漏れが、ここでコンパイルエラーとして見つかる。Unityの標準モジュールだけは、ふつうの新規プロジェクトと同じくすべて有効にする。

### Playerを2回起動する

1回目に保存し、2回目に読む。同じプロセスの中で読み直しても、キャッシュと保存先を区別できない。

## 確かめる構成と内容

| 構成 | 内容 |
| --- | --- |
| `mono-dev` | Mono、Development Build |
| `mono-release` | Mono、リリース |
| `mono-debug-symbol` | Mono、リリース、`SymphonyDebug` を定義 |
| `il2cpp-release` | IL2CPP、リリース |
| `validate-on-build` | Validate On Buildを有効にし、GUIDを壊したUXMLでビルドが止まること |

起動するすべての構成で、次を確かめる。

| 確認 | 見ているもの |
| --- | --- |
| ビルドの種類 | 指定したバックエンドとDevelopment Buildになっている |
| `Component` の自動登録 | `Start` の時点で取得できる |
| 注入 | 生成コードとリフレクションの両方の経路で、同じ依存と既定値が入る |
| Attacca | シーンのロード、ルートへの自動注入、アンロード |
| `SymphonyTask` | 待機、戻り値、`WhenAll`、例外、キャンセル |
| 通常ログ | Development Buildと `SymphonyDebug` で出て、リリースで出ない |
| Debug HUD | 疑似入力の Shift + D + P で、開発用の構成だけに現れる |
| 保存 | ファイルへ保存でき、再起動後に読め、壊すと控えから戻り、削除できる |
| 設定 | `Resources` の外の設定で選んだローダーが使われる（保存先で判定） |
| エラーログ | 想定外のエラーが1件も出ない。最初のシーンより前と、終了処理中も含む |

## 失敗の扱い

- 1つの構成の失敗で、残りの構成を止めない。ビルド中の例外と、Playerを起動できない場合も、その構成の失敗として記録する。
- 結果のJSONは、一時ファイルへ書き終えてから置き換える。読めない場合は、結果が無い場合と同じく失敗にする。
- 同じWindowsユーザーが同時に2つ実行した場合は、後から始めた方を終了コード2で断る。作業フォルダを分けても、Playerの保存先は1つしかなく、互いのセーブデータを壊すためである。
- Playerが途中で止まった場合は時間切れとして終わらせ、止まった確認の名前を出す。結果のファイルが無い、または最後まで進んでいない場合は成功にしない。
- IL2CPPのモジュールが無い場合は、飛ばして成功にせず、失敗として理由を出す。
- 名前で参照している `internal` な型とフィールド（`FeatureConfig`、`SaveDataConfig._loader`、`JsonUtilityFileLoaderStrategy`、`BuildValidationConfig`、`HUDShortcutListener`、`HUDDrawer`）を改名すると、このテストが失敗する。見つからない場合は、直す場所をエラーに書く。

## 対象にしないもの

- Android、iOS、WebGL。実機やブラウザでの起動と、結果の回収が別に要る（[#290](https://github.com/HIBIKI5201/SymphonyFramework/issues/290)）。
- 見た目と操作感。Playerはウィンドウを出さずに起動する。
- GitHub Actionsでの実行。Unityのライセンスの登録が要る。
- 注入と `SymphonyTask` の計測。

## 実施レポート

2026-12-26、Windows、Unity 6000.3.28f1、パッケージ 7.11.1（`3ef7ac5`）。

| 構成 | 結果 |
| --- | --- |
| `mono-dev` / `mono-release` / `mono-debug-symbol` | ビルドは成功。起動後の確認は、下の1件を除いて成功 |
| `il2cpp-release` | **未確認。** 確認したPCにIL2CPPのモジュールが無い |
| `validate-on-build` | 成功 |

- 見つかった問題: 最初のシーンで、`Component` の自動登録が `Start` に間に合わない。3構成すべてで起き、登録は同じフレームの中で遅れて反映される。`Documentation~/Modules/Partitura.md` の SL-07 と食い違う。`Start` は `FixedUpdate` の外で呼ばれている。それより前の `EarlyUpdate` で呼ばれている可能性が高いが、直接は確かめていない。7.11.2で直した（[AutoRegistrationStartTiming.md](./AutoRegistrationStartTiming.md)）。
- 所要時間: 初回は `mono-dev` だけで約5分、2回目以降はIL2CPPを除く全構成で約2分。
- メニュー: コンパイルはエラー0件。メニューからの起動は未確認。

using System.IO;

using NUnit.Framework;

namespace SymphonyWorkspace.Samples.Tests
{
    /// <summary> サンプルの取り込みと書き戻しで、編集を黙って失わないことを検証する。 </summary>
    public sealed class SampleFolderPairTests
    {
        private string _root;
        private SampleFolderPair _pair;

        /// <summary> 一時フォルダへ、入れ子のファイルを持つ正本を作る。 </summary>
        [SetUp]
        public void SetUp()
        {
            _root = Path.Combine(Path.GetTempPath(), Path.GetRandomFileName());
            _pair = CreatePair("Assets");
            Write(_pair.PackagePath, "Sample.unity", "scene");
            Write(_pair.PackagePath, "Scripts/A.cs", "a");
            Write(_pair.PackagePath, "Scripts/A.cs.meta", "guid");
        }

        /// <summary> 一時フォルダを消す。 </summary>
        [TearDown]
        public void TearDown() => Directory.Delete(_root, recursive: true);

        /// <summary> 取り込むと、metaと入れ子を含めて同じ内容になる。 </summary>
        [Test]
        public void Import_NotImported_CopiesEverythingAndIsInSync()
        {
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.NotImported));

            _pair.Import();

            Assert.That(Read(_pair.AssetsPath, "Scripts/A.cs.meta"), Is.EqualTo("guid"));
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.InSync));
        }

        /// <summary> 編集、追加、削除を書き戻すと、正本が作業用コピーと同じになる。 </summary>
        [Test]
        public void Export_EditedAddedAndDeletedFiles_ReplacesPackage()
        {
            _pair.Import();
            Write(_pair.AssetsPath, "Sample.unity", "edited");
            Write(_pair.AssetsPath, "Scripts/B.cs", "b");
            File.Delete(Path.Combine(_pair.AssetsPath, "Scripts/A.cs"));
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.EditedInAssets));

            _pair.Export();

            Assert.That(Read(_pair.PackagePath, "Sample.unity"), Is.EqualTo("edited"));
            Assert.That(Read(_pair.PackagePath, "Scripts/B.cs"), Is.EqualTo("b"));
            Assert.That(File.Exists(Path.Combine(_pair.PackagePath, "Scripts/A.cs")), Is.False);
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.InSync));
        }

        /// <summary> どちら側が変わったかを見分ける。 </summary>
        [Test]
        public void GetState_ChangedSides_AreDistinguished()
        {
            _pair.Import();

            Write(_pair.PackagePath, "Sample.unity", "newer");
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.ChangedInPackage));

            Write(_pair.AssetsPath, "Scripts/A.cs", "edited");
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.Conflicted));
        }

        /// <summary> 同期の記録が無い古い取り込みは、内容が違えば編集済みかもしれないものとして扱う。 </summary>
        [Test]
        public void GetState_WithoutSyncRecord_IsConflictedOnlyWhenDifferent()
        {
            Write(_pair.AssetsPath, "Sample.unity", "scene");
            Write(_pair.AssetsPath, "Scripts/A.cs", "a");
            Write(_pair.AssetsPath, "Scripts/A.cs.meta", "guid");
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.InSync));

            Write(_pair.AssetsPath, "Sample.unity", "old");
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.Conflicted));
        }

        /// <summary> 正本がまだ無い新しいサンプルを書き戻せる。 </summary>
        [Test]
        public void Export_NewSample_CreatesPackageFolder()
        {
            Directory.Delete(_pair.PackagePath, recursive: true);
            Write(_pair.AssetsPath, "New.unity", "new");
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.EditedInAssets));

            _pair.Export();

            Assert.That(Read(_pair.PackagePath, "New.unity"), Is.EqualTo("new"));
        }

        /// <summary> 作業用コピーの場所が変わっても、編集したかどうかを判定できる。 </summary>
        [Test]
        public void GetState_AssetsFolderMoved_KeepsEditedState()
        {
            _pair.Import();
            Write(_pair.AssetsPath, "Sample.unity", "edited");

            SampleFolderPair moved = CreatePair("AssetsNext");
            Directory.Move(_pair.AssetsPath, moved.AssetsPath);

            Assert.That(moved.GetState(), Is.EqualTo(SampleStateEnum.EditedInAssets));
        }

        /// <summary> コピー元が無ければ、写す先を消さずに失敗する。 </summary>
        [Test]
        public void Import_MissingPackage_ThrowsWithoutDeletingCopy()
        {
            _pair.Import();
            Directory.Delete(_pair.PackagePath, recursive: true);

            Assert.Throws<DirectoryNotFoundException>(() => _pair.Import());
            Assert.That(Read(_pair.AssetsPath, "Sample.unity"), Is.EqualTo("scene"));
        }

        /// <summary> コピーの途中で失敗しても、写す先が変わらず、書きかけのフォルダも残らない。 </summary>
        [Test]
        public void Export_LockedSourceFile_KeepsPackageAndLeavesNoTemporaryFolder()
        {
            _pair.Import();
            Write(_pair.AssetsPath, "Sample.unity", "edited");

            string lockedPath = Path.Combine(_pair.AssetsPath, "Scripts/A.cs");
            using (new FileStream(lockedPath, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
            {
                Assert.Throws<IOException>(() => _pair.Export());
            }

            Assert.That(Read(_pair.PackagePath, "Sample.unity"), Is.EqualTo("scene"));
            Assert.That(Directory.GetDirectories(_root, "*~"), Is.Empty);
            Assert.That(_pair.GetState(), Is.EqualTo(SampleStateEnum.EditedInAssets));
        }

        /// <summary> 置き換えの途中で止まった後は、退避した内容を戻してから始める。 </summary>
        [Test]
        public void Export_AfterInterruptedReplace_RestoresPreviousAndSucceeds()
        {
            _pair.Import();
            Write(_pair.AssetsPath, "Sample.unity", "edited");
            Directory.Move(_pair.PackagePath, _pair.PackagePath + ".previous~");

            _pair.Export();

            Assert.That(Read(_pair.PackagePath, "Sample.unity"), Is.EqualTo("edited"));
            Assert.That(Directory.GetDirectories(_root, "*~"), Is.Empty);
        }

        /// <summary> 作業用コピーの場所だけを変えた組を作る。 </summary>
        /// <param name="assetsName"> 作業用コピーのフォルダ名。 </param>
        /// <returns> 正本と同期の記録を共有する組。 </returns>
        private SampleFolderPair CreatePair(string assetsName) => new(
            Path.Combine(_root, "Package"),
            Path.Combine(_root, assetsName),
            Path.Combine(_root, "Library", "sample.txt"));

        /// <summary> フォルダを作ってからファイルを書く。 </summary>
        /// <param name="folder"> 基準のフォルダ。 </param>
        /// <param name="relative"> 相対パス。 </param>
        /// <param name="content"> 内容。 </param>
        private static void Write(string folder, string relative, string content)
        {
            string path = Path.Combine(folder, relative);
            Directory.CreateDirectory(Path.GetDirectoryName(path));
            File.WriteAllText(path, content);
        }

        /// <summary> ファイルを読む。 </summary>
        /// <param name="folder"> 基準のフォルダ。 </param>
        /// <param name="relative"> 相対パス。 </param>
        /// <returns> 内容。 </returns>
        private static string Read(string folder, string relative) =>
            File.ReadAllText(Path.Combine(folder, relative));
    }
}

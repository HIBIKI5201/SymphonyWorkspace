using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;

namespace SymphonyWorkspace.Samples
{
    /// <summary>
    ///     サンプル1件の、正本と作業用コピーの組。
    /// </summary>
    /// <remarks>
    ///     最後に同期した内容の要約を記録しておき、どちら側が変わったかを見分ける。
    ///     これが無いと、書き戻していない編集を取り込みで消したり、新しい正本を古いコピーで上書きしたりする。
    /// </remarks>
    public sealed class SampleFolderPair
    {
        // 末尾が「~」のフォルダはUnityが読み込まない。途中で止まって残っても、型が重複しない。
        private const string TEMPORARY_SUFFIX = ".writing~";
        private const string PREVIOUS_SUFFIX = ".previous~";

        private readonly string _basePath;

        /// <summary> 組を作る。ファイルには触れない。 </summary>
        /// <param name="packagePath"> 正本のフォルダ。 </param>
        /// <param name="assetsPath"> 作業用コピーのフォルダ。 </param>
        /// <param name="basePath"> 最後に同期した内容の要約を置くファイル。 </param>
        public SampleFolderPair(string packagePath, string assetsPath, string basePath)
        {
            PackagePath = packagePath ?? throw new ArgumentNullException(nameof(packagePath));
            AssetsPath = assetsPath ?? throw new ArgumentNullException(nameof(assetsPath));
            _basePath = basePath ?? throw new ArgumentNullException(nameof(basePath));
        }

        /// <summary> 正本のフォルダ。 </summary>
        public string PackagePath { get; }

        /// <summary> 作業用コピーのフォルダ。 </summary>
        public string AssetsPath { get; }

        /// <summary> 現在の内容を比べ、どちら側が変わったかを返す。 </summary>
        /// <returns> 正本と作業用コピーの関係。 </returns>
        public SampleStateEnum GetState()
        {
            if (!Directory.Exists(AssetsPath)) { return SampleStateEnum.NotImported; }

            // まだ書き戻していない新しいサンプルには正本が無い。
            if (!Directory.Exists(PackagePath)) { return SampleStateEnum.EditedInAssets; }

            string package = ComputeDigest(PackagePath);
            string assets = ComputeDigest(AssetsPath);

            if (package == assets) { return SampleStateEnum.InSync; }

            string synced = File.Exists(_basePath) ? File.ReadAllText(_basePath) : null;

            if (synced == package) { return SampleStateEnum.EditedInAssets; }

            return synced == assets ? SampleStateEnum.ChangedInPackage : SampleStateEnum.Conflicted;
        }

        /// <summary> 正本を<c>Assets/</c>へ写す。作業用コピーの変更は失われる。 </summary>
        public void Import() => Mirror(PackagePath, AssetsPath);

        /// <summary> 作業用コピーを正本へ書き戻す。作業用コピーで消したファイルは正本からも消える。 </summary>
        public void Export() => Mirror(AssetsPath, PackagePath);

        /// <summary> 写した側が写した元と同じ内容になるようにし、同期した内容を記録する。 </summary>
        /// <param name="source"> 写す元。 </param>
        /// <param name="destination"> 写す先。 </param>
        private void Mirror(string source, string destination)
        {
            if (!Directory.Exists(source))
            {
                throw new DirectoryNotFoundException($"コピー元がありません。 path: '{source}'");
            }

            // 途中で失敗しても写す先を壊さないよう、隣へ書き終えてから置き換える。
            string temporary = destination + TEMPORARY_SUFFIX;
            string previous = destination + PREVIOUS_SUFFIX;

            // 前回の置き換えが途中で止まっていれば、置き換える前の内容へ戻してから始める。
            if (Directory.Exists(previous) && !Directory.Exists(destination)) { Directory.Move(previous, destination); }

            DeleteIfExists(previous);
            DeleteIfExists(temporary);

            try
            {
                CopyDirectory(source, temporary);
                Replace(temporary, destination, previous);
            }
            catch
            {
                DeleteIfExists(temporary);
                throw;
            }

            Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(_basePath)));
            File.WriteAllText(_basePath, ComputeDigest(destination));
            DeleteIfExists(previous);
        }

        /// <summary> 写す先を退避してから置き換える。失敗したら退避した内容へ戻す。 </summary>
        /// <param name="temporary"> 書き終えた新しい内容。 </param>
        /// <param name="destination"> 写す先。 </param>
        /// <param name="previous"> 写す先の退避先。 </param>
        private static void Replace(string temporary, string destination, string previous)
        {
            bool hasPrevious = Directory.Exists(destination);
            if (hasPrevious) { Directory.Move(destination, previous); }

            try
            {
                Directory.Move(temporary, destination);
            }
            catch
            {
                if (hasPrevious) { Directory.Move(previous, destination); }

                throw;
            }
        }

        /// <summary> フォルダがあれば中身ごと消す。 </summary>
        /// <param name="path"> 対象のフォルダ。 </param>
        private static void DeleteIfExists(string path)
        {
            if (Directory.Exists(path)) { Directory.Delete(path, recursive: true); }
        }

        /// <summary> フォルダを中身ごと写す。 </summary>
        /// <remarks> <c>.meta</c>も写す。GUIDが変わると、シーンからスクリプトとアセットへの参照が切れる。 </remarks>
        /// <param name="source"> 写す元。 </param>
        /// <param name="destination"> 写す先。 </param>
        private static void CopyDirectory(string source, string destination)
        {
            Directory.CreateDirectory(destination);

            foreach (string file in Directory.GetFiles(source))
            {
                File.Copy(file, Path.Combine(destination, Path.GetFileName(file)));
            }

            foreach (string directory in Directory.GetDirectories(source))
            {
                CopyDirectory(directory, Path.Combine(destination, Path.GetFileName(directory)));
            }
        }

        /// <summary> 全ファイルの相対パスと内容から要約を作る。 </summary>
        /// <param name="root"> 対象のフォルダ。 </param>
        /// <returns> 内容が同じなら一致する文字列。 </returns>
        private static string ComputeDigest(string root)
        {
            using SHA256 sha = SHA256.Create();
            StringBuilder lines = new();

            foreach (string relative in Directory
                         .GetFiles(root, "*", SearchOption.AllDirectories)
                         .Select(path => path[(root.Length + 1)..].Replace('\\', '/'))
                         .OrderBy(path => path, StringComparer.Ordinal))
            {
                byte[] hash = sha.ComputeHash(File.ReadAllBytes(Path.Combine(root, relative)));
                lines.Append(relative).Append(' ').Append(Convert.ToBase64String(hash)).Append('\n');
            }

            return Convert.ToBase64String(sha.ComputeHash(Encoding.UTF8.GetBytes(lines.ToString())));
        }
    }
}

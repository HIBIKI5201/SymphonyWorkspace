using System;

using SymphonyFramework.ManuscriptModule;

namespace PlayerBuildTest
{
    /// <summary>
    ///     保存と再起動後の読み込みを確かめるセーブデータ。
    /// </summary>
    [Serializable]
    public sealed class ProbeSaveData : Content
    {
        /// <summary> 起動をまたいで照合する値。 </summary>
        public int Token;
    }
}

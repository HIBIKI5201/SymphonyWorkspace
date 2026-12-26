using UnityEngine.Scripting;

namespace PlayerBuildTest
{
    /// <summary>
    ///     生成コードでの注入を確かめるサービス。
    /// </summary>
    public sealed class GeneratedService
    {
        #region 外部向けAPI

        public GeneratedService(AutoRegisterTarget target, int retryCount = 3)
        {
            Target = target;
            RetryCount = retryCount;
        }

        /// <summary> 注入された依存。 </summary>
        public AutoRegisterTarget Target { get; }

        /// <summary> 登録が無いため既定値になる引数。 </summary>
        public int RetryCount { get; }

        #endregion
    }

    /// <summary>
    ///     privateな入れ子の型を持つ。Source Generatorが扱えないため、リフレクションで注入される。
    /// </summary>
    public static class ReflectionServiceOwner
    {
        #region 外部向けAPI

        /// <summary>
        ///     リフレクションの経路で生成し、結果を返す。
        /// </summary>
        /// <returns> 注入された依存と、既定値になる引数。 </returns>
        public static (AutoRegisterTarget Target, int RetryCount) Create()
        {
            ReflectionService service =
                SymphonyFramework.PartituraModule.Partitura.CreateInstance<ReflectionService>();
            return (service.Target, service.RetryCount);
        }

        #endregion

        #region 内部処理

        /// <summary>
        ///     リフレクションだけが呼ぶコンストラクタを、コードストリッピングから守る。
        /// </summary>
        [Preserve]
        private sealed class ReflectionService
        {
            [Preserve]
            public ReflectionService(AutoRegisterTarget target, int retryCount = 3)
            {
                Target = target;
                RetryCount = retryCount;
            }

            public AutoRegisterTarget Target { get; }

            public int RetryCount { get; }
        }

        #endregion
    }
}

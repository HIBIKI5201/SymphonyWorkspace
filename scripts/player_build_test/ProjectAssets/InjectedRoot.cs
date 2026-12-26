using SymphonyFramework.PartituraModule;

using UnityEngine;

namespace PlayerBuildTest
{
    /// <summary>
    ///     Attaccaでロードするシーンのルートに置き、自動注入の結果を保持する。
    /// </summary>
    public sealed class InjectedRoot : MonoBehaviour, IInjectable<AutoRegisterTarget>
    {
        #region 外部向けAPI

        /// <summary> 注入された依存。未注入の場合はnull。 </summary>
        public AutoRegisterTarget Injected { get; private set; }

        /// <summary>
        ///     依存を受け取る。
        /// </summary>
        /// <param name="target"> 登録済みの対象。 </param>
        public void Inject(AutoRegisterTarget target) => Injected = target;

        #endregion
    }
}

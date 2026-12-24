namespace SymphonyWorkspace.Samples
{
    /// <summary> <c>Samples~</c>の正本と、<c>Assets/</c>の作業用コピーの関係。 </summary>
    public enum SampleStateEnum
    {
        /// <summary> <c>Assets/</c>に無い。 </summary>
        NotImported,

        /// <summary> 内容が同じ。 </summary>
        InSync,

        /// <summary> <c>Assets/</c>側だけが変わった。書き戻せる。 </summary>
        EditedInAssets,

        /// <summary> 正本側だけが変わった。取り込み直せる。 </summary>
        ChangedInPackage,

        /// <summary> 両方が変わったか、最後に同期した内容が分からない。どちらかを捨てる判断が要る。 </summary>
        Conflicted,
    }
}

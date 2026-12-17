namespace QSP.Internal;

/// <summary>Stores a (K, R, Factors) tuple produced during the Gödel-relation sieving step.</summary>
internal sealed record GodelRelation<T>(T K, T R, int[] Factors);

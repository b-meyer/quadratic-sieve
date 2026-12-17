using System.Numerics;
using QSP.Internal;

namespace QSP;

/// <summary>Quadratic Sieve factorizer optimized for 64-bit unsigned integer semiprimes.</summary>
public sealed class UInt64Factorizer : IFactorizer<ulong>
{
    /// <summary>Returns (p, q) such that p * q == N.</summary>
    public (ulong p, ulong q) Factor(ulong N)
    {
        ulong P = 1, Q = N;
        var B = (int)(Math.Pow(Math.Pow(Math.E, Math.Sqrt(Math.Log(N) * Math.Log(Math.Log(N)))), Math.Sqrt(2) / 4) * 1.25);
        int M = B + 1, Nullity = M;
        var FactorBase = new ulong[B];
        var relations = new GodelRelation<ulong>[M];
        var Matrix = new int[B][];
        int[] Kern, Pivot = new int[M];

        int[] g, temp;
        int i, _i, j, _j, count;
        ulong r, _r, k, prime;
        BigInteger r_Test, k_Test;

        // Generate factor base
        for (prime = 2, i = 0; i < B; prime++)
        {
            bool isPrime = true;
            for (j = 0; j < i; j++)
            {
                if (prime % FactorBase[j] == 0)
                {
                    isPrime = false;
                    break;
                }
            }
            if (isPrime)
                FactorBase[i++] = prime;
        }

        // Generate Gödel relation table
        for (count = 0, k = (ulong)Math.Sqrt(N); k < N && count < M; k++)
        {
            g = new int[B];
            r = _r = k * k % N;
            for (i = 0; i < B; i++)
            {
                while (_r % FactorBase[i] == 0)
                {
                    g[i]++;
                    _r /= FactorBase[i];
                }
                if (_r == 1)
                {
                    relations[count++] = new GodelRelation<ulong>(k, r, g);
                    break;
                }
            }
        }

        // ModTranspose into binary matrix
        for (i = 0; i < B; i++)
        {
            Matrix[i] = new int[M];
            for (j = 0; j < M; j++)
                Matrix[i][j] = relations[j].Factors[i] % 2;
        }

        // RREF
        for (count = i = 0; i + count < Matrix[0].Length; i++)
        {
            if (Matrix[i][i + count] == 0)
            {
                for (j = i + 1; j < Matrix.Length; j++)
                {
                    if (Matrix[j][i + count] == 1)
                    {
                        temp = Matrix[i];
                        Matrix[i] = Matrix[j];
                        Matrix[j] = temp;
                        break;
                    }
                }
                if (Matrix[i][i + count] == 0)
                {
                    i--;
                    count++;
                    continue;
                }
            }
            for (j = 0; j < Matrix.Length; j++)
            {
                if (j != i && Matrix[j][i + count] == 1)
                {
                    for (_j = 0; _j < Matrix[j].Length; _j++)
                        Matrix[j][_j] ^= Matrix[i][_j];
                }
            }
        }

        // Nullity
        for (i = 0; i < B; i++)
        {
            for (j = 0; j < M; j++)
            {
                if (Matrix[i][j] == 1)
                {
                    Pivot[j] = 1;
                    Nullity--;
                    break;
                }
            }
        }

        // Extract factors from kernel vectors
        for (i = 1; i < 1 << Nullity; i++)
        {
            Kern = new int[M];
            _i = i;
            for (j = M - 1; j >= 0; j--)
            {
                if (Pivot[j] == 0)
                {
                    Kern[j] = _i & 1;
                    _i /= 2;
                }
            }
            for (count = 0, j = 0; j < M; j++)
            {
                if (Pivot[j] == 1)
                {
                    for (_j = 0; _j < M; _j++)
                    {
                        if (Pivot[_j] == 0)
                            Kern[j] ^= Matrix[count][_j] * Kern[_j];
                    }
                    count++;
                }
            }
            k_Test = r_Test = 1;
            for (j = 0; j < M; j++)
            {
                if (Kern[j] == 1)
                {
                    k_Test *= relations[j].K;
                    r_Test *= relations[j].R;
                }
            }
            r_Test = BigIntegerMath.Sqrt(r_Test);
            P = (ulong)BigInteger.GreatestCommonDivisor(BigInteger.Abs(k_Test - r_Test), N);
            Q = (ulong)BigInteger.GreatestCommonDivisor(k_Test + r_Test, N);
            if (P != 1 && P != N)
            {
                Q = N / P;
                break;
            }
            else if (Q != 1 && Q != N)
            {
                P = N / Q;
                break;
            }
        }

        return (P, Q);
    }
}

// QSP — Quadratic Sieve (Spec v3: SIQS + 1LP + Phase 3 byte sieve) in pure Go (standard library only).
// Port of langs/python/qsp. CLI: core/spec/cli.md.
package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"math/big"
	"os"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

// ---------------------------------------------------------------------------
// Integer helpers
// ---------------------------------------------------------------------------

var big0, big1, big2 = big.NewInt(0), big.NewInt(1), big.NewInt(2)

func bitLength(n *big.Int) int { return n.BitLen() }

func isqrt(n *big.Int) *big.Int { return new(big.Int).Sqrt(n) }

var mrBases = []int64{2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41}

func isProbablePrime(n *big.Int) bool {
	if n.Cmp(big2) < 0 {
		return false
	}
	for _, p := range mrBases {
		bp := big.NewInt(p)
		if new(big.Int).Mod(n, bp).Sign() == 0 {
			return n.Cmp(bp) == 0
		}
	}
	d := new(big.Int).Sub(n, big1)
	s := 0
	for d.Bit(0) == 0 {
		d.Rsh(d, 1)
		s++
	}
	nm1 := new(big.Int).Sub(n, big1)
	for _, a := range mrBases {
		x := new(big.Int).Exp(big.NewInt(a), d, n)
		if x.Cmp(big1) == 0 || x.Cmp(nm1) == 0 {
			continue
		}
		composite := true
		for i := 0; i < s-1; i++ {
			x.Mul(x, x)
			x.Mod(x, n)
			if x.Cmp(nm1) == 0 {
				composite = false
				break
			}
		}
		if composite {
			return false
		}
	}
	return true
}

func primesUpto(limit int) []int {
	if limit < 2 {
		return nil
	}
	flags := make([]bool, limit+1)
	for i := range flags {
		flags[i] = true
	}
	flags[0], flags[1] = false, false
	for i := 2; i*i <= limit; i++ {
		if flags[i] {
			for j := i * i; j <= limit; j += i {
				flags[j] = false
			}
		}
	}
	var out []int
	for i := 2; i <= limit; i++ {
		if flags[i] {
			out = append(out, i)
		}
	}
	return out
}

var smallPrimes = primesUpto(99)

func smallestSmallFactor(n *big.Int) (int, bool) {
	for _, p := range smallPrimes {
		if big.NewInt(int64(p)).Cmp(n) >= 0 {
			return 0, false
		}
		if new(big.Int).Mod(n, big.NewInt(int64(p))).Sign() == 0 {
			return p, true
		}
	}
	return 0, false
}

// sqrtModPrime: Tonelli-Shanks for odd prime p; ok=false if non-residue.
func sqrtModPrime(a *big.Int, p int) (int, bool) {
	P := big.NewInt(int64(p))
	am := new(big.Int).Mod(a, P)
	if am.Sign() == 0 {
		return 0, true
	}
	pm1h := new(big.Int).Rsh(new(big.Int).Sub(P, big1), 1)
	if new(big.Int).Exp(am, pm1h, P).Cmp(big1) != 0 {
		return 0, false
	}
	if p%4 == 3 {
		e := new(big.Int).Rsh(new(big.Int).Add(P, big1), 2)
		return int(new(big.Int).Exp(am, e, P).Int64()), true
	}
	q := new(big.Int).Sub(P, big1)
	s := 0
	for q.Bit(0) == 0 {
		q.Rsh(q, 1)
		s++
	}
	pm1 := new(big.Int).Sub(P, big1)
	z := big.NewInt(2)
	for new(big.Int).Exp(z, pm1h, P).Cmp(pm1) != 0 {
		z.Add(z, big1)
	}
	m := s
	c := new(big.Int).Exp(z, q, P)
	t := new(big.Int).Exp(am, q, P)
	r := new(big.Int).Exp(am, new(big.Int).Rsh(new(big.Int).Add(q, big1), 1), P)
	for t.Cmp(big1) != 0 {
		i := 0
		t2 := new(big.Int).Set(t)
		for t2.Cmp(big1) != 0 {
			t2.Mul(t2, t2)
			t2.Mod(t2, P)
			i++
		}
		b := new(big.Int).Exp(c, new(big.Int).Lsh(big1, uint(m-i-1)), P)
		m = i
		c.Mul(b, b)
		c.Mod(c, P)
		t.Mul(t, c)
		t.Mod(t, P)
		r.Mul(r, b)
		r.Mod(r, P)
	}
	return int(r.Int64()), true
}

func lnBig(n *big.Int) float64 {
	bits := n.BitLen()
	if bits <= 1020 {
		f, _ := new(big.Float).SetInt(n).Float64()
		return math.Log(f)
	}
	shift := bits - 64
	top := new(big.Int).Rsh(n, uint(shift))
	f, _ := new(big.Float).SetInt(top).Float64()
	return math.Log(f) + float64(shift)*math.Ln2
}

func roundHalfEven(x float64) int {
	f := math.Floor(x)
	diff := x - f
	if diff > 0.5 {
		return int(f) + 1
	}
	if diff < 0.5 {
		return int(f)
	}
	fi := int(f)
	if fi%2 == 0 {
		return fi
	}
	return fi + 1
}

// bisectLeft over primes compared with big target, range [lo, hi).
func bisectLeft(a []int, x *big.Int, lo, hi int) int {
	for lo < hi {
		mid := (lo + hi) >> 1
		if big.NewInt(int64(a[mid])).Cmp(x) < 0 {
			lo = mid + 1
		} else {
			hi = mid
		}
	}
	return lo
}

func bisectRight(a []int, x int) int {
	lo, hi := 0, len(a)
	for lo < hi {
		mid := (lo + hi) >> 1
		if x < a[mid] {
			hi = mid
		} else {
			lo = mid + 1
		}
	}
	return lo
}

// combinations yields k-combinations of items in itertools.combinations order.
func combinations(items []int, k int, yield func([]int) bool) {
	n := len(items)
	if k == 0 {
		yield([]int{})
		return
	}
	if k > n {
		return
	}
	idx := make([]int, k)
	for i := range idx {
		idx[i] = i
	}
	for {
		out := make([]int, k)
		for j, i := range idx {
			out[j] = items[i]
		}
		if !yield(out) {
			return
		}
		i := k - 1
		for i >= 0 && idx[i] == n-k+i {
			i--
		}
		if i < 0 {
			return
		}
		idx[i]++
		for j := i + 1; j < k; j++ {
			idx[j] = idx[j-1] + 1
		}
	}
}

func contains(a []int, v int) bool {
	for _, x := range a {
		if x == v {
			return true
		}
	}
	return false
}

// ---------------------------------------------------------------------------
// Profiling
// ---------------------------------------------------------------------------

var stages = []string{"guards", "factor_base", "sieve", "gf2", "extract"}

type Profile struct {
	ns                                                         map[string]int64
	B, fbSize, relations, depsTried, partials, combined, polys int
}

func newProfile() *Profile {
	p := &Profile{ns: map[string]int64{}}
	p.beginAttempt(0)
	return p
}

func (p *Profile) add(stage string, t0 time.Time) {
	p.ns[stage] += time.Since(t0).Nanoseconds()
}

func (p *Profile) beginAttempt(bound int) {
	p.B, p.fbSize, p.relations, p.depsTried, p.partials, p.combined, p.polys = bound, 0, 0, 0, 0, 0, 0
}

func roundTo(v float64, digits int) float64 {
	f := math.Pow(10, float64(digits))
	return math.Round(v*f) / f
}

// ---------------------------------------------------------------------------
// SIQS + 1LP engine
// ---------------------------------------------------------------------------

const (
	minBound          = 30
	maxBoundDoublings = 10
	extraSlackBits    = 4.0
	slackFactor       = 1.1
	logScale          = 2
	logScaleFallback  = 115
	sieveSkipMax      = 29
	sieveSkipMinBound = 500
	lpMultiplier      = 30
	lpSlackFactor     = 0
	aMinPrime         = 31
	aIdealPrime       = 2000
	aMaxFactors       = 12
	maxCombinationWt  = 3
	maxCombosPerDep   = 256
)

type factorFound struct{ d *big.Int }

var errFailed = errors.New("failed")

type relation struct {
	k        *big.Int
	exps     []int
	cofactor *big.Int
}

func primeBound(n *big.Int) int {
	lnN := lnBig(n)
	b := int(math.Ceil(math.Exp(0.5 * math.Sqrt(lnN*math.Log(lnN)))))
	if b < minBound {
		return minBound
	}
	return b
}

func sieveHalfWidth(n *big.Int) int {
	bits := n.BitLen()
	switch {
	case bits <= 40:
		return 2048
	case bits <= 64:
		return 4096
	case bits <= 96:
		return 8192
	case bits <= 120:
		return 16384
	case bits <= 145:
		return 32768
	}
	return 65536
}

func powFits(base *big.Int, n int, value *big.Int) int {
	// returns sign of base^n - value
	return new(big.Int).Exp(base, big.NewInt(int64(n)), nil).Cmp(value)
}

func intNthRoot(value *big.Int, n int) *big.Int {
	if value.Cmp(big1) <= 0 || n <= 1 {
		return new(big.Int).Set(value)
	}
	lo := big.NewInt(1)
	hi := new(big.Int).Lsh(big1, uint((value.BitLen()+n-1)/n))
	bn := big.NewInt(int64(n))
	for lo.Cmp(hi) < 0 {
		mid := new(big.Int).Add(lo, hi)
		mid.Add(mid, big1)
		mid.Rsh(mid, 1)
		if new(big.Int).Exp(mid, bn, nil).Cmp(value) <= 0 {
			lo.Set(mid)
		} else {
			hi.Sub(mid, big1)
		}
	}
	return lo
}

func chooseS(primes []int, aTarget *big.Int) (int, int, int) {
	hiIdx := len(primes) - 1
	if hiIdx < 2 || aTarget.Cmp(big.NewInt(int64(primes[1])*int64(primes[2]))) < 0 {
		return 0, 1, hiIdx
	}
	loIdx := bisectLeft(primes, big.NewInt(aMinPrime), 1, len(primes))
	if hiIdx-loIdx+1 < 2 {
		loIdx = 1
	}
	maxS := aMaxFactors
	if hiIdx-loIdx+1 < maxS {
		maxS = hiIdx - loIdx + 1
	}
	qCap := aIdealPrime
	if primes[loIdx] > qCap {
		qCap = primes[loIdx]
	}
	if primes[hiIdx] < qCap {
		qCap = primes[hiIdx]
	}
	s := 2
	for s < maxS && powFits(big.NewInt(int64(qCap)), s, aTarget) < 0 {
		s++
	}
	for s > 2 && powFits(big.NewInt(int64(primes[loIdx])), s, aTarget) > 0 {
		s--
	}
	return s, loIdx, hiIdx
}

func nearestIndex(primes []int, target *big.Int, loIdx, hiIdx int) int {
	pos := bisectLeft(primes, target, loIdx, hiIdx+1)
	if pos <= loIdx {
		return loIdx
	}
	if pos > hiIdx {
		return hiIdx
	}
	dl := new(big.Int).Sub(target, big.NewInt(int64(primes[pos-1])))
	dr := new(big.Int).Sub(big.NewInt(int64(primes[pos])), target)
	if dl.Cmp(dr) <= 0 {
		return pos - 1
	}
	return pos
}

// iterATuples calls yield for each deterministic A-tuple in order; stops early when yield returns false.
func iterATuples(primes []int, aTarget *big.Int, s, loIdx, hiIdx int, yield func([]int) bool) {
	qIdeal := intNthRoot(aTarget, s)
	mid := nearestIndex(primes, qIdeal, loIdx, hiIdx)
	pool := []int{mid}
	for step := 1; mid+step <= hiIdx || mid-step >= loIdx; step++ {
		if mid+step <= hiIdx {
			pool = append(pool, mid+step)
		}
		if mid-step >= loIdx {
			pool = append(pool, mid-step)
		}
	}
	seen := map[string]bool{}
	stopped := false
	prefixLen := s - 1
	for maxPos := prefixLen - 1; maxPos < len(pool); maxPos++ {
		anchor := pool[maxPos]
		combinations(pool[:maxPos], prefixLen-1, func(head []int) bool {
			prefix := append(append([]int{}, head...), anchor)
			prod := big.NewInt(1)
			for _, idx := range prefix {
				prod.Mul(prod, big.NewInt(int64(primes[idx])))
			}
			qLast := new(big.Int).Div(aTarget, prod)
			if qLast.Cmp(big1) < 0 {
				qLast = big.NewInt(1)
			}
			near := nearestIndex(primes, qLast, loIdx, hiIdx)
			lastIdx := -1
			if !contains(prefix, near) {
				lastIdx = near
			} else {
				for d := 1; near+d <= hiIdx || near-d >= loIdx; d++ {
					if near+d <= hiIdx && !contains(prefix, near+d) {
						lastIdx = near + d
						break
					}
					if near-d >= loIdx && !contains(prefix, near-d) {
						lastIdx = near - d
						break
					}
				}
			}
			if lastIdx < 0 {
				return true
			}
			cand := append(append([]int{}, prefix...), lastIdx)
			sort.Ints(cand)
			parts := make([]string, len(cand))
			for i, v := range cand {
				parts[i] = strconv.Itoa(v)
			}
			key := strings.Join(parts, ",")
			if !seen[key] {
				seen[key] = true
				if !yield(cand) {
					stopped = true
					return false
				}
			}
			return true
		})
		if stopped {
			return
		}
	}
}

func buildFactorBase(n *big.Int, bound int) ([]int, []int, *factorFound) {
	var primes, roots []int
	for _, p := range primesUpto(bound) {
		if new(big.Int).Mod(n, big.NewInt(int64(p))).Sign() == 0 {
			return nil, nil, &factorFound{big.NewInt(int64(p))}
		}
		if p == 2 {
			primes = append(primes, 2)
			roots = append(roots, 1)
			continue
		}
		if r, ok := sqrtModPrime(n, p); ok {
			primes = append(primes, p)
			roots = append(roots, r)
		}
	}
	return primes, roots, nil
}

func logScaleFor(l int) int {
	if l < logScaleFallback {
		return logScale
	}
	return 1
}

func scaledLogs(primes []int, scale int) []int {
	out := make([]int, len(primes))
	for i, p := range primes {
		out[i] = roundHalfEven(math.Log2(float64(p)) * float64(scale))
	}
	return out
}

func sieveStartIndex(primes []int, bound, s int) int {
	if s == 0 || bound < sieveSkipMinBound {
		return 0
	}
	return bisectRight(primes, sieveSkipMax)
}

func lpBound(bound int) *big.Int {
	if lpMultiplier <= 0 {
		return big.NewInt(0)
	}
	b2 := big.NewInt(int64(bound) * int64(bound))
	mb := big.NewInt(int64(lpMultiplier) * int64(bound))
	if b2.Cmp(mb) < 0 {
		return b2
	}
	return mb
}

func lpSlackUnits(bound, scale int) int {
	limit := lpBound(bound)
	if limit.Sign() == 0 {
		return 0
	}
	q := new(big.Int).Div(limit, big.NewInt(int64(bound)))
	return lpSlackFactor * q.BitLen() * scale / 100
}

func sievePoly(length int, primes, logs, soln1, soln2 []int, threshold, startK int) []int {
	return sievePolyFast(length, primes, logs, soln1, soln2, threshold, startK)
}

func qspNumThreads() int {
	if v := strings.TrimSpace(os.Getenv("QSP_THREADS")); v != "" {
		if n, err := strconv.Atoi(v); err == nil && n >= 1 {
			if n > 64 {
				return 64
			}
			return n
		}
	}
	return 1
}

type mtCandidate struct {
	lhs  *big.Int
	exps []int
	cof  *big.Int
}

func factorWithCofactor(q *big.Int, primes []int, primorial, limit *big.Int) ([]int, *big.Int, bool) {
	g := new(big.Int).GCD(nil, nil, q, primorial)
	rest := new(big.Int).Set(q)
	for g.Cmp(big1) > 0 {
		rest.Div(rest, g)
		g.GCD(nil, nil, rest, g)
	}
	if rest.Cmp(big1) != 0 && rest.Cmp(limit) > 0 {
		return nil, nil, false
	}
	left := new(big.Int).Div(q, rest)
	exps := make([]int, len(primes))
	rem := new(big.Int)
	for i, p := range primes {
		bp := big.NewInt(int64(p))
		for {
			quo, r := new(big.Int).DivMod(left, bp, rem)
			if r.Sign() != 0 {
				break
			}
			exps[i]++
			left = quo
		}
		if left.Cmp(big1) == 0 {
			break
		}
	}
	return exps, rest, true
}

func parity(exps []int) *big.Int {
	mask := new(big.Int)
	for i, e := range exps {
		if e&1 == 1 {
			mask.SetBit(mask, i, 1)
		}
	}
	return mask
}

func squarePair(n *big.Int, primes []int, relations []*relation, dependency *big.Int) (*big.Int, *big.Int) {
	x := big.NewInt(1)
	y := big.NewInt(1)
	totals := make([]int, len(primes)+1)
	rest := new(big.Int).Set(dependency)
	for j := 0; rest.Sign() != 0; j++ {
		if rest.Bit(0) == 1 {
			rel := relations[j]
			x.Mul(x, rel.k)
			x.Mod(x, n)
			y.Mul(y, rel.cofactor)
			y.Mod(y, n)
			for i, e := range rel.exps {
				totals[i] += e
			}
		}
		rest.Rsh(rest, 1)
	}
	for k, p := range primes {
		t := totals[k+1]
		if t != 0 {
			pw := new(big.Int).Exp(big.NewInt(int64(p)), big.NewInt(int64(t>>1)), n)
			y.Mul(y, pw)
			y.Mod(y, n)
		}
	}
	return x, y
}

func split(n, x, y *big.Int) *big.Int {
	d1 := new(big.Int).GCD(nil, nil, new(big.Int).Abs(new(big.Int).Sub(x, y)), n)
	d2 := new(big.Int).GCD(nil, nil, new(big.Int).Add(x, y), n)
	for _, d := range []*big.Int{d1, d2} {
		if d.Cmp(big1) != 0 && d.Cmp(n) != 0 {
			return d
		}
	}
	return nil
}

type basis struct {
	rows  map[int][2]*big.Int
	count int
}

func newBasis() *basis { return &basis{rows: map[int][2]*big.Int{}} }

func (b *basis) add(parityMask *big.Int) *big.Int {
	history := new(big.Int).Lsh(big1, uint(b.count))
	b.count++
	parity := new(big.Int).Set(parityMask)
	for parity.Sign() != 0 {
		pivot := parity.BitLen() - 1
		row, ok := b.rows[pivot]
		if !ok {
			b.rows[pivot] = [2]*big.Int{new(big.Int).Set(parity), history}
			return nil
		}
		parity.Xor(parity, row[0])
		history.Xor(history, row[1])
	}
	return history
}

func modInvPrime(a *big.Int, p int) *big.Int {
	P := big.NewInt(int64(p))
	return new(big.Int).Exp(new(big.Int).Mod(a, P), big.NewInt(int64(p-2)), P)
}

func modPos(a *big.Int, m *big.Int) *big.Int { return new(big.Int).Mod(a, m) }

func initAPolynomial(m int, primes, roots []int, aIndices []int) (*big.Int, *big.Int, []*big.Int, []int, []int, [][]int) {
	s := len(aIndices)
	a := big.NewInt(1)
	for _, idx := range aIndices {
		a.Mul(a, big.NewInt(int64(primes[idx])))
	}
	var bList []*big.Int
	for _, idx := range aIndices {
		q := primes[idx]
		al := new(big.Int).Div(a, big.NewInt(int64(q)))
		gamma := new(big.Int).Mul(big.NewInt(int64(roots[idx])), modInvPrime(al, q))
		gamma.Mod(gamma, big.NewInt(int64(q)))
		if gamma.Cmp(big.NewInt(int64(q/2))) > 0 {
			gamma.Sub(big.NewInt(int64(q)), gamma)
		}
		bList = append(bList, new(big.Int).Mul(al, gamma))
	}
	b := new(big.Int)
	for _, v := range bList {
		b.Add(b, v)
	}
	aSet := map[int]bool{}
	for _, idx := range aIndices {
		aSet[idx] = true
	}
	np := len(primes)
	soln1 := make([]int, np)
	soln2 := make([]int, np)
	for k := range soln1 {
		soln1[k], soln2[k] = -1, -1
	}
	bAinv := make([][]int, s)
	for l := range bAinv {
		bAinv[l] = make([]int, np)
	}
	M := big.NewInt(int64(m))
	for k, p := range primes {
		if aSet[k] {
			continue
		}
		if p == 2 {
			v := new(big.Int).Sub(big1, b)
			v.Add(v, M)
			soln1[k] = int(v.Bit(0))
			soln2[k] = soln1[k]
			continue
		}
		P := big.NewInt(int64(p))
		aInv := modInvPrime(a, p)
		tp := big.NewInt(int64(roots[k]))
		bMod := modPos(b, P)
		v1 := new(big.Int).Sub(tp, bMod)
		v1.Mul(v1, aInv)
		v1.Add(v1, M)
		soln1[k] = int(modPos(v1, P).Int64())
		v2 := new(big.Int).Neg(tp)
		v2.Sub(v2, bMod)
		v2.Mul(v2, aInv)
		v2.Add(v2, M)
		soln2[k] = int(modPos(v2, P).Int64())
		for l := 1; l < s; l++ {
			v := new(big.Int).Mul(big2, modPos(bList[l], P))
			v.Mul(v, aInv)
			v.Mod(v, P)
			bAinv[l][k] = int(v.Int64())
		}
	}
	return a, b, bList, soln1, soln2, bAinv
}

type attemptState struct {
	n      *big.Int
	primes []int
	prof   *Profile
}

func (st *attemptState) processPolyHits(a, b, c *big.Int, m int, aIndices, hits []int, primorial, limit *big.Int,
	hubs map[string]*relation, seen map[string]bool, relations *[]*relation, bs *basis, deps *[]*big.Int) *big.Int {
	n := st.n
	primes := st.primes
	prof := st.prof
	M := big.NewInt(int64(m))
	for _, i := range hits {
		t0 := time.Now()
		x := new(big.Int).Sub(big.NewInt(int64(i)), M)
		qVal := new(big.Int).Mul(a, x)
		qVal.Add(qVal, new(big.Int).Mul(big2, b))
		qVal.Mul(qVal, x)
		qVal.Add(qVal, c)
		if qVal.Sign() == 0 {
			prof.add("sieve", t0)
			continue
		}
		signBit := 0
		qAbs := new(big.Int).Set(qVal)
		if qVal.Sign() < 0 {
			signBit = 1
			qAbs.Neg(qVal)
		}
		primeExps, cof, ok := factorWithCofactor(qAbs, primes, primorial, limit)
		if !ok {
			prof.add("sieve", t0)
			continue
		}
		exps := make([]int, 0, len(primeExps)+1)
		exps = append(exps, signBit)
		exps = append(exps, primeExps...)
		for _, idx := range aIndices {
			exps[idx+1]++
		}
		lhs := new(big.Int).Mul(a, x)
		lhs.Add(lhs, b)
		lhs.Mod(lhs, n)
		compl := new(big.Int).Sub(n, lhs)
		canon := lhs
		if lhs.Cmp(compl) > 0 {
			canon = compl
		}
		ckey := canon.String()
		if seen[ckey] {
			prof.add("sieve", t0)
			continue
		}
		seen[ckey] = true
		var rel *relation
		if cof.Cmp(big1) == 0 {
			rel = &relation{k: new(big.Int).Set(lhs), exps: exps, cofactor: big.NewInt(1)}
		} else {
			prof.partials++
			key := cof.String()
			hub, has := hubs[key]
			if !has {
				hubs[key] = &relation{k: new(big.Int).Set(lhs), exps: exps, cofactor: new(big.Int).Set(cof)}
				prof.add("sieve", t0)
				continue
			}
			merged := make([]int, len(exps))
			for j := range exps {
				merged[j] = hub.exps[j] + exps[j]
			}
			kk := new(big.Int).Mul(hub.k, lhs)
			kk.Mod(kk, n)
			rel = &relation{k: kk, exps: merged, cofactor: new(big.Int).Set(cof)}
			exps = merged
			prof.combined++
		}
		*relations = append(*relations, rel)
		par := parity(exps)
		prof.relations = len(*relations)
		prof.add("sieve", t0)
		t0 = time.Now()
		dep := bs.add(par)
		prof.add("gf2", t0)
		if dep == nil {
			continue
		}
		t0 = time.Now()
		d := st.testDependency(relations, dep, deps)
		prof.add("extract", t0)
		if d != nil {
			return d
		}
	}
	return nil
}

func (st *attemptState) mergeMtCandidates(cands []mtCandidate, hubs map[string]*relation,
	seen map[string]bool, relations *[]*relation, bs *basis, deps *[]*big.Int) *big.Int {
	n := st.n
	prof := st.prof
	for _, cand := range cands {
		t0 := time.Now()
		compl := new(big.Int).Sub(n, cand.lhs)
		canon := cand.lhs
		if cand.lhs.Cmp(compl) > 0 {
			canon = compl
		}
		ckey := canon.String()
		if seen[ckey] {
			prof.add("sieve", t0)
			continue
		}
		seen[ckey] = true
		var rel *relation
		exps := cand.exps
		if cand.cof.Cmp(big1) == 0 {
			rel = &relation{k: cand.lhs, exps: exps, cofactor: big.NewInt(1)}
		} else {
			prof.partials++
			key := cand.cof.String()
			hub, has := hubs[key]
			if !has {
				hubs[key] = &relation{k: cand.lhs, exps: exps, cofactor: cand.cof}
				prof.add("sieve", t0)
				continue
			}
			merged := make([]int, len(exps))
			for j := range exps {
				merged[j] = hub.exps[j] + exps[j]
			}
			kk := new(big.Int).Mul(hub.k, cand.lhs)
			kk.Mod(kk, n)
			rel = &relation{k: kk, exps: merged, cofactor: cand.cof}
			exps = merged
			prof.combined++
		}
		*relations = append(*relations, rel)
		par := parity(exps)
		prof.relations = len(*relations)
		prof.add("sieve", t0)
		t0 = time.Now()
		dep := bs.add(par)
		prof.add("gf2", t0)
		if dep == nil {
			continue
		}
		t0 = time.Now()
		d := st.testDependency(relations, dep, deps)
		prof.add("extract", t0)
		if d != nil {
			return d
		}
	}
	return nil
}

func rangeInts(n int) []int {
	out := make([]int, n)
	for i := range out {
		out[i] = i
	}
	return out
}

func (st *attemptState) testDependency(relations *[]*relation, dep *big.Int, earlier *[]*big.Int) *big.Int {
	candidates := []*big.Int{dep}
	for weight := 1; weight < maxCombinationWt; weight++ {
		taken := 0
		combinations(rangeInts(len(*earlier)), weight, func(combo []int) bool {
			v := new(big.Int).Set(dep)
			for _, idx := range combo {
				v.Xor(v, (*earlier)[idx])
			}
			candidates = append(candidates, v)
			taken++
			return taken < maxCombosPerDep
		})
	}
	*earlier = append(*earlier, dep)
	for _, v := range candidates {
		st.prof.depsTried++
		x, y := squarePair(st.n, st.primes, *relations, v)
		if d := split(st.n, x, y); d != nil {
			return d
		}
	}
	return nil
}

func attempt(n *big.Int, bound int, prof *Profile) (*big.Int, *factorFound) {
	prof.beginAttempt(bound)
	m := sieveHalfWidth(n)
	length := 2*m + 1
	qRef := new(big.Int).Mul(isqrt(new(big.Int).Rsh(n, 1)), big.NewInt(int64(m)))
	if qRef.Cmp(big1) < 0 {
		qRef = big.NewInt(1)
	}
	log2QRef := qRef.BitLen() - 1
	scale := logScaleFor(log2QRef)

	t0 := time.Now()
	primes, roots, ff := buildFactorBase(n, bound)
	if ff != nil {
		prof.add("factor_base", t0)
		return nil, ff
	}
	if len(primes) == 0 {
		prof.add("factor_base", t0)
		return nil, nil
	}
	logs := scaledLogs(primes, scale)
	primorial := big.NewInt(1)
	for _, p := range primes {
		primorial.Mul(primorial, big.NewInt(int64(p)))
	}
	prof.add("factor_base", t0)
	fbSize := len(primes) + 1
	prof.fbSize = fbSize

	slack := extraSlackBits + slackFactor*math.Log2(float64(bound))
	extraUnits := lpSlackUnits(bound, scale)
	threshold := int(math.Ceil((float64(log2QRef)-slack)*float64(scale))) - extraUnits

	budget := (1 << 16) * (fbSize + 16)
	limit := lpBound(bound)
	bs := newBasis()
	var relations []*relation
	var deps []*big.Int
	hubs := map[string]*relation{}
	seen := map[string]bool{}
	st := &attemptState{n: n, primes: primes, prof: prof}

	aTarget := new(big.Int).Div(isqrt(new(big.Int).Mul(big2, n)), big.NewInt(int64(m)))
	s, loIdx, hiIdx := chooseS(primes, aTarget)

	if s == 0 {
		b := isqrt(n)
		c := new(big.Int).Sub(new(big.Int).Mul(b, b), n)
		M := big.NewInt(int64(m))
		soln1 := make([]int, len(primes))
		soln2 := make([]int, len(primes))
		for k, p := range primes {
			if p > 2 {
				P := big.NewInt(int64(p))
				v := new(big.Int).Sub(big.NewInt(int64(roots[k])), b)
				v.Add(v, M)
				soln1[k] = int(modPos(v, P).Int64())
				w := new(big.Int).Neg(big.NewInt(int64(roots[k])))
				w.Sub(w, b)
				w.Add(w, M)
				soln2[k] = int(modPos(w, P).Int64())
			} else {
				v := new(big.Int).Sub(big1, b)
				v.Add(v, M)
				soln1[k] = int(v.Bit(0))
				soln2[k] = soln1[k]
			}
		}
		t0 = time.Now()
		hits := sievePoly(length, primes, logs, soln1, soln2, threshold, 0)
		prof.polys++
		prof.add("sieve", t0)
		return st.processPolyHits(big1, b, c, m, nil, hits, primorial, limit, hubs, seen, &relations, bs, &deps), nil
	}

	startK := sieveStartIndex(primes, bound, s)
	updStart := startK
	if updStart < 1 {
		updStart = 1
	}
	candidatesSieved := 0
	numB := 1 << (s - 1)
	np := len(primes)

	nthreads := qspNumThreads()
	var dFound *big.Int
	iterATuples(primes, aTarget, s, loIdx, hiIdx, func(aIndices []int) bool {
		if candidatesSieved >= budget {
			return false
		}
		t0 = time.Now()
		a, b, bList, soln1, soln2, bAinv := initAPolynomial(m, primes, roots, aIndices)
		prof.add("sieve", t0)

		remPolys := (budget - candidatesSieved + length - 1) / length
		batchPolys := numB
		if remPolys < batchPolys {
			batchPolys = remPolys
		}
		if nthreads > 1 && batchPolys >= 2 {
			t0 = time.Now()
			active := nthreads
			if batchPolys < active {
				active = batchPolys
			}
			twoBList := make([]*big.Int, s)
			for l := 0; l < s; l++ {
				twoBList[l] = new(big.Int).Mul(big2, bList[l])
			}
			allCands := make([][]mtCandidate, batchPolys)
			baseChunk := batchPolys / active
			extra := batchPolys % active
			var wg sync.WaitGroup
			wg.Add(active)
			for worker := 0; worker < active; worker++ {
				w := worker
				startPoly := w*baseChunk + min(w, extra)
				cnt := baseChunk
				if w < extra {
					cnt++
				}
				endPoly := startPoly + cnt
				go func() {
					defer wg.Done()
					wSoln1 := make([]int, np)
					wSoln2 := make([]int, np)
					copy(wSoln1, soln1)
					copy(wSoln2, soln2)
					wB := new(big.Int).Set(b)

					g := startPoly ^ (startPoly >> 1)
					for l := 1; l < s; l++ {
						if (g>>(l-1))&1 != 0 {
							wB.Sub(wB, twoBList[l])
							deltaRow := bAinv[l]
							for k := updStart; k < np; k++ {
								r1 := wSoln1[k]
								if r1 < 0 {
									continue
								}
								p := primes[k]
								d := deltaRow[k]
								r1 += d
								if r1 >= p {
									r1 -= p
								}
								wSoln1[k] = r1
								r2 := wSoln2[k] + d
								if r2 >= p {
									r2 -= p
								}
								wSoln2[k] = r2
							}
						}
					}

					M := big.NewInt(int64(m))
					for polyIdx := startPoly; polyIdx < endPoly; polyIdx++ {
						if polyIdx > startPoly {
							low := polyIdx & -polyIdx
							nu := 0
							for 1<<nu != low {
								nu++
							}
							nu++
							deltaRow := bAinv[nu]
							if (polyIdx>>nu)&1 == 0 {
								wB = new(big.Int).Sub(wB, twoBList[nu])
								for k := updStart; k < np; k++ {
									r1 := wSoln1[k]
									if r1 < 0 {
										continue
									}
									p := primes[k]
									d := deltaRow[k]
									r1 += d
									if r1 >= p {
										r1 -= p
									}
									wSoln1[k] = r1
									r2 := wSoln2[k] + d
									if r2 >= p {
										r2 -= p
									}
									wSoln2[k] = r2
								}
							} else {
								wB = new(big.Int).Add(wB, twoBList[nu])
								for k := updStart; k < np; k++ {
									r1 := wSoln1[k]
									if r1 < 0 {
										continue
									}
									p := primes[k]
									d := deltaRow[k]
									r1 -= d
									if r1 < 0 {
										r1 += p
									}
									wSoln1[k] = r1
									r2 := wSoln2[k] - d
									if r2 < 0 {
										r2 += p
									}
									wSoln2[k] = r2
								}
							}
						}

						c := new(big.Int).Mul(wB, wB)
						c.Sub(c, n)
						c.Div(c, a)
						hits := sievePoly(length, primes, logs, wSoln1, wSoln2, threshold, startK)
						twoB := new(big.Int).Mul(big2, wB)
						var cands []mtCandidate
						for _, idx := range hits {
							x := new(big.Int).Sub(big.NewInt(int64(idx)), M)
							qVal := new(big.Int).Mul(a, x)
							qVal.Add(qVal, twoB)
							qVal.Mul(qVal, x)
							qVal.Add(qVal, c)
							if qVal.Sign() == 0 {
								continue
							}
							signBit := 0
							qAbs := new(big.Int).Set(qVal)
							if qVal.Sign() < 0 {
								signBit = 1
								qAbs.Neg(qVal)
							}
							primeExps, cof, ok := factorWithCofactor(qAbs, primes, primorial, limit)
							if !ok {
								continue
							}
							exps := make([]int, 0, len(primeExps)+1)
							exps = append(exps, signBit)
							exps = append(exps, primeExps...)
							for _, aIdx := range aIndices {
								exps[aIdx+1]++
							}
							lhs := new(big.Int).Mul(a, x)
							lhs.Add(lhs, wB)
							lhs.Mod(lhs, n)
							cands = append(cands, mtCandidate{lhs: lhs, exps: exps, cof: cof})
						}
						allCands[polyIdx] = cands
					}
				}()
			}
			wg.Wait()
			prof.polys += batchPolys
			candidatesSieved += batchPolys * length
			prof.add("sieve", t0)

			for pIdx := 0; pIdx < batchPolys; pIdx++ {
				if d := st.mergeMtCandidates(allCands[pIdx], hubs, seen, &relations, bs, &deps); d != nil {
					dFound = d
					return false
				}
			}
			return true
		}

		for polyIdx := 0; polyIdx < numB; polyIdx++ {
			if candidatesSieved >= budget {
				break
			}
			if polyIdx > 0 {
				t0 = time.Now()
				low := polyIdx & -polyIdx
				nu := 0
				for 1<<nu != low {
					nu++
				}
				nu++
				deltaRow := bAinv[nu]
				if (polyIdx>>nu)&1 == 0 {
					b = new(big.Int).Sub(b, new(big.Int).Mul(big2, bList[nu]))
					for k := updStart; k < np; k++ {
						r1 := soln1[k]
						if r1 < 0 {
							continue
						}
						p := primes[k]
						d := deltaRow[k]
						r1 += d
						if r1 >= p {
							r1 -= p
						}
						soln1[k] = r1
						r2 := soln2[k] + d
						if r2 >= p {
							r2 -= p
						}
						soln2[k] = r2
					}
				} else {
					b = new(big.Int).Add(b, new(big.Int).Mul(big2, bList[nu]))
					for k := updStart; k < np; k++ {
						r1 := soln1[k]
						if r1 < 0 {
							continue
						}
						p := primes[k]
						d := deltaRow[k]
						r1 -= d
						if r1 < 0 {
							r1 += p
						}
						soln1[k] = r1
						r2 := soln2[k] - d
						if r2 < 0 {
							r2 += p
						}
						soln2[k] = r2
					}
				}
				prof.add("sieve", t0)
			}

			c := new(big.Int).Mul(b, b)
			c.Sub(c, n)
			c.Div(c, a)
			t0 = time.Now()
			hits := sievePoly(length, primes, logs, soln1, soln2, threshold, startK)
			prof.polys++
			candidatesSieved += length
			prof.add("sieve", t0)

			d := st.processPolyHits(a, b, c, m, aIndices, hits, primorial, limit, hubs, seen, &relations, bs, &deps)
			if d != nil {
				dFound = d
				return false
			}
		}
		return true
	})
	return dFound, nil
}

func sieveFactor(n *big.Int, prof *Profile) (*big.Int, error) {
	b := primeBound(n)
	for i := 0; i < maxBoundDoublings; i++ {
		d, ff := attempt(n, b, prof)
		if ff != nil {
			return ff.d, nil
		}
		if d != nil {
			return d, nil
		}
		b *= 2
	}
	return nil, fmt.Errorf("no dependency produced a non-trivial factor of N=%s", n)
}

type invalidInput struct{ msg string }

func (e *invalidInput) Error() string { return e.msg }

// factor returns (p, q).
func factor(n *big.Int, prof *Profile) (*big.Int, *big.Int, error) {
	if n.Cmp(big2) < 0 {
		return nil, nil, &invalidInput{fmt.Sprintf("N must be an integer >= 2, got %s", n)}
	}
	t0 := time.Now()
	var gp, gq *big.Int
	guarded := false
	if isProbablePrime(n) {
		gp, gq, guarded = big.NewInt(1), new(big.Int).Set(n), true
	} else if n.Bit(0) == 0 {
		gp, gq, guarded = big.NewInt(2), new(big.Int).Div(n, big2), true
	} else if sp, ok := smallestSmallFactor(n); ok {
		gp = big.NewInt(int64(sp))
		gq, guarded = new(big.Int).Div(n, gp), true
	} else if r := isqrt(n); new(big.Int).Mul(r, r).Cmp(n) == 0 {
		gp, gq, guarded = r, new(big.Int).Set(r), true
	}
	prof.add("guards", t0)
	if guarded {
		return gp, gq, nil
	}
	d, err := sieveFactor(n, prof)
	if err != nil {
		return nil, nil, err
	}
	return d, new(big.Int).Div(n, d), nil
}

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

func pyRepr(s string) string {
	if strings.Contains(s, "'") && !strings.Contains(s, "\"") {
		return "\"" + s + "\""
	}
	return "'" + strings.ReplaceAll(strings.ReplaceAll(s, "\\", "\\\\"), "'", "\\'") + "'"
}

func isASCII(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] >= 0x80 {
			return false
		}
	}
	return true
}

// parseN mirrors Python: strip, match ^-?[0-9]+$ ASCII.
func parseN(raw string) (*big.Int, string, error) {
	text := strings.TrimSpace(raw)
	bad := &invalidInput{"not a decimal integer: " + pyRepr(text)}
	if !isASCII(text) {
		return nil, text, bad
	}
	digits := text
	neg := false
	if strings.HasPrefix(digits, "-") {
		neg = true
		digits = digits[1:]
	}
	if digits == "" {
		return nil, text, bad
	}
	for i := 0; i < len(digits); i++ {
		if digits[i] < '0' || digits[i] > '9' {
			return nil, text, bad
		}
	}
	n, ok := new(big.Int).SetString(digits, 10)
	if !ok {
		return nil, text, bad
	}
	if neg {
		n.Neg(n)
	}
	return n, text, nil
}

type orderedPayload struct {
	N         string          `json:"n"`
	Status    string          `json:"status"`
	P         string          `json:"p,omitempty"`
	Q         string          `json:"q,omitempty"`
	ElapsedMs *float64        `json:"elapsed_ms,omitempty"`
	Stats     json.RawMessage `json:"stats,omitempty"`
	Error     *string         `json:"error,omitempty"`
}

func solve(raw string) (string, int) {
	prof := newProfile()
	start := time.Now()
	n, text, err := parseN(raw)
	emitInvalid := func(msg string) (string, int) {
		b, _ := json.Marshal(map[string]string{"n": text, "status": "invalid", "error": msg})
		// preserve key order n,status,error
		b, _ = json.Marshal(struct {
			N      string `json:"n"`
			Status string `json:"status"`
			Error  string `json:"error"`
		}{text, "invalid", msg})
		return string(b), 2
	}
	if err != nil {
		return emitInvalid(err.Error())
	}
	p, q, ferr := factor(n, prof)
	if ferr != nil {
		var inv *invalidInput
		if errors.As(ferr, &inv) {
			return emitInvalid(inv.msg)
		}
		b, _ := json.Marshal(struct {
			N      string `json:"n"`
			Status string `json:"status"`
			Error  string `json:"error"`
		}{n.String(), "failed", ferr.Error()})
		return string(b), 1
	}
	elapsed := roundTo(float64(time.Since(start).Nanoseconds())/1e6, 6)
	status := "factored"
	if p.Cmp(big1) == 0 || q.Cmp(big1) == 0 {
		status = "prime"
	}
	stage := map[string]float64{}
	for _, s := range stages {
		stage[s] = roundTo(float64(prof.ns[s])/1e6, 6)
	}
	stats, _ := json.Marshal(map[string]interface{}{
		"stage_ms": stage,
		"counters": map[string]int{
			"B": prof.B, "fb_size": prof.fbSize, "relations": prof.relations, "deps_tried": prof.depsTried,
			"partial_relations": prof.partials, "combined_relations": prof.combined, "polys": prof.polys,
		},
	})
	b, _ := json.Marshal(orderedPayload{N: n.String(), Status: status, P: p.String(), Q: q.String(), ElapsedMs: &elapsed, Stats: stats})
	return string(b), 0
}

// variantSuffix is set at build time by build.sh (-ldflags "-X main.variantSuffix=...") so --version can name
// a build variant, e.g. "pgo".
var variantSuffix string

// versionString is the Go toolchain that compiled this binary (runtime.Version(), e.g. "go1.27.3"), plus the
// optional variant suffix: "go1.27.3 (pgo)".
func versionString() string {
	v := runtime.Version()
	var parts []string
	if s := strings.TrimSpace(variantSuffix); s != "" {
		parts = append(parts, s)
	}
	if qspNumThreads() > 1 {
		parts = append(parts, "mt")
	}
	if len(parts) > 0 {
		v += " (" + strings.Join(parts, ", ") + ")"
	}
	return v
}

func main() {
	args := os.Args[1:]
	if len(args) == 1 && (args[0] == "--version" || args[0] == "-V") {
		fmt.Println(versionString())
		return
	}
	if len(args) == 1 && args[0] == "--batch" {
		sc := bufio.NewScanner(os.Stdin)
		sc.Buffer(make([]byte, 1<<20), 1<<24)
		w := bufio.NewWriter(os.Stdout)
		for sc.Scan() {
			line := sc.Text()
			if strings.TrimSpace(line) == "" {
				continue
			}
			out, _ := solve(line)
			w.WriteString(out)
			w.WriteByte('\n')
			w.Flush()
		}
		return
	}
	if len(args) > 1 {
		fmt.Fprintln(os.Stderr, "usage: qsp-cli [N | --batch | --version]   (reads N from stdin when omitted)")
		os.Exit(2)
	}
	var raw string
	if len(args) == 1 {
		raw = args[0]
	} else {
		b, _ := io.ReadAll(os.Stdin)
		raw = string(b)
	}
	out, code := solve(raw)
	fmt.Println(out)
	os.Exit(code)
}

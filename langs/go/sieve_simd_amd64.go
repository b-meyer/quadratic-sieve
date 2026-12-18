//go:build simd && amd64

package main

//go:noescape
func findHitBlocksAVX2(acc []byte, thr byte, blockIdx []int) int

//go:noescape
func sieveP2AVX2(acc []byte, r1 int, lp byte) int

func sievePolyFast(length int, primes, logs, soln1, soln2 []int, threshold, startK int) []int {
	acc := make([]byte, length)
	for k := startK; k < len(primes); k++ {
		r1 := soln1[k]
		if r1 < 0 {
			continue
		}
		p := primes[k]
		lp := byte(logs[k])
		if p == 2 {
			done := sieveP2AVX2(acc, r1, lp)
			for pos := (done &^ 1) + r1; pos < length; pos += 2 {
				acc[pos] += lp
			}
			continue
		}
		p2 := p + p
		p3 := p2 + p
		p4 := p2 + p2
		pos1 := r1
		pos2 := soln2[k]
		for pos1+p3 < length && pos2+p3 < length {
			acc[pos1] += lp
			acc[pos2] += lp
			acc[pos1+p] += lp
			acc[pos2+p] += lp
			acc[pos1+p2] += lp
			acc[pos2+p2] += lp
			acc[pos1+p3] += lp
			acc[pos2+p3] += lp
			pos1 += p4
			pos2 += p4
		}
		for ; pos1 < length; pos1 += p {
			acc[pos1] += lp
		}
		for ; pos2 < length; pos2 += p {
			acc[pos2] += lp
		}
	}

	var hits []int
	if threshold <= 0 {
		hits = make([]int, length)
		for i := 0; i < length; i++ {
			hits[i] = i
		}
		return hits
	}
	if threshold > 255 {
		return hits
	}
	thr := byte(threshold)
	nBlocks := length / 128
	if nBlocks > 0 {
		var blockBuf [2048]int
		var blocks []int
		if nBlocks <= len(blockBuf) {
			blocks = blockBuf[:nBlocks]
		} else {
			blocks = make([]int, nBlocks)
		}
		found := findHitBlocksAVX2(acc, thr, blocks)
		for bi := 0; bi < found; bi++ {
			baseIdx := blocks[bi]
			endIdx := baseIdx + 128
			for i := baseIdx; i < endIdx; i++ {
				if acc[i] >= thr {
					hits = append(hits, i)
				}
			}
		}
	}
	for i := nBlocks * 128; i < length; i++ {
		if acc[i] >= thr {
			hits = append(hits, i)
		}
	}
	return hits
}

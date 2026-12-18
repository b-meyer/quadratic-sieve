//go:build !simd || !amd64

package main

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
			for pos := r1; pos < length; pos += 2 {
				acc[pos] += lp
			}
			continue
		}
		for pos := r1; pos < length; pos += p {
			acc[pos] += lp
		}
		r2 := soln2[k]
		for pos := r2; pos < length; pos += p {
			acc[pos] += lp
		}
	}
	var hits []int
	tb := threshold
	for i, v := range acc {
		if int(v) >= tb {
			hits = append(hits, i)
		}
	}
	return hits
}

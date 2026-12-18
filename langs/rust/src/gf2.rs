//! Bit-packed GF(2) online Gaussian elimination (Spec v3 stage 5).
//!
//! Each added parity vector (bit `i` = exponent of `FB[i]` is odd) is reduced against
//! pivot rows (pivot = highest set bit). When it reduces to zero, the combination of
//! relations that produced it is returned as a `Vec<u64>` bitset over relation indices.

#[derive(Debug, Clone)]
pub struct IncrementalBasis {
    rows: Vec<Option<Vec<u64>>>,
    history: Vec<Option<Vec<u64>>>,
    pub count: usize,
    pub rank: usize,
}

impl IncrementalBasis {
    pub fn new(width: usize) -> Self {
        Self {
            rows: vec![None; width],
            history: vec![None; width],
            count: 0,
            rank: 0,
        }
    }

    /// Add a relation's parity bitset. Returns a dependency bitset over relation indices if dependent.
    pub fn add(&mut self, mut parity: Vec<u64>) -> Option<Vec<u64>> {
        let mut hist = vec![0u64; (self.count >> 6) + 1];
        hist[self.count >> 6] |= 1u64 << (self.count & 63);
        self.count += 1;

        loop {
            let pivot = match highest_bit(&parity) {
                Some(p) => p,
                None => return Some(hist),
            };
            if self.rows[pivot].is_none() {
                self.rows[pivot] = Some(parity);
                self.history[pivot] = Some(hist);
                self.rank += 1;
                return None;
            }
            let row = self.rows[pivot].as_ref().unwrap();
            for (a, &b) in parity.iter_mut().zip(row.iter()) {
                *a ^= b;
            }
            let h_row = self.history[pivot].as_ref().unwrap();
            xor_into(&mut hist, h_row);
            if parity.iter().all(|&w| w == 0) {
                return Some(hist);
            }
        }
    }
}

#[inline]
fn highest_bit(v: &[u64]) -> Option<usize> {
    for w in (0..v.len()).rev() {
        let word = v[w];
        if word != 0 {
            return Some((w << 6) + 63 - word.leading_zeros() as usize);
        }
    }
    None
}

#[inline]
pub fn xor_into(dst: &mut Vec<u64>, src: &[u64]) {
    if src.len() > dst.len() {
        dst.resize(src.len(), 0);
    }
    for (a, &b) in dst.iter_mut().zip(src.iter()) {
        *a ^= b;
    }
}

pub fn xor_vecs(a: &[u64], b: &[u64]) -> Vec<u64> {
    let mut out = if a.len() >= b.len() {
        a.to_vec()
    } else {
        b.to_vec()
    };
    let shorter = if a.len() >= b.len() { b } else { a };
    for (x, &y) in out.iter_mut().zip(shorter.iter()) {
        *x ^= y;
    }
    out
}

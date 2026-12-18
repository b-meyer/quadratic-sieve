//! Per-stage timing and algorithmic counters (core/spec/cli.md, `stats`).

use std::time::Instant;

#[derive(Debug, Default, Clone)]
pub struct Profile {
    pub guards_ns: u64,
    pub factor_base_ns: u64,
    pub sieve_ns: u64,
    pub gf2_ns: u64,
    pub extract_ns: u64,

    pub bound: u64,
    pub fb_size: usize,
    pub relations: usize,
    pub deps_tried: usize,
    pub partial_relations: usize,
    pub combined_relations: usize,
    pub polys: usize,
}

#[derive(Debug, Clone, Copy)]
pub enum Stage {
    Guards,
    FactorBase,
    Sieve,
    Gf2,
    Extract,
}

impl Profile {
    pub fn new() -> Self {
        Self::default()
    }

    #[inline]
    pub fn add(&mut self, stage: Stage, start: Instant) {
        let elapsed = start.elapsed().as_nanos() as u64;
        match stage {
            Stage::Guards => self.guards_ns += elapsed,
            Stage::FactorBase => self.factor_base_ns += elapsed,
            Stage::Sieve => self.sieve_ns += elapsed,
            Stage::Gf2 => self.gf2_ns += elapsed,
            Stage::Extract => self.extract_ns += elapsed,
        }
    }

    pub fn begin_attempt(&mut self, bound: u64) {
        self.bound = bound;
        self.fb_size = 0;
        self.relations = 0;
        self.deps_tried = 0;
        self.partial_relations = 0;
        self.combined_relations = 0;
        self.polys = 0;
    }

    pub fn stage_ms_tuple(&self) -> (f64, f64, f64, f64, f64) {
        let to_ms = |ns: u64| ((ns as f64 / 1e6) * 1_000_000.0).round() / 1_000_000.0;
        (
            to_ms(self.guards_ns),
            to_ms(self.factor_base_ns),
            to_ms(self.sieve_ns),
            to_ms(self.gf2_ns),
            to_ms(self.extract_ns),
        )
    }
}

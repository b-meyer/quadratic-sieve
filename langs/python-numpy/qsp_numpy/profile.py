"""Per-stage timing and algorithmic counters (core/spec/cli.md, `stats`)."""

from __future__ import annotations

from time import perf_counter_ns

STAGES = ("guards", "factor_base", "sieve", "gf2", "extract")


class Profile:
    """Accumulates wall time per pipeline stage (ns) and the counters of the final sieving attempt.

    Stage times accumulate over every bound-doubling attempt; counters describe the last attempt.
    """

    __slots__ = ("ns", "B", "fb_size", "relations", "deps_tried", "partial_relations", "combined_relations", "polys")

    def __init__(self) -> None:
        self.ns = dict.fromkeys(STAGES, 0)
        self.B = 0
        self.fb_size = 0
        self.relations = 0
        self.deps_tried = 0
        self.partial_relations = 0
        self.combined_relations = 0
        self.polys = 0

    def add(self, stage: str, start_ns: int) -> None:
        """Charge the time since `start_ns` (a `perf_counter_ns()` reading) to `stage`."""
        self.ns[stage] += perf_counter_ns() - start_ns

    def begin_attempt(self, bound: int) -> None:
        self.B = bound
        self.fb_size = 0
        self.relations = 0
        self.deps_tried = 0
        self.partial_relations = 0
        self.combined_relations = 0
        self.polys = 0

    def stage_ms(self) -> dict[str, float]:
        return {s: round(self.ns[s] / 1e6, 6) for s in STAGES}

    def counters(self) -> dict[str, int]:
        return {
            "B": self.B,
            "fb_size": self.fb_size,
            "relations": self.relations,
            "deps_tried": self.deps_tried,
            "partial_relations": self.partial_relations,
            "combined_relations": self.combined_relations,
            "polys": self.polys,
        }

    def to_stats(self) -> dict[str, object]:
        return {"stage_ms": self.stage_ms(), "counters": self.counters()}

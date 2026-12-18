"""Linear algebra over GF(2) (spec stages 4-5).

Rows are Python ints used as bitsets: bit `j` of a row is the entry in column
`j`. Python's arbitrary-precision ints make row XOR a single operation.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Rref:
    """Reduced row echelon form of a GF(2) matrix.

    `rows[:rank]` are the pivot rows in pivot-column order; `pivot_columns[i]`
    is the pivot column of `rows[i]`.
    """

    rows: tuple[int, ...]
    pivot_columns: tuple[int, ...]
    columns: int

    @property
    def rank(self) -> int:
        return len(self.pivot_columns)

    @property
    def free_columns(self) -> tuple[int, ...]:
        pivots = set(self.pivot_columns)
        return tuple(c for c in range(self.columns) if c not in pivots)

    @property
    def nullity(self) -> int:
        return self.columns - self.rank


def transpose_parity(exponent_vectors: list[tuple[int, ...]], rows: int) -> list[int]:
    """Stage 4: build the `rows` x len(vectors) matrix mod 2.

    Row i, column j is exponent i of relation j, mod 2.
    """
    matrix = [0] * rows
    for j, vec in enumerate(exponent_vectors):
        for i, e in enumerate(vec):
            if e & 1:
                matrix[i] |= 1 << j
    return matrix


def rref(matrix: list[int], columns: int) -> Rref:
    """Stage 5a: Gauss-Jordan elimination over GF(2), left-to-right pivots."""
    rows = list(matrix)
    pivot_columns: list[int] = []
    r = 0
    for col in range(columns):
        if r >= len(rows):
            break
        pivot = next((i for i in range(r, len(rows)) if rows[i] >> col & 1), None)
        if pivot is None:
            continue
        rows[r], rows[pivot] = rows[pivot], rows[r]
        for i in range(len(rows)):
            if i != r and rows[i] >> col & 1:
                rows[i] ^= rows[r]
        pivot_columns.append(col)
        r += 1
    return Rref(tuple(rows[:r]), tuple(pivot_columns), columns)


def null_space_vectors(reduced: Rref) -> Iterator[int]:
    """Stage 5b: yield every non-zero null-space vector as a column bitset.

    Enumeration order matches the C# reference: counter i = 1 .. 2^nullity - 1,
    whose lowest bit sets the *last* free column, next bit the second-to-last, ...
    Pivot columns are then determined from the reduced rows.
    """
    free = reduced.free_columns
    for i in range(1, 1 << reduced.nullity):
        vec = 0
        bits = i
        for col in reversed(free):
            if bits & 1:
                vec |= 1 << col
            bits >>= 1
        for row, pivot_col in zip(reduced.rows, reduced.pivot_columns):
            if (row & vec).bit_count() & 1:
                vec |= 1 << pivot_col
        yield vec


class IncrementalBasis:
    """Spec v2 stage 5: bit-packed GF(2) elimination that reports dependencies online.

    Each relation's parity vector is a Python int bitset (bit i = exponent of FB[i] is odd).
    `add` reduces it against the pivot rows (pivot = highest set bit); if it reduces to zero
    the combination of relations that produced the zero vector is returned as a bitset over
    relation indices (bit j = relation j, numbered in the order `add` was called). Every
    such dependency is a distinct null-space basis vector, so nullity of any size works and
    no `1 << nullity` is ever formed.
    """

    __slots__ = ("_rows", "count")

    def __init__(self) -> None:
        self._rows: dict[int, tuple[int, int]] = {}
        self.count = 0

    @property
    def rank(self) -> int:
        return len(self._rows)

    def add(self, parity: int) -> int | None:
        history = 1 << self.count
        self.count += 1
        rows = self._rows
        while parity:
            pivot = parity.bit_length() - 1
            row = rows.get(pivot)
            if row is None:
                rows[pivot] = (parity, history)
                return None
            parity ^= row[0]
            history ^= row[1]
        return history

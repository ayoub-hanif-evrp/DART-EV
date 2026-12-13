"""Exact battery maps with reserve checks at every signed sample."""

from dataclasses import dataclass
from functools import lru_cache

INF = None
LIMIT = (1 << 63) - 1
MAX_SAMPLES = 65_536


def integer(value, name, minimum=0, maximum=LIMIT):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [{minimum}, {maximum}]")
    return value


def reverse_steps(samples, requirement, capacity, reserve):
    """Direct reverse simulation, also used by the untimed reference."""
    if requirement is INF:
        return INF
    for demand in reversed(samples):
        requirement = max(reserve, requirement + demand)
        if requirement > capacity:
            return INF
    return requirement


@dataclass(frozen=True, slots=True)
class Inverse:
    shift: int
    floor: int
    cutoff: int

    @classmethod
    def compile(cls, samples, capacity, reserve):
        """Compile an inverse map; identical (samples,C,r) share one interned object.

        STEP 12 representation improvement: intern resource transforms without
        changing the mathematical map. Semantics match the uncached compile.
        """
        if not isinstance(samples, tuple):
            samples = tuple(samples)
        return _compile_inverse(samples, int(capacity), int(reserve))

    def requirement(self, downstream):
        if downstream is INF or downstream > self.cutoff:
            return INF
        return max(self.floor, downstream + self.shift)


@lru_cache(maxsize=65_536)
def _compile_inverse(samples: tuple, capacity: int, reserve: int) -> Inverse:
    shift, floor, cutoff = 0, reserve, capacity
    for demand in samples[::-1]:
        shift += demand
        floor = max(reserve, floor + demand)
        cutoff = min(cutoff, capacity - shift)
        if floor > capacity or cutoff < reserve:
            return Inverse(0, reserve, reserve - 1)
    return Inverse(shift, floor, cutoff)


def clear_inverse_cache():
    """Test/helper: drop interned Inverse objects."""
    _compile_inverse.cache_clear()


def inverse_cache_info():
    return _compile_inverse.cache_info()

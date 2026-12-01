"""Exact battery maps with reserve checks at every signed sample."""

from dataclasses import dataclass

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
        shift, floor, cutoff = 0, reserve, capacity
        for demand in reversed(samples):
            shift += demand
            floor = max(reserve, floor + demand)
            cutoff = min(cutoff, capacity - shift)
            if floor > capacity or cutoff < reserve:
                return cls(0, reserve, reserve - 1)
        return cls(shift, floor, cutoff)

    def requirement(self, downstream):
        if downstream is INF or downstream > self.cutoff:
            return INF
        return max(self.floor, downstream + self.shift)

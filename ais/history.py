"""History constraints shared by detector generation and mutation."""

def repair(center, rng):
    tool, previous, _, _, _, calls, repeats = center
    if calls == 0:
        center[1], center[4], center[6] = -1, 0, 0
        return
    if previous == -1:
        previous = center[1] = rng.randrange(3)
    center[6] = min(calls, max(1, repeats)) if previous == tool else 0
    if previous == 2 and (calls == 1 or center[6] == calls):
        center[4] = 0


def valid(center):
    tool, previous, _, _, provenance, calls, repeats = center
    if not calls:
        return previous == -1 and repeats == 0 and provenance == 0
    if previous == -1 or not 0 <= repeats <= calls or (previous == tool) != (repeats > 0):
        return False
    return not (provenance and previous == 2 and (calls == 1 or repeats == calls))

"""Exact 0/1 knapsack solver for the make.fun Knapsack Blitz bounty.

Reads one batch of cases from /input/<id>.in (the only file in /input) and
writes one exact optimal total value per case, in order, to /output/<id>.out.
Standard input is closed and standard output is not read, so everything goes
through those files. KNAP_INPUT_DIR / KNAP_OUTPUT_DIR override the two
directories, for local testing only.

Per case the solver first drops items that can never help (heavier than the
capacity, or worth nothing), then checks whether everything usable fits.
Otherwise it dispatches to the cheapest exact method for that case: a DP over
capacities, a DP over values, or meet in the middle, chosen by estimated
element operations. The DP inner loops are vectorised with map/max/min over
list slices so the hot path runs in C-level builtins, not per-cell Python.
"""

import os
from bisect import bisect_right

INF = 10 ** 30


def _dp_capacity(items, cap, total_value):
    """Max value with capacity cap; dp[c] = best value using weight <= c."""
    dp = [0] * (cap + 1)
    for w, v in items:
        dp[w:] = list(map(max, dp[w:], map(v.__add__, dp[:cap + 1 - w])))
        if dp[cap] == total_value:
            break
    return dp[cap]


def _dp_frontier(items, cap):
    """Exact fallback for cases no bound covers: keep the Pareto frontier of
    (weight, value) pairs no other pair beats, item by item. Slower than the
    dispatched methods, but exact and never allocates by cap or by value."""
    frontier = [(0, 0)]
    for w, v in items:
        cand = [(a + w, b + v) for a, b in frontier if a + w <= cap]
        merged = sorted(frontier + cand, key=lambda p: (p[0], -p[1]))
        pruned = []
        best_v = -1
        for a, b in merged:
            if b > best_v:
                best_v = b
                pruned.append((a, b))
        frontier = pruned
    return frontier[-1][1] if frontier else 0


def _dp_value(items, cap, total_value):
    """Min weight to reach each exact value; answer is the largest value
    whose cheapest weight still fits in cap."""
    dp = [INF] * (total_value + 1)
    dp[0] = 0
    for w, v in items:
        dp[v:] = list(map(min, dp[v:], map(w.__add__, dp[:total_value + 1 - v])))
    for best in range(total_value, -1, -1):
        if dp[best] <= cap:
            return best
    return 0


def _subsets(part, cap):
    """All (weight, value) pairs of subsets of part that fit in cap."""
    pairs = [(0, 0)]
    for w, v in part:
        pairs += [(a + w, b + v) for a, b in pairs if a + w <= cap]
    return pairs


def _meet_in_middle(items, cap):
    """Split the items in two, enumerate both halves, keep the right half's
    Pareto frontier (increasing weight, strictly increasing value) and pair
    each left subset with the best right subset that still fits."""
    half = len(items) // 2
    right = _subsets(items[half:], cap)
    right.sort()
    frontier_w = []
    frontier_v = []
    best_v = -1
    for w, v in right:
        if v > best_v:
            best_v = v
            frontier_w.append(w)
            frontier_v.append(v)
    best = 0
    for w, v in _subsets(items[:half], cap):
        i = bisect_right(frontier_w, cap - w) - 1
        if i >= 0:
            total = v + frontier_v[i]
            if total > best:
                best = total
    return best


def _solve_case(items, cap):
    """items: usable (weight, value) pairs, value > 0, weight <= cap."""
    if not items:
        return 0
    total_w = 0
    total_v = 0
    for w, v in items:
        total_w += w
        total_v += v
    if total_w <= cap:
        return total_v
    n = len(items)
    cost_cap = n * (cap + 1) if cap <= 2000000 else INF
    cost_val = n * (total_v + 1) if total_v <= 2000000 else INF
    cost_mitm = INF
    if n <= 30:
        cost_mitm = ((1 << (n // 2)) + (1 << (n - n // 2))) * 3
    if cost_cap < INF and cost_cap <= cost_val and cost_cap <= cost_mitm:
        return _dp_capacity(items, cap, total_v)
    if cost_val < INF and cost_val <= cost_mitm:
        return _dp_value(items, cap, total_v)
    if cost_mitm < INF:
        return _meet_in_middle(items, cap)
    return _dp_frontier(items, cap)


def main():
    in_dir = os.environ.get("KNAP_INPUT_DIR", "/input")
    out_dir = os.environ.get("KNAP_OUTPUT_DIR", "/output")
    names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    in_name = names[0]
    with open(os.path.join(in_dir, in_name), "rb") as fh:
        raw = fh.read()
    nums = list(map(int, raw.split()))
    pos = 1
    out = []
    append = out.append
    for _ in range(nums[0]):
        n = nums[pos]
        cap = nums[pos + 1]
        pos += 2
        items = []
        iappend = items.append
        for _ in range(n):
            w = nums[pos]
            v = nums[pos + 1]
            pos += 2
            if w <= cap and v > 0:
                iappend((w, v))
        append(str(_solve_case(items, cap)))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, in_name[:-3] + ".out"), "wb") as fh:
        fh.write(("\n".join(out) + "\n").encode())


main()

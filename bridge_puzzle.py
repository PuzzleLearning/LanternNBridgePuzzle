#!/usr/bin/env python3
"""Solver for the "bridge and torch" puzzle.

The puzzle
----------
A group of people has to cross a narrow bridge at night. The bridge holds at
most two of them at a time, and it is too dark to cross without the single
torch they share -- so somebody always has to walk the torch back. Each person
has their own pace, and a pair crosses at the speed of the slower one. What is
the fastest way to get everybody across?

This module answers by searching the state space exhaustively (Dijkstra over
"who is still on the near bank, and which side is the torch on"), which needs
no insight into the puzzle and produces the actual schedule, not just its
duration. A closed-form greedy strategy is included as ``greedy_schedule`` --
see ``README.md`` for why it works and when each is worth using.

Usage
-----
    python bridge_puzzle.py                    # the classic six-person board
    python bridge_puzzle.py -t 1 2 5 10        # a different set of walkers
    python bridge_puzzle.py --limit 15         # does the torch last long enough?
    python bridge_puzzle.py --method greedy    # skip the search, use the rule

Requires Python 3.10 or newer. It has no third-party dependencies.
"""

import argparse
import heapq
import string
import sys
from dataclasses import dataclass
from itertools import combinations

#: Crossing times, in minutes, of the six people in the original puzzle.
DEFAULT_TIMES: tuple[int, ...] = (1, 3, 4, 6, 8, 9)

#: How long the torch is said to burn in the original riddle, in minutes.
DEFAULT_TORCH_LIMIT = 15


@dataclass(frozen=True, slots=True)
class Crossing:
    """A single trip over the bridge.

    Attributes:
        movers: Indices (into the ``times`` sequence) of who is walking. One
            or two people, always two when heading away from the start.
        to_far_side: Direction of travel -- ``True`` for the outward trip,
            ``False`` for somebody carrying the torch back.
        minutes: Duration of this trip, i.e. the pace of the slowest mover.
    """

    movers: tuple[int, ...]
    to_far_side: bool
    minutes: int


@dataclass(frozen=True, slots=True)
class Solution:
    """A complete plan for getting everybody across.

    Attributes:
        minutes: Total time taken by all crossings.
        crossings: The trips, in the order they happen.
    """

    minutes: int
    crossings: tuple[Crossing, ...]


def person_names(count: int) -> tuple[str, ...]:
    """Label people ``A``, ``B``, ... ``Z``, then ``AA``, ``AB``, and so on.

    Args:
        count: How many labels are needed.
    """
    letters = string.ascii_uppercase
    names = []
    for index in range(count):
        name = ""
        remaining = index
        while True:
            name = letters[remaining % 26] + name
            remaining = remaining // 26 - 1
            if remaining < 0:
                break
        names.append(name)
    return tuple(names)


def solve(times: tuple[int, ...] | list[int]) -> Solution:
    """Find a fastest schedule by searching every reachable arrangement.

    The state is "which people are still on the near bank, plus which side
    the torch is on", and the cost of an edge is the pace of the slowest
    walker on that trip. That makes the puzzle a shortest-path problem, so
    Dijkstra finds the optimum without any cleverness about *which* pairs are
    worth sending -- it tries them all.

    Args:
        times: Crossing time of each person, in minutes. Order is irrelevant;
            the returned crossings refer back to it by index.

    Returns:
        The cheapest :class:`Solution`. When several schedules tie on time,
        which one comes back is unspecified but deterministic.

    Raises:
        ValueError: If any crossing time is negative. (The search also refuses
            to fall off the end of the queue without a solution, but every
            party of non-negative times has one, so that path is a guard
            against a future bug rather than a real outcome.)
    """
    times = tuple(times)
    if any(t < 0 for t in times):
        raise ValueError(f"crossing times must not be negative, got {times}")

    count = len(times)
    everybody = frozenset(range(count))
    if count == 0:
        return Solution(0, ())

    # A state is (who is still on the near bank, is the torch on the near
    # bank). The goal is an empty near bank -- the torch necessarily ends up
    # on the far side with the last pair.
    start = (everybody, True)
    goal = (frozenset(), False)

    best: dict[tuple[frozenset[int], bool], int] = {start: 0}
    came_from: dict[tuple[frozenset[int], bool], tuple[tuple[frozenset[int], bool], Crossing]] = {}
    # The tie-breaker counter keeps heapq from ever comparing the states
    # themselves, which frozensets only order partially.
    queue: list[tuple[int, int, tuple[frozenset[int], bool]]] = [(0, 0, start)]
    tie_breaker = 1

    while queue:
        cost, _, state = heapq.heappop(queue)
        if cost > best.get(state, sys.maxsize):
            continue  # a cheaper route to this state was already expanded
        if state == goal:
            return Solution(cost, _replay(came_from, state))

        here, torch_near = state
        # Going out, send two whenever there are two to send -- crossing alone
        # only strands the torch and wastes a trip. Coming back, send one; a
        # second returner would have to cross again later for nothing.
        side = here if torch_near else everybody - here
        group_size = min(2, len(side)) if torch_near else 1
        for movers in combinations(sorted(side), group_size):
            minutes = max(times[m] for m in movers)
            moved = here - set(movers) if torch_near else here | set(movers)
            neighbour = (frozenset(moved), not torch_near)
            new_cost = cost + minutes
            if new_cost < best.get(neighbour, sys.maxsize):
                best[neighbour] = new_cost
                came_from[neighbour] = (state, Crossing(movers, torch_near, minutes))
                heapq.heappush(queue, (new_cost, tie_breaker, neighbour))
                tie_breaker += 1

    raise ValueError(f"no schedule exists for {times!r}")


def _replay(
    came_from: dict[tuple[frozenset[int], bool], tuple[tuple[frozenset[int], bool], Crossing]],
    state: tuple[frozenset[int], bool],
) -> tuple[Crossing, ...]:
    """Walk the predecessor map backwards to recover the schedule."""
    crossings = []
    while state in came_from:
        state, crossing = came_from[state]
        crossings.append(crossing)
    crossings.reverse()
    return tuple(crossings)


def greedy_schedule(times: tuple[int, ...] | list[int]) -> Solution:
    """Build a fastest schedule from the known rule, without searching.

    Sort everybody by pace and ferry the two slowest across together, which
    can be done in one of exactly two sensible ways: escort them with the
    fastest walker one at a time, or shuttle them as a pair using the two
    fastest walkers as torch-bearers. Take whichever is cheaper, drop the two
    slowest, repeat. Both this and :func:`solve` return an optimal time; this
    one does it in ``O(n log n)`` instead of exploring ``2^n`` states.

    Args:
        times: Crossing time of each person, in minutes.

    Returns:
        An optimal :class:`Solution`, with crossings indexed back into the
        original ``times`` order.
    """
    times = tuple(times)
    if any(t < 0 for t in times):
        raise ValueError(f"crossing times must not be negative, got {times}")

    # Work with indices sorted by pace, so `order[0]` is always the fastest of
    # whoever is left on the near bank.
    order = sorted(range(len(times)), key=lambda i: times[i])
    crossings: list[Crossing] = []
    total = 0

    def go(*movers: int, to_far_side: bool) -> None:
        nonlocal total
        minutes = max(times[m] for m in movers)
        crossings.append(Crossing(tuple(movers), to_far_side, minutes))
        total += minutes

    while len(order) > 3:
        fastest, second, *_ = order
        slowest, next_slowest = order[-1], order[-2]
        # Option A: the fastest walker escorts each of the two slowest over
        # in turn, walking the torch back alone in between.
        escort = 2 * times[fastest] + times[next_slowest] + times[slowest]
        # Option B: the two slowest cross together in a single expensive trip,
        # bracketed by the two fastest ferrying the torch out and back.
        shuttle = times[fastest] + 2 * times[second] + times[slowest]
        if shuttle <= escort:
            go(fastest, second, to_far_side=True)
            go(fastest, to_far_side=False)
            go(next_slowest, slowest, to_far_side=True)
            go(second, to_far_side=False)
        else:
            go(fastest, slowest, to_far_side=True)
            go(fastest, to_far_side=False)
            go(fastest, next_slowest, to_far_side=True)
            go(fastest, to_far_side=False)
        order = order[:-2]

    # Three left: send the slowest with the fastest, walk the torch back, take
    # the last pair. Two left: they simply cross together. One: a lone walk.
    if len(order) == 3:
        go(order[0], order[2], to_far_side=True)
        go(order[0], to_far_side=False)
        go(order[0], order[1], to_far_side=True)
    elif len(order) == 2:
        go(order[0], order[1], to_far_side=True)
    elif len(order) == 1:
        go(order[0], to_far_side=True)

    return Solution(total, tuple(crossings))


def format_schedule(solution: Solution, times: tuple[int, ...] | list[int]) -> str:
    """Render a solution as one readable line per crossing plus a total.

    Args:
        solution: The plan to render.
        times: The crossing times the plan was built for, used to label people.
    """
    names = person_names(len(times))
    lines = []
    elapsed = 0
    for step, crossing in enumerate(solution.crossings, start=1):
        elapsed += crossing.minutes
        who = " + ".join(names[m] for m in crossing.movers)
        arrow = "-->" if crossing.to_far_side else "<--"
        verb = "cross over" if crossing.to_far_side else "walks the torch back"
        lines.append(
            f"{step:>2}. {arrow} {who:<12} {crossing.minutes:>3} min"
            f"   (elapsed {elapsed:>3})   {verb}"
        )
    lines.append(f"    total: {solution.minutes} minutes")
    return "\n".join(lines)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line. ``argv`` defaults to :data:`sys.argv`."""
    parser = argparse.ArgumentParser(
        description=__doc__.split("\n\n", maxsplit=1)[0],
        epilog="Six people at 1, 3, 4, 6, 8 and 9 minutes need 31 minutes -- "
        "see README.md for why the 15-minute torch cannot save them.",
    )
    parser.add_argument(
        "-t",
        "--times",
        type=int,
        nargs="+",
        default=list(DEFAULT_TIMES),
        metavar="MIN",
        help="crossing time of each person in minutes "
        f"(default: {' '.join(str(t) for t in DEFAULT_TIMES)})",
    )
    parser.add_argument(
        "-l",
        "--limit",
        type=int,
        default=DEFAULT_TORCH_LIMIT,
        metavar="MIN",
        help=f"how long the torch burns (default: {DEFAULT_TORCH_LIMIT}); "
        "0 disables the check",
    )
    parser.add_argument(
        "-m",
        "--method",
        choices=("search", "greedy"),
        default="search",
        help="exhaustive shortest-path search (default) or the greedy rule",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the solver as a command line program and return its exit code."""
    args = parse_args(argv)

    if not args.times:
        print("error: --times needs at least one person", file=sys.stderr)
        return 2
    if any(t < 0 for t in args.times):
        print("error: crossing times must not be negative", file=sys.stderr)
        return 2

    times = tuple(args.times)
    solution = greedy_schedule(times) if args.method == "greedy" else solve(times)

    print(format_schedule(solution, times))

    names = person_names(len(times))
    roster = ", ".join(f"{name}={t}" for name, t in zip(names, times))
    print(f"{len(times)} people ({roster}) cross in {solution.minutes} minutes.", file=sys.stderr)
    if args.limit > 0:
        verdict = "fits" if solution.minutes <= args.limit else "is not enough"
        print(f"A torch lasting {args.limit} minutes {verdict}.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

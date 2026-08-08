# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A single-script solution to a puzzle (see `README.md`): `n` people cross a bridge at night, two at a time, sharing one torch that must travel back with somebody after every outward trip. A pair walks at the slower one's pace. What is the fastest schedule?

The whole program is `bridge_puzzle.py` — `solve()` runs Dijkstra over `(who is still on the near bank, which side the torch is on)`, `greedy_schedule()` builds the same optimum from the closed-form rule, `format_schedule()` renders, `main()` wires up argparse. There is no package structure, no test suite, and no build step.

`tools/make_banner.py` imports the solver and draws `docs/banner-{dark,light}.svg` from the real answer. It is **local-only and gitignored** — the generated banners are committed, the generator is not — so it may be missing from a fresh clone. Do not add it back to git.

## Running

```
python bridge_puzzle.py                  # the default 1 3 4 6 8 9 party
python bridge_puzzle.py -t 1 2 5 10 -l 17
python tools/make_banner.py              # regenerate both banners (local-only script)
```

Python 3.10+, no third-party dependencies. The system `python3` on this machine is 3.9 and fails at import on the `list[str] | None` annotation and on `slots=True`; use `~/miniconda3/envs/py_313/bin/python` (or `py_310`) to actually run it.

## Conventions worth preserving

- The schedule goes to **stdout**; the roster summary and the torch verdict go to **stderr**, so the plan stays pipeable.
- Crossings refer to people by index into the caller's `times`, never by name — `person_names()` labels them only at the edges (rendering and the banner).
- Nothing is hard-coded for six walkers. Any change must keep working for an arbitrary party, including the 0-, 1- and 2-person edge cases.
- The banner must stay derived from `solve()`. If the artwork stops matching what the solver prints, that is a bug, not a style choice.
- `STARS` in the banner is a fixed table on purpose: re-rendering must produce byte-identical SVGs.
- The mathematics and the alternative approaches live in `README.md` — if the algorithm changes, that section is what needs to stay true.

## Checking correctness

`solve()` and `greedy_schedule()` are independent implementations and must always agree on the total; that is the cheapest regression test there is:

```python
from itertools import product
from bridge_puzzle import solve, greedy_schedule
for party in product(range(1, 9), repeat=5):
    assert solve(party).minutes == greedy_schedule(party).minutes
```

Known answers: `1 3 4 6 8 9` → 31 minutes in 9 crossings (so the 15-minute torch fails); the classic `1 2 5 10` → 17 minutes, not the intuitive 19.

## Branches

Work happens on `refactor/2026-revisit-the-code`; `master` is the default/PR target.

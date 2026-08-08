#!/usr/bin/env python3
"""Draw the project banner: the bridge, the lantern, and the optimal schedule.

The picture is not decoration bolted onto the repository -- it is the puzzle's
answer, rendered. Who stands on which bank, how long every trip takes and
whether the torch outlasts the crossing are all decided by importing
``bridge_puzzle`` and running the actual solver, so the artwork cannot drift
away from the code: change the times and the banner changes with them.

    python tools/make_banner.py                 # write docs/banner-{dark,light}.svg
    python tools/make_banner.py --theme dark    # just the one theme
    python tools/make_banner.py -t 1 2 5 10     # draw a different party

Requires Python 3.10 or newer, same as the solver. No third-party packages;
the SVG is assembled as plain text.
"""

import argparse
import sys
from pathlib import Path

# The solver lives one directory up; import it rather than reimplementing the
# rule, so the banner always shows what bridge_puzzle.py actually computes.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bridge_puzzle import (  # noqa: E402
    DEFAULT_TIMES,
    DEFAULT_TORCH_LIMIT,
    Solution,
    person_names,
    solve,
)

CANVAS_WIDTH = 1200
CANVAS_HEIGHT = 780

#: The scene: banks either side, water between them, deck laid across.
WATER_LEFT, WATER_RIGHT = 250, 950
DECK_Y, GROUND_Y, WATER_BOTTOM = 322, 330, 414
WALKER_HEIGHT = 58

#: The timeline underneath, one bar per crossing.
AXIS_Y = 616
TIMELINE_LEFT, TIMELINE_RIGHT = 92, 1108
BAR_HEIGHT = 30
BAR_GAP = 4

#: A fixed starfield -- hand-placed rather than random so that re-rendering the
#: banner produces a byte-identical file. Entries are (x, y, radius).
STARS: tuple[tuple[float, float, float], ...] = (
    (78, 168, 1.6), (142, 96, 1.1), (196, 214, 1.9), (250, 138, 1.3),
    (312, 190, 1.5), (338, 74, 1.7), (404, 232, 1.2), (452, 148, 1.8),
    (528, 206, 1.4), (612, 168, 1.1), (676, 224, 1.7), (742, 152, 1.3),
    (808, 198, 1.9), (856, 88, 1.4), (908, 236, 1.2), (964, 142, 1.6),
    (1028, 224, 1.5), (1092, 118, 1.8), (1136, 196, 1.2), (1162, 84, 1.4),
)

# A type alias, spelled the 3.10-compatible way (the `type` statement is 3.12+).
Palette = dict[str, str]

THEMES: dict[str, Palette] = {
    "dark": {
        "bg_from": "#0a0f1e",
        "bg_to": "#161d33",
        "title": "#eef2ff",
        "muted": "#8ea2c8",
        "rule": "#2a3450",
        "bank": "#1d263e",
        "bank_edge": "#2f3b5c",
        "water": "#101a33",
        "wave": "#22355c",
        "deck": "#7d6444",
        "deck_shadow": "#4c3d29",
        "waiting": "#65769a",
        "arrived": "#6fd3bd",
        "glow": "#ff9d2e",
        "return_bar": "#3c4a6d",
        "limit": "#ff6b6b",
        "star": "#c8d6f5",
        "moon": "#e6edff",
        "moon_edge": "#e6edff",
    },
    "light": {
        "bg_from": "#f7f9ff",
        "bg_to": "#e8edf9",
        "title": "#111a30",
        "muted": "#5a6b8f",
        "rule": "#c9d3e8",
        "bank": "#dbe3f2",
        "bank_edge": "#b9c6de",
        "water": "#c4d6ee",
        "wave": "#a5bede",
        "deck": "#b28a58",
        "deck_shadow": "#8a6a41",
        "waiting": "#8593b0",
        "arrived": "#2f9e8a",
        "glow": "#ff9d2e",
        "return_bar": "#aab8d3",
        "limit": "#d64545",
        "moon": "#fdfeff",
        "moon_edge": "#9fb2d4",
        # A starfield on a near-white sky reads as dust, so the light theme
        # keeps the moon and leaves the stars out.
        "star": "",
    },
}

# Lamplight looks the same whatever wall it hangs on, so the warm tones are
# shared by both themes.
LIT_CORE = "#fff3cf"
LIT_MID = "#ffc94a"
LIT_EDGE = "#f79000"


def escape(text: str) -> str:
    """Escape the three characters that matter inside SVG text nodes."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def walker(
    x: float,
    baseline: float,
    *,
    label: str,
    minutes: int,
    colour: str,
    palette: Palette,
    height: float = WALKER_HEIGHT,
) -> str:
    """Draw one person standing at ``x`` with their feet on ``baseline``.

    Args:
        x: Horizontal centre of the figure.
        baseline: The ground (or deck) the figure stands on.
        label: The person's letter, drawn above their head.
        minutes: Their crossing time, drawn next to the label.
        colour: Stroke colour for the figure -- the theme decides whether that
            means "still waiting", "on the bridge" or "already across".
        palette: Theme colours, as found in :data:`THEMES`.
        height: Total figure height from feet to the top of the head.

    Returns:
        An SVG fragment: head, torso, arms, legs and the caption above.
    """
    head_r = height * 0.15
    head_y = baseline - height + head_r
    shoulder_y = baseline - height * 0.70
    hip_y = baseline - height * 0.36
    stroke = f'stroke="{colour}" stroke-width="{height * 0.075:.2f}" stroke-linecap="round"'

    return (
        f'<circle cx="{x:.1f}" cy="{head_y:.1f}" r="{head_r:.1f}" fill="{colour}"/>'
        f'<line x1="{x:.1f}" y1="{shoulder_y:.1f}" x2="{x:.1f}" y2="{hip_y:.1f}" {stroke}/>'
        f'<line x1="{x - height * 0.21:.1f}" y1="{shoulder_y + height * 0.16:.1f}" '
        f'x2="{x + height * 0.21:.1f}" y2="{shoulder_y + height * 0.07:.1f}" {stroke}/>'
        f'<line x1="{x:.1f}" y1="{hip_y:.1f}" '
        f'x2="{x - height * 0.17:.1f}" y2="{baseline:.1f}" {stroke}/>'
        f'<line x1="{x:.1f}" y1="{hip_y:.1f}" '
        f'x2="{x + height * 0.17:.1f}" y2="{baseline:.1f}" {stroke}/>'
        f'<text x="{x:.1f}" y="{head_y - head_r - 10:.1f}" text-anchor="middle" '
        f'font-size="15" font-weight="700" fill="{colour}">{escape(label)}'
        f'<tspan font-size="11" font-weight="400" fill="{palette["muted"]}">'
        f' {minutes}m</tspan></text>'
    )


def night_sky(palette: Palette) -> str:
    """Draw the moon and (in the dark theme) the stars that make it night."""
    parts = []
    if palette["star"]:
        for x, y, radius in STARS:
            parts.append(
                f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{palette["star"]}" '
                f'opacity="{0.35 + radius * 0.2:.2f}"/>'
            )
    moon_x, moon_y, moon_r = 1074.0, 172.0, 31.0
    parts.append(
        f'<circle cx="{moon_x}" cy="{moon_y}" r="{moon_r * 3.6:.1f}" fill="url(#moon-halo)"/>'
        f'<circle cx="{moon_x}" cy="{moon_y}" r="{moon_r}" fill="{palette["moon"]}" '
        f'stroke="{palette["moon_edge"]}" stroke-width="1.5" opacity="0.95"/>'
    )
    # Three craters, enough to keep the disc from reading as a plain dot.
    for dx, dy, radius in ((-9, -8, 6.5), (8, 4, 4.5), (-3, 13, 3.2)):
        parts.append(
            f'<circle cx="{moon_x + dx}" cy="{moon_y + dy}" r="{radius}" '
            f'fill="{palette["muted"]}" opacity="0.22"/>'
        )
    return "".join(parts)


def lantern(x: float, y: float, size: float = 15.0) -> str:
    """Draw the torch: a small lamp with its halo, centred on the flame."""
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size * 5.5:.1f}" fill="url(#halo)"/>'
        f'<line x1="{x:.1f}" y1="{y - size * 1.9:.1f}" x2="{x:.1f}" y2="{y - size * 1.2:.1f}" '
        f'stroke="{LIT_EDGE}" stroke-width="2"/>'
        f'<path d="M {x - size * 0.62:.1f} {y - size * 1.2:.1f} '
        f'L {x + size * 0.62:.1f} {y - size * 1.2:.1f} '
        f'L {x + size * 0.45:.1f} {y + size:.1f} '
        f'L {x - size * 0.45:.1f} {y + size:.1f} Z" '
        f'fill="url(#flame)" stroke="{LIT_EDGE}" stroke-width="1.4" '
        f'filter="url(#soft-glow)"/>'
        f'<ellipse cx="{x:.1f}" cy="{y + size * 0.05:.1f}" rx="{size * 0.24:.1f}" '
        f'ry="{size * 0.42:.1f}" fill="{LIT_CORE}"/>'
    )


def snapshot(solution: Solution, times: tuple[int, ...]) -> tuple[int, set[int], set[int]]:
    """Pick the moment the banner illustrates: the slowest outward crossing.

    That trip is the one the puzzle turns on -- it is where the two slowest
    walkers are finally spent, and it is the widest bar on the timeline.

    Args:
        solution: The schedule to inspect.
        times: The crossing times it was built for.

    Returns:
        ``(step, near, far)`` -- the index of the illustrated crossing, and who
        is standing on each bank while it happens. The people on the bridge
        appear in neither set.
    """
    outward = [
        (index, crossing)
        for index, crossing in enumerate(solution.crossings)
        if crossing.to_far_side and len(crossing.movers) == 2
    ]
    if not outward:
        # A one- or zero-person party never has two people on the bridge.
        return -1, set(range(len(times))), set()

    step, _ = max(outward, key=lambda item: item[1].minutes)
    near = set(range(len(times)))
    for crossing in solution.crossings[:step]:
        near = near.difference(crossing.movers) if crossing.to_far_side else near.union(crossing.movers)
    far = set(range(len(times))) - near
    return step, near - set(solution.crossings[step].movers), far


def scene(solution: Solution, times: tuple[int, ...], palette: Palette) -> str:
    """Draw the river, the bridge and everybody's position at that moment."""
    names = person_names(len(times))
    step, near, far = snapshot(solution, times)

    parts = [
        # Banks first, then the water between them, then the deck on top.
        f'<rect x="0" y="{GROUND_Y}" width="{WATER_LEFT}" height="{WATER_BOTTOM - GROUND_Y}" '
        f'fill="{palette["bank"]}"/>',
        f'<rect x="{WATER_RIGHT}" y="{GROUND_Y}" width="{CANVAS_WIDTH - WATER_RIGHT}" '
        f'height="{WATER_BOTTOM - GROUND_Y}" fill="{palette["bank"]}"/>',
        f'<rect x="{WATER_LEFT}" y="{GROUND_Y + 6}" width="{WATER_RIGHT - WATER_LEFT}" '
        f'height="{WATER_BOTTOM - GROUND_Y - 6}" fill="{palette["water"]}"/>',
        f'<line x1="0" y1="{GROUND_Y}" x2="{WATER_LEFT}" y2="{GROUND_Y}" '
        f'stroke="{palette["bank_edge"]}" stroke-width="2"/>',
        f'<line x1="{WATER_RIGHT}" y1="{GROUND_Y}" x2="{CANVAS_WIDTH}" y2="{GROUND_Y}" '
        f'stroke="{palette["bank_edge"]}" stroke-width="2"/>',
    ]

    # A few ripples, so the water reads as water and not as a grey band.
    for row, offset in enumerate((22, 44, 62)):
        y = GROUND_Y + offset
        for start in range(WATER_LEFT + 18 + row * 26, WATER_RIGHT - 40, 96):
            parts.append(
                f'<path d="M {start} {y} q 14 -5 28 0 t 28 0" fill="none" '
                f'stroke="{palette["wave"]}" stroke-width="2" stroke-linecap="round" '
                f'opacity="0.7"/>'
            )

    # The deck, on trestle legs sunk into the river.
    for leg in range(WATER_LEFT + 60, WATER_RIGHT - 40, 140):
        parts.append(
            f'<rect x="{leg}" y="{GROUND_Y}" width="9" height="{WATER_BOTTOM - GROUND_Y - 10}" '
            f'fill="{palette["deck_shadow"]}"/>'
        )
    parts.append(
        f'<rect x="{WATER_LEFT - 40}" y="{DECK_Y}" '
        f'width="{WATER_RIGHT - WATER_LEFT + 80}" height="{GROUND_Y - DECK_Y}" '
        f'fill="{palette["deck"]}"/>'
    )
    for plank in range(WATER_LEFT - 40, WATER_RIGHT + 40, 34):
        parts.append(
            f'<line x1="{plank}" y1="{DECK_Y}" x2="{plank}" y2="{GROUND_Y}" '
            f'stroke="{palette["deck_shadow"]}" stroke-width="1.6" opacity="0.8"/>'
        )

    # Whoever is waiting to cross queues up against the bridge; whoever
    # already made it stands just past the far end of it.
    waiting = sorted(near)
    pitch = min(66.0, (WATER_LEFT - 40) / max(len(waiting), 1))
    for slot, person in enumerate(waiting):
        parts.append(
            walker(
                WATER_LEFT - 26 - pitch * (len(waiting) - 1 - slot),
                GROUND_Y,
                label=names[person],
                minutes=times[person],
                colour=palette["waiting"],
                palette=palette,
            )
        )
    across = sorted(far)
    pitch = min(66.0, (CANVAS_WIDTH - WATER_RIGHT - 40) / max(len(across), 1))
    for slot, person in enumerate(across):
        parts.append(
            walker(
                WATER_RIGHT + 26 + pitch * slot,
                GROUND_Y,
                label=names[person],
                minutes=times[person],
                colour=palette["arrived"],
                palette=palette,
            )
        )

    # And the pair currently out on the bridge, with the lantern between them.
    if step >= 0:
        crossing = solution.crossings[step]
        centre = (WATER_LEFT + WATER_RIGHT) / 2
        for offset, person in zip((-64, 64), crossing.movers):
            parts.append(
                walker(
                    centre + offset,
                    DECK_Y,
                    label=names[person],
                    minutes=times[person],
                    colour=LIT_MID,
                    palette=palette,
                )
            )
        parts.append(lantern(centre, DECK_Y - 34))
        parts.append(
            f'<text x="{centre:.1f}" y="{WATER_BOTTOM + 34:.1f}" text-anchor="middle" '
            f'font-size="15" fill="{palette["muted"]}" letter-spacing="0.4">'
            f'step {step + 1} of {len(solution.crossings)}: the slowest pair crosses, '
            f'{crossing.minutes} minutes</text>'
        )

    return "".join(parts)


def timeline(solution: Solution, times: tuple[int, ...], limit: int, palette: Palette) -> str:
    """Draw the schedule as bars: outward trips above the axis, returns below."""
    names = person_names(len(times))
    total = max(solution.minutes, 1)
    scale = (TIMELINE_RIGHT - TIMELINE_LEFT) / total

    parts = [
        f'<line x1="{TIMELINE_LEFT}" y1="{AXIS_Y}" x2="{TIMELINE_RIGHT}" y2="{AXIS_Y}" '
        f'stroke="{palette["rule"]}" stroke-width="1.5"/>',
        f'<text x="{TIMELINE_LEFT}" y="{AXIS_Y + 4}" text-anchor="end" font-size="13" '
        f'fill="{palette["muted"]}">0</text>',
        f'<text x="{TIMELINE_RIGHT + 8}" y="{AXIS_Y + 4}" font-size="13" '
        f'fill="{palette["muted"]}">{solution.minutes} min</text>',
    ]

    elapsed = 0
    for crossing in solution.crossings:
        x = TIMELINE_LEFT + elapsed * scale
        width = max(crossing.minutes * scale, 1.5)
        who = "+".join(names[m] for m in crossing.movers)
        if crossing.to_far_side:
            y = AXIS_Y - BAR_GAP - BAR_HEIGHT
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{BAR_HEIGHT}" '
                f'rx="4" fill="url(#bar-out)"/>'
            )
            parts.append(
                f'<text x="{x + width / 2:.1f}" y="{y - 9:.1f}" text-anchor="middle" '
                f'font-size="14" font-weight="700" fill="{LIT_MID}">{who}</text>'
            )
        else:
            y = AXIS_Y + BAR_GAP
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{BAR_HEIGHT}" '
                f'rx="4" fill="{palette["return_bar"]}"/>'
            )
            parts.append(
                f'<text x="{x + width / 2:.1f}" y="{y + BAR_HEIGHT + 18:.1f}" '
                f'text-anchor="middle" font-size="14" fill="{palette["muted"]}">{who}</text>'
            )
        if width > 26:
            label_y = y + BAR_HEIGHT / 2 + 5
            fill = "#3a2a08" if crossing.to_far_side else palette["title"]
            parts.append(
                f'<text x="{x + width / 2:.1f}" y="{label_y:.1f}" text-anchor="middle" '
                f'font-size="13" font-weight="600" fill="{fill}">{crossing.minutes}</text>'
            )
        elapsed += crossing.minutes

    parts.append(
        f'<text x="{TIMELINE_LEFT}" y="{AXIS_Y - BAR_GAP - BAR_HEIGHT - 34:.1f}" '
        f'font-size="13" fill="{palette["muted"]}" letter-spacing="0.6">CROSSING &#8594;</text>'
    )
    parts.append(
        f'<text x="{TIMELINE_LEFT}" y="{AXIS_Y + BAR_GAP + BAR_HEIGHT + 42:.1f}" '
        f'font-size="13" fill="{palette["muted"]}" letter-spacing="0.6">'
        f'&#8592; CARRYING THE TORCH BACK</text>'
    )

    # Where the torch gives out -- the whole point of the riddle.
    if 0 < limit < solution.minutes:
        x = TIMELINE_LEFT + limit * scale
        parts.append(
            f'<line x1="{x:.1f}" y1="{AXIS_Y - 96}" x2="{x:.1f}" y2="{AXIS_Y + 84}" '
            f'stroke="{palette["limit"]}" stroke-width="2" stroke-dasharray="6 5"/>'
        )
        parts.append(
            f'<text x="{x + 8:.1f}" y="{AXIS_Y - 100}" font-size="14" font-weight="700" '
            f'fill="{palette["limit"]}">the {limit}-minute torch burns out here</text>'
        )

    return "".join(parts)


def build_svg(times: tuple[int, ...], limit: int, theme: str) -> str:
    """Assemble the whole banner for one party of walkers, in the given theme."""
    palette = THEMES[theme]
    solution = solve(times)

    subtitle = (
        f"{len(times)} people · one lantern · {len(solution.crossings)} crossings · "
        f"{solution.minutes} minutes"
    )
    if 0 < limit < solution.minutes:
        caption = (
            f"No arrangement beats {solution.minutes} minutes — so the "
            f"{limit}-minute torch was never going to get them all across."
        )
    else:
        caption = (
            f"{solution.minutes} minutes is the best that can be done: "
            "the search tried every arrangement."
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_WIDTH}" \
height="{CANVAS_HEIGHT}" viewBox="0 0 {CANVAS_WIDTH} {CANVAS_HEIGHT}" \
font-family="'Helvetica Neue',Helvetica,Arial,sans-serif" role="img" \
aria-label="{escape(subtitle)}">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{palette["bg_from"]}"/>
      <stop offset="1" stop-color="{palette["bg_to"]}"/>
    </linearGradient>
    <linearGradient id="bar-out" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{LIT_MID}"/>
      <stop offset="1" stop-color="{LIT_EDGE}"/>
    </linearGradient>
    <radialGradient id="flame" cx="0.42" cy="0.34" r="0.8">
      <stop offset="0" stop-color="{LIT_CORE}"/>
      <stop offset="0.55" stop-color="{LIT_MID}"/>
      <stop offset="1" stop-color="{LIT_EDGE}"/>
    </radialGradient>
    <radialGradient id="halo" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="{palette["glow"]}" stop-opacity="0.40"/>
      <stop offset="0.45" stop-color="{palette["glow"]}" stop-opacity="0.12"/>
      <stop offset="1" stop-color="{palette["glow"]}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="moon-halo" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="{palette["moon_edge"]}" stop-opacity="0.32"/>
      <stop offset="0.4" stop-color="{palette["moon_edge"]}" stop-opacity="0.10"/>
      <stop offset="1" stop-color="{palette["moon_edge"]}" stop-opacity="0"/>
    </radialGradient>
    <filter id="soft-glow" x="-90%" y="-90%" width="280%" height="280%">
      <feGaussianBlur stdDeviation="3.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>

  <rect width="{CANVAS_WIDTH}" height="{CANVAS_HEIGHT}" fill="url(#bg)"/>

  <text x="{CANVAS_WIDTH / 2}" y="86" text-anchor="middle" font-size="47" \
font-weight="700" fill="{palette["title"]}" letter-spacing="1.5">\
Lantern &amp; Bridge</text>
  <text x="{CANVAS_WIDTH / 2}" y="122" text-anchor="middle" font-size="19" \
fill="{palette["muted"]}" letter-spacing="0.8">{escape(subtitle)}</text>

  {night_sky(palette)}

  {scene(solution, times, palette)}

  {timeline(solution, times, limit, palette)}

  <text x="{CANVAS_WIDTH / 2}" y="742" text-anchor="middle" font-size="18" \
fill="{palette["muted"]}" letter-spacing="0.4">{escape(caption)}</text>
</svg>
"""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line. ``argv`` defaults to :data:`sys.argv`."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", maxsplit=1)[0])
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
        help=f"how long the torch burns (default: {DEFAULT_TORCH_LIMIT})",
    )
    parser.add_argument(
        "--theme",
        choices=(*THEMES, "both"),
        default="both",
        help="which colour scheme to render (default: both)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "docs",
        metavar="DIR",
        help="where to write the SVG files (default: docs/)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Render the banner(s) and report where they landed."""
    args = parse_args(argv)
    if not args.times or any(t < 0 for t in args.times):
        print("error: --times needs at least one non-negative time", file=sys.stderr)
        return 2

    args.out_dir.mkdir(parents=True, exist_ok=True)
    themes = tuple(THEMES) if args.theme == "both" else (args.theme,)

    for theme in themes:
        path = args.out_dir / f"banner-{theme}.svg"
        path.write_text(build_svg(tuple(args.times), args.limit, theme), encoding="utf-8")
        print(f"wrote {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

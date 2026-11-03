"""Built-in gesture examples, used when no template file exists yet.

Coordinates are screen coordinates (y grows downwards). Several examples
share a name when the same gesture is commonly drawn in different ways
(single stroke or several strokes): $N handles stroke order and direction
by itself, but not a different number of segments drawn per stroke.
"""

import math


def _line(p, q, n=12):
    return [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n + 1)]


def _polyline(*corners):
    points = []
    for p, q in zip(corners, corners[1:]):
        points.extend(_line(p, q)[:-1])
    points.append(corners[-1])
    return points


def _circle(cx, cy, r, n=48):
    # Starts at the top, counter-clockwise on screen.
    return [(cx + r * math.sin(-2 * math.pi * i / n), cy - r * math.cos(2 * math.pi * i / n))
            for i in range(n + 1)]


def default_gestures():
    """dict name -> list of examples, each example a list of strokes."""
    a, b, c, d = (100, 100), (300, 100), (300, 250), (100, 250)   # rectangle corners
    top, right, bottom, left = (200, 80), (280, 200), (200, 320), (120, 200)
    apex, br, bl = (200, 80), (300, 260), (100, 260)

    return {
        "rectangle": [
            [_polyline(a, d, c, b, a)],                               # one stroke
            [_line(a, b), _line(b, c), _line(c, d), _line(d, a)],     # four strokes
            [_polyline(a, d, c), _polyline(a, b, c)],                 # two "L"
        ],
        "cercle": [
            [_circle(200, 200, 100)],
        ],
        "triangle": [
            [_polyline(apex, bl, br, apex)],
            [_line(apex, bl), _line(bl, br), _line(br, apex)],
        ],
        "losange": [
            [_polyline(top, left, bottom, right, top)],
            [_line(top, left), _line(left, bottom), _line(bottom, right), _line(right, top)],
        ],
        # Action gestures for the multimodal fusion lab.
        "deplacer": [   # arrow pointing right: shaft then head
            [_line((80, 200), (320, 200)), _polyline((260, 140), (320, 200), (260, 260))],
        ],
        "supprimer": [  # cross
            [_line((100, 100), (300, 300)), _line((300, 100), (100, 300))],
        ],
    }

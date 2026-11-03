"""Offline checks of the $N recognizer (no Ivy, no window).

Run: python test_ndollar.py
Each candidate is drawn differently from the templates (other position,
size, stroke order, stroke direction, noise) and must still be recognized.
"""

import math
import random

from ndollar import Recognizer
from default_gestures import default_gestures, _line, _polyline, _circle

random.seed(1)


def jitter(strokes, amount=3.0):
    return [[(x + random.uniform(-amount, amount), y + random.uniform(-amount, amount)) for (x, y) in s]
            for s in strokes]


def transform(strokes, scale, dx, dy, angle_deg=0.0):
    a = math.radians(angle_deg)
    return [[(scale * (x * math.cos(a) - y * math.sin(a)) + dx,
              scale * (x * math.sin(a) + y * math.cos(a)) + dy) for (x, y) in s] for s in strokes]


CANDIDATES = [
    # (expected, strokes)
    ("rectangle", [_polyline((0, 0), (200, 0), (200, 120), (0, 120), (0, 0))]),              # other direction
    ("rectangle", [_line((0, 120), (200, 120)), _line((0, 0), (0, 120)),                      # other order
                   _line((200, 0), (200, 120)), _line((200, 0), (0, 0))]),
    ("cercle", [list(reversed(_circle(0, 0, 40)))]),                                          # clockwise
    ("triangle", [_line((100, 300), (0, 120)), _line((0, 120), (-100, 300)), _line((-100, 300), (100, 300))]),
    ("losange", [_polyline((0, 0), (60, 90), (0, 180), (-60, 90), (0, 0))]),
    ("deplacer", [_polyline((150, 50), (200, 100), (150, 150)), _line((0, 100), (200, 100))]),  # head first
    ("supprimer", [_line((50, 0), (0, 50)), _line((0, 0), (50, 50))]),
]


def main():
    for use_protractor in (False, True):
        recognizer = Recognizer()
        recognizer.from_dict(default_gestures())
        ok = 0
        for expected, strokes in CANDIDATES:
            candidate = jitter(transform(strokes, random.uniform(0.5, 1.5), 400, 300, random.uniform(-10, 10)))
            result = recognizer.recognize(candidate, use_protractor=use_protractor)
            status = "OK " if result.name == expected else "KO "
            ok += result.name == expected
            print("%s %-10s -> %-10s score=%.2f  %.0f ms" % (status, expected, result.name, result.score, result.time_ms))
        print("%s: %d/%d\n" % ("Protractor" if use_protractor else "Golden section", ok, len(CANDIDATES)))

    # Learning module: add a new gesture and recognize it.
    recognizer = Recognizer()
    recognizer.from_dict(default_gestures())
    recognizer.add_gesture("zigzag", [_polyline((0, 0), (50, 80), (100, 0), (150, 80))])
    result = recognizer.recognize([_polyline((10, 10), (40, 90), (90, 15), (160, 95))])
    print("learned gesture:", result)
    assert result.name == "zigzag"


if __name__ == "__main__":
    main()

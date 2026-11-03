#
#  The $N Multistroke Recognizer
#
#      Lisa Anthony, Jacob O. Wobbrock
#      "A Lightweight Multistroke Recognizer for User Interface Prototypes",
#      Graphics Interface 2010, pp. 245-252.
#      http://depts.washington.edu/acelab/proj/dollar/ndollar.html
#
# Python port written for the UPSSITECH SRI 5A IHM lab 2 (gestures).
# It follows the pseudo-code of the paper (ndollar.pdf, appendix):
#   - every multistroke template is expanded into all its unistroke
#     permutations (stroke order x stroke direction, Heap's algorithm);
#   - each unistroke is resampled, rotated to its indicative angle,
#     scaled (uniformly for 1D gestures), translated to the origin;
#   - candidates are compared only with unistrokes whose start direction
#     is similar (start unit vector), with either the golden section
#     search of $1 or the closed-form Protractor distance.
#
# Usage example:
#
# from ndollar import Recognizer
#
# r = Recognizer()
# r.add_gesture('croix', [[(0, 0), (100, 100)], [(100, 0), (0, 100)]])
# result = r.recognize([[(10, 5), (90, 95)], [(95, 10), (5, 90)]])
# print(result.name, result.score)
#

import math

# Constants. Values from the reference implementation (ndollar.js).
NUM_POINTS = 96
SQUARE_SIZE = 250.0
ONE_D_THRESHOLD = 0.25            # customize to desired gesture set (usually 0.20 - 0.35)
ORIGIN = (0.0, 0.0)
DIAGONAL = math.sqrt(SQUARE_SIZE * SQUARE_SIZE + SQUARE_SIZE * SQUARE_SIZE)
HALF_DIAGONAL = 0.5 * DIAGONAL
ANGLE_RANGE = math.radians(45.0)
ANGLE_PRECISION = math.radians(2.0)
PHI = 0.5 * (-1.0 + math.sqrt(5.0))  # Golden Ratio
START_ANGLE_INDEX = NUM_POINTS // 8
ANGLE_SIMILARITY_THRESHOLD = math.radians(30.0)
MAX_STROKES = 5                   # n! * 2^n unistrokes per template: keep it small


class Result:
    """Outcome of a recognition: template name, score in [0..1], time in ms."""

    def __init__(self, name, score, time_ms):
        self.name = name
        self.score = score
        self.time_ms = time_ms

    def __repr__(self):
        return "Result(%s, %.2f, %.1f ms)" % (self.name, self.score, self.time_ms)


class Unistroke:
    """One stroke sequence, normalized and ready for matching."""

    def __init__(self, name, use_bounded_rotation_invariance, points):
        self.name = name
        points = resample(points, NUM_POINTS)
        radians = indicative_angle(points)
        points = rotate_by(points, -radians)
        points = scale_dim_to(points, SQUARE_SIZE, ONE_D_THRESHOLD)
        if use_bounded_rotation_invariance:
            points = rotate_by(points, +radians)  # restore
        points = translate_to(points, ORIGIN)
        self.points = points
        self.start_unit_vector = calc_start_unit_vector(points, START_ANGLE_INDEX)
        self.vector = vectorize(points, use_bounded_rotation_invariance)  # for Protractor


class Multistroke:
    """A named gesture made of one or more strokes (one learned example)."""

    def __init__(self, name, use_bounded_rotation_invariance, strokes):
        self.name = name
        self.strokes = [list(s) for s in strokes]  # raw strokes, kept for export
        self.num_strokes = len(strokes)

        order = list(range(len(strokes)))
        orders = []
        heap_permute(len(strokes), order, orders)

        unistrokes = make_unistrokes(strokes, orders)
        self.unistrokes = [Unistroke(name, use_bounded_rotation_invariance, u)
                           for u in unistrokes]


class Recognizer:
    """The $N multistroke recognizer."""

    def __init__(self, use_bounded_rotation_invariance=False):
        self.use_bri = use_bounded_rotation_invariance
        self.multistrokes = []

    def recognize(self, strokes, require_same_no_of_strokes=False, use_protractor=False):
        """'strokes' is a list of strokes, each stroke a list of (x, y) tuples.
        Returns a Result. The name is "No match" if nothing is comparable."""
        import time
        t0 = time.perf_counter()

        strokes = [s for s in strokes if len(s) > 0]
        points = combine_strokes(strokes)
        if len(points) < 2 or path_length(points) == 0.0:
            return Result("No match", 0.0, 0.0)
        candidate = Unistroke("", self.use_bri, points)

        best = float("inf")
        best_index = -1
        for i, multistroke in enumerate(self.multistrokes):
            if require_same_no_of_strokes and len(strokes) != multistroke.num_strokes:
                continue
            for unistroke in multistroke.unistrokes:
                # strokes start in the same direction
                if angle_between_unit_vectors(candidate.start_unit_vector,
                                              unistroke.start_unit_vector) > ANGLE_SIMILARITY_THRESHOLD:
                    continue
                if use_protractor:
                    d = optimal_cosine_distance(unistroke.vector, candidate.vector)
                else:
                    d = distance_at_best_angle(candidate.points, unistroke,
                                               -ANGLE_RANGE, +ANGLE_RANGE, ANGLE_PRECISION)
                if d < best:
                    best = d
                    best_index = i

        t1 = time.perf_counter()
        if best_index == -1:
            return Result("No match", 0.0, (t1 - t0) * 1000.0)
        if use_protractor:
            score = 1.0 - best / (math.pi / 2.0)
        else:
            score = 1.0 - best / HALF_DIAGONAL
        return Result(self.multistrokes[best_index].name, max(0.0, score), (t1 - t0) * 1000.0)

    def add_gesture(self, name, strokes):
        """Add one example of a gesture. Several examples may share a name.
        Returns the number of examples with this name."""
        strokes = [list(s) for s in strokes if len(s) > 0]
        if len(strokes) == 0:
            raise ValueError("a gesture needs at least one stroke")
        if len(strokes) > MAX_STROKES:
            raise ValueError("a gesture is limited to %d strokes" % MAX_STROKES)
        self.multistrokes.append(Multistroke(name, self.use_bri, strokes))
        return len([m for m in self.multistrokes if m.name == name])

    def delete_gesture(self, name):
        """Remove every example of a gesture. Returns the new number of examples."""
        self.multistrokes = [m for m in self.multistrokes if m.name != name]
        return len(self.multistrokes)

    def delete_all(self):
        self.multistrokes = []

    def gesture_names(self):
        """Sorted dict name -> number of examples."""
        names = {}
        for m in self.multistrokes:
            names[m.name] = names.get(m.name, 0) + 1
        return dict(sorted(names.items()))

    def to_dict(self):
        """Raw strokes of every example, grouped by name (JSON friendly)."""
        data = {}
        for m in self.multistrokes:
            data.setdefault(m.name, []).append([[list(p) for p in s] for s in m.strokes])
        return data

    def from_dict(self, data):
        for name, examples in data.items():
            for strokes in examples:
                self.add_gesture(name, [[tuple(p) for p in s] for s in strokes])


#
# Private helper functions from here on down
#
def heap_permute(n, order, orders):
    """Heap's algorithm: every permutation of 'order' is appended to 'orders'."""
    if n == 1:
        orders.append(list(order))
    else:
        for i in range(n):
            heap_permute(n - 1, order, orders)
            if n % 2 == 1:  # swap 0, n-1
                order[0], order[n - 1] = order[n - 1], order[0]
            else:           # swap i, n-1
                order[i], order[n - 1] = order[n - 1], order[i]


def make_unistrokes(strokes, orders):
    """For each stroke order, build the 2^n combinations of stroke directions."""
    unistrokes = []
    for order in orders:
        for b in range(2 ** len(order)):  # use b's bits for stroke reversals
            unistroke = []
            for i in range(len(order)):
                stroke = strokes[order[i]]
                if (b >> i) & 1 == 1:     # is b's bit at index i on?
                    unistroke.extend(reversed(stroke))
                else:
                    unistroke.extend(stroke)
            unistrokes.append(unistroke)
    return unistrokes


def combine_strokes(strokes):
    points = []
    for stroke in strokes:
        points.extend((float(p[0]), float(p[1])) for p in stroke)
    return points


def resample(points, n):
    """Resample a path into n evenly spaced points."""
    interval = path_length(points) / (n - 1)
    d_acc = 0.0
    pts = list(points)
    new_points = [pts[0]]
    i = 1
    while i < len(pts):
        d = distance(pts[i - 1], pts[i])
        if interval > 0 and d_acc + d >= interval:
            qx = pts[i - 1][0] + ((interval - d_acc) / d) * (pts[i][0] - pts[i - 1][0])
            qy = pts[i - 1][1] + ((interval - d_acc) / d) * (pts[i][1] - pts[i - 1][1])
            q = (qx, qy)
            new_points.append(q)
            pts.insert(i, q)  # insert 'q' at position i in points s.t. 'q' will be the next i
            d_acc = 0.0
        else:
            d_acc += d
        i += 1
    # somtimes we fall a rounding-error short of adding the last point, so add it if so
    while len(new_points) < n:
        new_points.append(pts[-1])
    return new_points[:n]


def indicative_angle(points):
    c = centroid(points)
    return math.atan2(c[1] - points[0][1], c[0] - points[0][0])


def rotate_by(points, radians):
    """Rotate points around their centroid."""
    c = centroid(points)
    cos = math.cos(radians)
    sin = math.sin(radians)
    new_points = []
    for (x, y) in points:
        qx = (x - c[0]) * cos - (y - c[1]) * sin + c[0]
        qy = (x - c[0]) * sin + (y - c[1]) * cos + c[1]
        new_points.append((qx, qy))
    return new_points


def scale_dim_to(points, size, ratio_1d):
    """Scale to a square, uniformly if the gesture is 1D (a line)."""
    min_x, min_y, width, height = bounding_box(points)
    width = max(width, 1e-9)
    height = max(height, 1e-9)
    uniformly = min(width / height, height / width) <= ratio_1d
    new_points = []
    for (x, y) in points:
        qx = x * (size / max(width, height)) if uniformly else x * (size / width)
        qy = y * (size / max(width, height)) if uniformly else y * (size / height)
        new_points.append((qx, qy))
    return new_points


def translate_to(points, pt):
    """Translate points so that their centroid is at pt."""
    c = centroid(points)
    return [(x + pt[0] - c[0], y + pt[1] - c[1]) for (x, y) in points]


def vectorize(points, use_bounded_rotation_invariance):
    """Vector representation used by Protractor."""
    cos = 1.0
    sin = 0.0
    if use_bounded_rotation_invariance:
        i_angle = math.atan2(points[0][1], points[0][0])
        base_orientation = (math.pi / 4.0) * math.floor((i_angle + math.pi / 8.0) / (math.pi / 4.0))
        cos = math.cos(base_orientation - i_angle)
        sin = math.sin(base_orientation - i_angle)
    total = 0.0
    vector = []
    for (x, y) in points:
        new_x = x * cos - y * sin
        new_y = y * cos + x * sin
        vector.append(new_x)
        vector.append(new_y)
        total += new_x * new_x + new_y * new_y
    magnitude = math.sqrt(total) or 1.0
    return [v / magnitude for v in vector]


def optimal_cosine_distance(v1, v2):
    """Protractor: closed-form best rotation, returns an angle in [0, pi/2]."""
    a = 0.0
    b = 0.0
    for i in range(0, len(v1), 2):
        a += v1[i] * v2[i] + v1[i + 1] * v2[i + 1]
        b += v1[i] * v2[i + 1] - v1[i + 1] * v2[i]
    angle = math.atan(b / a) if a != 0 else math.pi / 2.0
    value = a * math.cos(angle) + b * math.sin(angle)
    return math.acos(max(-1.0, min(1.0, value)))


def distance_at_best_angle(points, template, a, b, threshold):
    """Golden section search of the rotation minimizing the path distance."""
    x1 = PHI * a + (1.0 - PHI) * b
    f1 = distance_at_angle(points, template, x1)
    x2 = (1.0 - PHI) * a + PHI * b
    f2 = distance_at_angle(points, template, x2)
    while abs(b - a) > threshold:
        if f1 < f2:
            b = x2
            x2 = x1
            f2 = f1
            x1 = PHI * a + (1.0 - PHI) * b
            f1 = distance_at_angle(points, template, x1)
        else:
            a = x1
            x1 = x2
            f1 = f2
            x2 = (1.0 - PHI) * a + PHI * b
            f2 = distance_at_angle(points, template, x2)
    return min(f1, f2)


def distance_at_angle(points, template, radians):
    new_points = rotate_by(points, radians)
    return path_distance(new_points, template.points)


def centroid(points):
    x = sum(p[0] for p in points) / len(points)
    y = sum(p[1] for p in points) / len(points)
    return (x, y)


def bounding_box(points):
    """Returns (min_x, min_y, width, height)."""
    min_x = min(p[0] for p in points)
    max_x = max(p[0] for p in points)
    min_y = min(p[1] for p in points)
    max_y = max(p[1] for p in points)
    return (min_x, min_y, max_x - min_x, max_y - min_y)


def path_distance(pts1, pts2):
    """Average distance between corresponding points in two paths."""
    n = min(len(pts1), len(pts2))
    d = 0.0
    for i in range(n):
        d += distance(pts1[i], pts2[i])
    return d / n


def path_length(points):
    d = 0.0
    for i in range(1, len(points)):
        d += distance(points[i - 1], points[i])
    return d


def distance(p1, p2):
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def angle_between_unit_vectors(v1, v2):
    n = v1[0] * v2[0] + v1[1] * v2[1]
    c = max(-1.0, min(1.0, n))  # ensure [-1,+1]
    return math.acos(c)  # arc cosine of the vector dot product


def calc_start_unit_vector(points, index):
    """Start direction of a gesture, from point 0 to point 'index'."""
    v = (points[index][0] - points[0][0], points[index][1] - points[0][1])
    length = math.hypot(v[0], v[1])
    if length == 0.0:
        return (1.0, 0.0)
    return (v[0] / length, v[1] / length)

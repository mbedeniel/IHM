"""Abstract base class shared by all palette shapes."""

import math
from abc import ABC, abstractmethod


class Forme(ABC):
    """Common interface for every drawable shape."""

    def __init__(self, p):
        self.origin = [p[0], p[1]]
        self.c = (127, 127, 127)

    def set_color(self, color):
        self.c = color

    def get_color(self):
        return self.c

    @abstractmethod
    def update(self, screen):
        """Draw the shape on the Pygame surface."""
        raise NotImplementedError

    def get_location(self):
        return tuple(self.origin)

    def set_location(self, p):
        self.origin = [p[0], p[1]]

    @abstractmethod
    def is_clicked(self, p):
        """Return True if point p is inside the shape."""
        raise NotImplementedError

    @staticmethod
    def distance(a, b):
        return math.hypot(b[0] - a[0], b[1] - a[1])

    @abstractmethod
    def perimetre(self):
        raise NotImplementedError

    @abstractmethod
    def aire(self):
        raise NotImplementedError

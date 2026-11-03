"""Rhombus (losange) shape."""

import math
import pygame

from Forme import Forme


class Losange(Forme):
    def __init__(self, p):
        super().__init__(p)
        self.set_location(p)

    def set_location(self, p):
        super().set_location(p)
        a = self.origin
        self.A = [a[0], a[1]]
        self.B = [a[0] + 40, a[1] + 60]
        self.C = [a[0], a[1] + 120]
        self.D = [a[0] - 40, a[1] + 60]

    def update(self, screen):
        pygame.draw.polygon(
            screen,
            self.c,
            [
                (int(self.A[0]), int(self.A[1])),
                (int(self.B[0]), int(self.B[1])),
                (int(self.C[0]), int(self.C[1])),
                (int(self.D[0]), int(self.D[1])),
            ],
        )

    def perimetre(self):
        AB = self.distance(self.A, self.B)
        BC = self.distance(self.B, self.C)
        CD = self.distance(self.C, self.D)
        DA = self.distance(self.D, self.A)
        return AB + BC + CD + DA

    def aire(self):
        AC = self.distance(self.A, self.C)
        BD = self.distance(self.B, self.D)
        return (AC * BD) / 2

    def _perimetre_triangle(self, i, j, k):
        return (
            self.distance(i, j)
            + self.distance(j, k)
            + self.distance(k, i)
        )

    def _aire_triangle(self, i, j, k):
        s = self._perimetre_triangle(i, j, k) / 2
        value = (
            s
            * (s - self.distance(i, j))
            * (s - self.distance(j, k))
            * (s - self.distance(k, i))
        )
        return math.sqrt(max(0.0, value))

    def is_clicked(self, m):
        # Same area-comparison principle as the original implementation.
        area_sum = (
            self._aire_triangle(self.A, m, self.D)
            + self._aire_triangle(self.A, m, self.B)
            + self._aire_triangle(self.B, m, self.C)
            + self._aire_triangle(self.C, m, self.D)
        )
        return round(area_sum) == round(self.aire())

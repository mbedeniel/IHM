"""Triangle shape."""

import math
import pygame

from Forme import Forme


class Triangle(Forme):
    def __init__(self, p):
        super().__init__(p)
        self.set_location(p)

    def set_location(self, p):
        super().set_location(p)
        a = self.origin
        self.A = [a[0], a[1]]
        self.B = [a[0] + 40, a[1] + 60]
        self.C = [a[0] - 40, a[1] + 60]

    def update(self, screen):
        pygame.draw.polygon(
            screen,
            self.c,
            [
                (int(self.A[0]), int(self.A[1])),
                (int(self.B[0]), int(self.B[1])),
                (int(self.C[0]), int(self.C[1])),
            ],
        )

    @staticmethod
    def _cross(u, v):
        return u[0] * v[1] - u[1] * v[0]

    def is_clicked(self, m):
        AB = [self.B[0] - self.A[0], self.B[1] - self.A[1]]
        AC = [self.C[0] - self.A[0], self.C[1] - self.A[1]]
        AM = [m[0] - self.A[0], m[1] - self.A[1]]

        BA = [self.A[0] - self.B[0], self.A[1] - self.B[1]]
        BC = [self.C[0] - self.B[0], self.C[1] - self.B[1]]
        BM = [m[0] - self.B[0], m[1] - self.B[1]]

        CA = [self.A[0] - self.C[0], self.A[1] - self.C[1]]
        CB = [self.B[0] - self.C[0], self.B[1] - self.C[1]]
        CM = [m[0] - self.C[0], m[1] - self.C[1]]

        return (
            self._cross(AB, AM) * self._cross(AM, AC) >= 0
            and self._cross(BA, BM) * self._cross(BM, BC) >= 0
            and self._cross(CA, CM) * self._cross(CM, CB) >= 0
        )

    def perimetre(self):
        AB = self.distance(self.A, self.B)
        AC = self.distance(self.A, self.C)
        BC = self.distance(self.B, self.C)
        return AB + AC + BC

    def aire(self):
        s = self.perimetre() / 2
        value = (
            s
            * (s - self.distance(self.B, self.C))
            * (s - self.distance(self.A, self.C))
            * (s - self.distance(self.A, self.B))
        )
        return math.sqrt(max(0.0, value))

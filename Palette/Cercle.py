"""Circle shape."""

import math
import pygame

from Forme import Forme


class Cercle(Forme):
    def __init__(self, p):
        super().__init__(p)
        # Kept from the original implementation: drawing uses rayon // 2.
        self.rayon = 80

    def update(self, screen):
        pygame.draw.circle(
            screen,
            self.c,
            (int(self.origin[0]), int(self.origin[1])),
            self.rayon // 2,
        )

    def is_clicked(self, p):
        return self.distance(self.origin, p) <= self.rayon / 2

    def perimetre(self):
        return 2 * math.pi * self.rayon

    def aire(self):
        return math.pi * self.rayon * self.rayon

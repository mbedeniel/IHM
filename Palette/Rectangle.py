"""Square/rectangle shape."""

import pygame

from Forme import Forme


class Rectangle(Forme):
    def __init__(self, p):
        super().__init__(p)
        self.longueur = 60

    def update(self, screen):
        pygame.draw.rect(
            screen,
            self.c,
            pygame.Rect(
                int(self.origin[0]),
                int(self.origin[1]),
                self.longueur,
                self.longueur,
            ),
        )

    def is_clicked(self, p):
        x, y = p
        x0, y0 = self.origin
        return (
            x > x0
            and x < x0 + self.longueur
            and y > y0
            and y < y0 + self.longueur
        )

    def perimetre(self):
        return self.longueur * 4

    def aire(self):
        return self.longueur * self.longueur

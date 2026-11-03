"""Main Pygame logic and Ivy publisher for Palette multimodale."""

import random

import pygame

from ivy.std_api import IvyInit, IvyStart, IvySendMsg, IvyStop

from Cercle import Cercle
from Losange import Losange
from Rectangle import Rectangle
from Triangle import Triangle
from FSM import FSM

# ---------------------------------------------------------------------------
# Pygame application settings
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 800, 600
BG = (255, 255, 255)
BLACK = (0, 0, 0)
IVY_AGENT_NAME = "Palette multimodale"
IVY_MESSAGE_PREFIX = "PALETTE_INTERACTION"


class Palette:
    def __init__(self):
        self.screen = None
        self.font = None
        self.clock = pygame.time.Clock()
        self.formes = []
        self.mae = FSM.INITIAL
        self.indice_forme = -1
        self.running = True

    def forme_sous_le_curseur(self, position):
        """Return the topmost shape under the cursor, or None."""
        # Shapes are drawn in list order: the last one is visually on top.
        for forme in reversed(self.formes):
            if forme.is_clicked(position):
                return forme
        return None

    def envoyer_etat_curseur(self, position):
        """Send cursor position, hovered shape type and RGB color through Ivy.

        Wire format:
          PALETTE_INTERACTION forme=<type|NONE> couleur=<R,G,B|NONE> x=<x> y=<y>

        Ivy messages are text; the Python shape instance itself cannot be sent
        as an object. Its class name is used to identify the shape instead.
        """
        forme = self.forme_sous_le_curseur(position)
        if forme is None:
            nom_forme = "NONE"
            couleur = "NONE"
        else:
            nom_forme = type(forme).__name__
            couleur = ",".join(str(channel) for channel in forme.get_color())

        x, y = int(position[0]), int(position[1])
        IvySendMsg(
            f"{IVY_MESSAGE_PREFIX} forme={nom_forme} "
            f"couleur={couleur} x={x} y={y}"
        )

    def affiche(self):
        self.screen.fill(BG)
        for forme in self.formes:
            forme.update(self.screen)

    def draw_initial_screen(self):
        self.screen.fill(BG)
        lines = [
            "Etat initial : c(cercle), l(losange), r(rectangle), t(triangle)",
            "m + clic : sélectionner un objet à déplacer, puis cliquer sa destination",
            "Cliquer sur une forme pour changer sa couleur aléatoirement",
        ]
        for i, line in enumerate(lines):
            text_surface = self.font.render(line, True, BLACK)
            self.screen.blit(text_surface, (30, 50 + 30 * i))

    def traiter_clic_gauche(self, position):
        if self.mae == FSM.AFFICHER_FORMES:
            forme = self.forme_sous_le_curseur(position)
            if forme is not None:
                forme.set_color(
                    (
                        random.randrange(256),
                        random.randrange(256),
                        random.randrange(256),
                    )
                )

        elif self.mae == FSM.DEPLACER_FORMES_SELECTION:
            self.indice_forme = -1
            # Find the topmost shape, matching the visual draw order.
            for i in range(len(self.formes) - 1, -1, -1):
                if self.formes[i].is_clicked(position):
                    self.indice_forme = i
                    break

            if self.indice_forme == -1:
                self.mae = FSM.AFFICHER_FORMES
            else:
                self.mae = FSM.DEPLACER_FORMES_DESTINATION

        elif self.mae == FSM.DEPLACER_FORMES_DESTINATION:
            if self.indice_forme != -1:
                self.formes[self.indice_forme].set_location(position)
            self.indice_forme = -1
            self.mae = FSM.AFFICHER_FORMES

    def traiter_touche(self, key, position):
        if key == pygame.K_r:
            self.formes.append(Rectangle(position))
            self.mae = FSM.AFFICHER_FORMES
        elif key == pygame.K_c:
            self.formes.append(Cercle(position))
            self.mae = FSM.AFFICHER_FORMES
        elif key == pygame.K_t:
            self.formes.append(Triangle(position))
            self.mae = FSM.AFFICHER_FORMES
        elif key == pygame.K_l:
            self.formes.append(Losange(position))
            self.mae = FSM.AFFICHER_FORMES
        elif key == pygame.K_m:
            self.mae = FSM.DEPLACER_FORMES_SELECTION

    def run(self):
        pygame.init()
        self.screen = pygame.display.set_mode(
            (WIDTH, HEIGHT), pygame.RESIZABLE
        )
        pygame.display.set_caption("Palette multimodale")

        # The icon is optional; the application can run without it.
        try:
            icon = pygame.image.load("Palette.jpg")
            pygame.display.set_icon(icon)
        except (pygame.error, FileNotFoundError):
            pass

        self.font = pygame.font.Font(None, 24)

        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                    continue

                if event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:
                        self.traiter_clic_gauche(event.pos)
                    # Publish after processing, to report the resulting state.
                    self.envoyer_etat_curseur(event.pos)

                elif event.type == pygame.MOUSEMOTION:
                    self.envoyer_etat_curseur(event.pos)

                elif event.type == pygame.KEYDOWN:
                    position = pygame.mouse.get_pos()
                    self.traiter_touche(event.key, position)
                    self.envoyer_etat_curseur(position)

            if self.mae == FSM.INITIAL:
                self.draw_initial_screen()
            else:
                self.affiche()

            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()


def main():
    # Ivy is initialized once, before any messages are sent.
    IvyInit(IVY_AGENT_NAME)
    IvyStart()
    try:
        Palette().run()
    finally:
        pygame.quit()
        IvyStop()


if __name__ == "__main__":
    main()

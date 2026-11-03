"""Drawing palette without any button, driven by the fusion engine over Ivy.

Reuses the shape classes of ../Palette. Every left click is published with
the shapes under the cursor (topmost first) so that the fusion engine can
resolve "ce rectangle", "ici" and "de cette couleur":

  out: PALETTE_CLICK x=<x> y=<y> formes=<id:TYPE:COLOUR,...|NONE>
       PALETTE_DONE <CREATE|MOVE|DELETE|COLOR> id=<id>
  in : PALETTE_CMD CREATE forme=<TYPE> x=<x> y=<y> couleur=<COLOUR>
       PALETTE_CMD MOVE id=<id> x=<x> y=<y>
       PALETTE_CMD DELETE id=<id>
       PALETTE_CMD COLOR id=<id> couleur=<COLOUR>
       PALETTE_CMD CLEAR
       PALETTE_CMD FEEDBACK texte=<text>     shown in the status bar
       PALETTE_CMD STATE texte=<text>        fusion engine state (debug line)
"""

import os
import queue
import sys

import pygame
from ivy.std_api import IvyBindMsg, IvyInit, IvySendMsg, IvyStart, IvyStop

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Palette"))
from Cercle import Cercle      # noqa: E402
from Losange import Losange    # noqa: E402
from Rectangle import Rectangle  # noqa: E402
from Triangle import Triangle  # noqa: E402

from vocabulaire import COULEURS, COULEUR_DEFAUT, IVY_BUS, RGB_DEFAUT  # noqa: E402

WIDTH, HEIGHT = 800, 600
BG = (255, 255, 255)
BLACK = (0, 0, 0)
STATUS_BG = (235, 235, 235)
IVY_AGENT_NAME = "PaletteFusion"

CLASSES = {"RECTANGLE": Rectangle, "CIRCLE": Cercle, "TRIANGLE": Triangle, "DIAMOND": Losange}
# Origin offset so that the shape is centred on the designated point.
DECALAGES = {"RECTANGLE": (-30, -30), "CIRCLE": (0, 0), "TRIANGLE": (0, -40), "DIAMOND": (0, -60)}

CLIC_VISIBLE_MS = 600


class PaletteFusion:
    def __init__(self):
        self.screen = None
        self.font = None
        self.font_small = None
        self.clock = pygame.time.Clock()
        self.formes = []              # drawing order: last one is on top
        self.prochain_id = 1
        self.commandes = queue.Queue()  # filled by Ivy threads, read by the pygame loop
        self.feedback = "Dites une commande : « créer un rectangle rouge ici », « déplacer ce cercle ici »..."
        self.etat_moteur = ""
        self.clics = []               # (x, y, ticks) for a short visual echo
        self.running = True

    # ------------------------------------------------------------------
    # Ivy callbacks (other thread): only enqueue
    # ------------------------------------------------------------------
    def bind(self):
        bindings = {
            "CREATE": r"^PALETTE_CMD CREATE forme=(\S+) x=(-?\d+) y=(-?\d+) couleur=(\S+)",
            "MOVE": r"^PALETTE_CMD MOVE id=(\d+) x=(-?\d+) y=(-?\d+)",
            "DELETE": r"^PALETTE_CMD DELETE id=(\d+)",
            "COLOR": r"^PALETTE_CMD COLOR id=(\d+) couleur=(\S+)",
            "CLEAR": r"^PALETTE_CMD CLEAR()",
            "FEEDBACK": r"^PALETTE_CMD FEEDBACK texte=(.*)",
            "STATE": r"^PALETTE_CMD STATE texte=(.*)",
        }
        for nom, regexp in bindings.items():
            IvyBindMsg(lambda agent, *args, nom=nom: self.commandes.put((nom, args)), regexp)

    # ------------------------------------------------------------------
    # Shapes
    # ------------------------------------------------------------------
    def chercher(self, ident):
        for forme in self.formes:
            if forme.ident == ident:
                return forme
        return None

    def placer(self, forme, x, y):
        dx, dy = DECALAGES[forme.type_forme]
        forme.set_location((x + dx, y + dy))

    def colorier(self, forme, couleur):
        forme.nom_couleur = couleur if couleur in COULEURS else COULEUR_DEFAUT
        forme.set_color(COULEURS.get(couleur, RGB_DEFAUT))

    def executer(self, nom, args):
        if nom == "CREATE":
            type_forme, x, y, couleur = args
            if type_forme not in CLASSES:
                return
            forme = CLASSES[type_forme]((int(x), int(y)))
            forme.ident = self.prochain_id
            forme.type_forme = type_forme
            self.prochain_id += 1
            self.placer(forme, int(x), int(y))
            self.colorier(forme, couleur)
            self.formes.append(forme)
            IvySendMsg("PALETTE_DONE CREATE id=%d" % forme.ident)
        elif nom == "MOVE":
            forme = self.chercher(int(args[0]))
            if forme is not None:
                self.placer(forme, int(args[1]), int(args[2]))
                # A moved shape comes to the front.
                self.formes.remove(forme)
                self.formes.append(forme)
                IvySendMsg("PALETTE_DONE MOVE id=%d" % forme.ident)
        elif nom == "DELETE":
            forme = self.chercher(int(args[0]))
            if forme is not None:
                self.formes.remove(forme)
                IvySendMsg("PALETTE_DONE DELETE id=%d" % forme.ident)
        elif nom == "COLOR":
            forme = self.chercher(int(args[0]))
            if forme is not None:
                self.colorier(forme, args[1])
                IvySendMsg("PALETTE_DONE COLOR id=%d" % forme.ident)
        elif nom == "CLEAR":
            self.formes = []
        elif nom == "FEEDBACK":
            self.feedback = args[0]
        elif nom == "STATE":
            self.etat_moteur = args[0]

    def formes_sous_le_curseur(self, position):
        """Shapes under the cursor, topmost first."""
        return [f for f in reversed(self.formes) if f.is_clicked(position)]

    def envoyer_clic(self, position):
        formes = self.formes_sous_le_curseur(position)
        description = ",".join("%d:%s:%s" % (f.ident, f.type_forme, f.nom_couleur) for f in formes) or "NONE"
        IvySendMsg("PALETTE_CLICK x=%d y=%d formes=%s" % (position[0], position[1], description))
        self.clics.append((position[0], position[1], pygame.time.get_ticks()))

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------
    def affiche(self):
        self.screen.fill(BG)
        for forme in self.formes:
            forme.update(self.screen)

        maintenant = pygame.time.get_ticks()
        self.clics = [c for c in self.clics if maintenant - c[2] < CLIC_VISIBLE_MS]
        for x, y, t in self.clics:
            rayon = 6 + (maintenant - t) // 30
            pygame.draw.circle(self.screen, BLACK, (x, y), rayon, 2)

        largeur, hauteur = self.screen.get_size()
        pygame.draw.rect(self.screen, STATUS_BG, pygame.Rect(0, hauteur - 48, largeur, 48))
        self.screen.blit(self.font.render(self.feedback, True, BLACK), (10, hauteur - 44))
        self.screen.blit(self.font_small.render(self.etat_moteur[:140], True, (90, 90, 90)), (10, hauteur - 20))

    def run(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption("Palette multimodale - fusion")
        self.font = pygame.font.Font(None, 24)
        self.font_small = pygame.font.Font(None, 18)

        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.envoyer_clic(event.pos)

            while not self.commandes.empty():
                self.executer(*self.commandes.get())

            self.affiche()
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()


def main():
    palette = PaletteFusion()
    IvyInit(IVY_AGENT_NAME, "%s is ready" % IVY_AGENT_NAME)
    palette.bind()
    IvyStart(IVY_BUS)
    try:
        palette.run()
    finally:
        pygame.quit()
        IvyStop()


if __name__ == "__main__":
    main()

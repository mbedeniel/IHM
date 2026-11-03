"""Multimodal fusion engine ("put that there") - Ivy agent.

Inputs (Ivy):
  sra5 Parsed=<fields> Confidence=<c> ...                 speech (sra5 or simulator)
  NDollarIvy Template=<name> Confidence=<c> Strokes=<n>   gesture ($N)
  OneDollarIvy Recognized=<name> Confidence=<c>           gesture ($1, Python version)
  PALETTE_CLICK x=<x> y=<y> formes=<id:TYPE:COLOUR,...|NONE>  pointing

Outputs (Ivy):
  PALETTE_CMD CREATE forme=<TYPE> x=<x> y=<y> couleur=<COLOUR>
  PALETTE_CMD MOVE id=<id> x=<x> y=<y>
  PALETTE_CMD DELETE id=<id>
  PALETTE_CMD FEEDBACK texte=<text>
  ppilot5 Say="<text>"                                   speech synthesis

Dialogue controller (see RAPPORT.md for the automaton and the matrix):

  ATTENTE ──info──> COLLECTE ──complete──> PRET ──grace timeout──> execute, ATTENTE
                      │  ^                   │
          deictic     v  │ click             │ new deictic
                   ATTENTE_CLIC <────────────┘
  COLLECTE / ATTENTE_CLIC ──global timeout──> abandon, ATTENTE
  any state ──"annuler"──> ATTENTE
"""

import queue
import random
import time
from collections import deque
from enum import Enum, auto

from ivy.std_api import IvyBindMsg, IvyInit, IvySendMsg, IvyStart, IvyStop

from commande import COULEUR, GESTE, LIEU, OBJET, PAROLE, Clic, CommandeMultimodale
from vocabulaire import (CANCEL, CREATE, DELETE, GESTES, IVY_BUS, MOVE, NOMS_COULEURS, NOMS_FORMES,
                         THERE, THIS, THIS_COLOR, lire_confiance, parse_sra5)

IVY_AGENT_NAME = "MoteurFusion"
TTS_AGENT = "ppilot5"

GRACE_S = 2.0            # wait for optional info (colour, position) once complete
TIMEOUT_S = 8.0          # abandon an incomplete command after this silence
FENETRE_CLIC_S = 4.0     # a click may come before the speech that designates it
SEUIL_PAROLE = 0.5
SEUIL_GESTE = 0.7
MONOMODAL_INTERDIT = True  # lab constraint: no command with a single modality

ZONE_PALETTE = (80, 80, 720, 520)  # random position when none is designated


class Etat(Enum):
    ATTENTE = auto()        # nothing received
    COLLECTE = auto()       # filling the command, nothing to point at
    ATTENTE_CLIC = auto()   # a designation ("ici", "ce", "de cette couleur") waits for a click
    PRET = auto()           # complete, waiting a little for optional information


class MoteurFusion:

    def __init__(self, envoyer=IvySendMsg, horloge=time.monotonic, journal=print):
        self.envoyer = envoyer
        self.horloge = horloge
        self.journal = journal
        self.etat = Etat.ATTENTE
        self.commande = CommandeMultimodale()
        self.clics = deque()          # clicks not given to a designation yet
        self.evenements = queue.Queue()
        self.echeance_grace = None
        self.echeance_timeout = None
        self.actif = True

    # ------------------------------------------------------------------
    # Ivy callbacks: only enqueue, the automaton runs in one thread
    # ------------------------------------------------------------------
    def on_sra5(self, agent, parsed, confiance):
        self.evenements.put(("PAROLE", parse_sra5(parsed), lire_confiance(confiance)))

    def on_ndollar(self, agent, nom, confiance, *_):
        self.evenements.put(("GESTE", nom, lire_confiance(confiance)))

    def on_onedollar(self, agent, nom, confiance):
        self.evenements.put(("GESTE", nom, lire_confiance(confiance)))

    def on_clic(self, agent, x, y, formes):
        liste = []
        if formes != "NONE":
            for f in formes.split(","):
                ident, type_forme, couleur = f.split(":")
                liste.append((int(ident), type_forme, couleur))
        self.evenements.put(("CLIC", Clic(int(x), int(y), liste)))

    def boucle(self):
        while self.actif:
            try:
                self.traiter(self.evenements.get(timeout=0.05))
            except queue.Empty:
                pass
            self.verifier_echeances()

    # ------------------------------------------------------------------
    # Automaton
    # ------------------------------------------------------------------
    def traiter(self, evenement):
        nature = evenement[0]

        if nature == "CLIC":
            clic = evenement[1]
            clic.t = self.horloge()
            if self.etat == Etat.ATTENTE_CLIC:
                self.commande.attribuer_clic(clic)
                self.evaluer()
            else:
                # ATTENTE, COLLECTE, PRET: the designation may still come (speech is late)
                self.clics.append(clic)
            return

        if nature == "PAROLE":
            champs, confiance = evenement[1], evenement[2]
            if confiance < SEUIL_PAROLE:
                self.feedback("Je n'ai pas compris, pouvez-vous répéter ?")
                return
            infos = self.infos_parole(champs)
        else:
            nom, confiance = evenement[1], evenement[2]
            if nom.lower() not in GESTES or confiance < SEUIL_GESTE:
                self.feedback("Geste non reconnu")
                return
            champ, valeur = GESTES[nom.lower()]
            infos = [(champ, valeur, GESTE)]

        if not infos:
            return
        if ("action", CANCEL, PAROLE) in infos:
            self.feedback("Commande annulée")
            self.reinitialiser()
            return

        nouvelle_action = next((v for c, v, _ in infos if c == "action"), None)
        if nouvelle_action is not None and self.commande.action not in (None, nouvelle_action):
            if self.etat == Etat.PRET:
                self.executer()       # the previous command was complete
            else:
                self.feedback("Commande précédente abandonnée")
                self.reinitialiser()

        for champ, valeur, modalite in infos:
            self.appliquer(champ, valeur, modalite)
        self.donner_clics_en_attente()
        self.evaluer()

    def infos_parole(self, champs):
        """Speech fields -> ordered (field, value, modality) list."""
        infos = []
        if champs["action"]:
            infos.append(("action", champs["action"], PAROLE))
        if champs["where"] == THIS:
            infos.append(("where", THIS, PAROLE))
        if champs["form"]:
            infos.append(("form", champs["form"], PAROLE))
        couleur = ("color", champs["color"], PAROLE) if champs["color"] else None
        lieu = ("localisation", THERE, PAROLE) if champs["localisation"] == THERE else None
        suite = [lieu, couleur] if champs["order"] == "LC" else [couleur, lieu]
        infos.extend(i for i in suite if i is not None)
        return infos

    def appliquer(self, champ, valeur, modalite):
        c = self.commande
        if champ == "action":
            c.set_action(valeur, modalite)
        elif champ == "where":
            if c.action != CREATE:
                c.ajouter_designation(OBJET, modalite)
        elif champ == "form":
            c.set_forme(valeur, modalite)
        elif champ == "color":
            if valeur == THIS_COLOR:
                c.ajouter_designation(COULEUR, modalite)
            else:
                c.set_couleur(valeur, modalite)
        elif champ == "localisation":
            c.ajouter_designation(LIEU, modalite)

    def donner_clics_en_attente(self):
        """Recent clicks made before their designation was spoken, oldest first."""
        maintenant = self.horloge()
        while self.clics and self.commande.designations_en_attente():
            clic = self.clics.popleft()
            if maintenant - clic.t <= FENETRE_CLIC_S:
                self.commande.attribuer_clic(clic)

    def evaluer(self):
        """Next state from the content of the command."""
        maintenant = self.horloge()
        self.echeance_timeout = maintenant + TIMEOUT_S
        if self.commande.designations_en_attente():
            self.etat = Etat.ATTENTE_CLIC
        elif self.commande.est_complete():
            self.etat = Etat.PRET
            self.echeance_grace = maintenant + GRACE_S
        else:
            self.etat = Etat.COLLECTE
        self.afficher()

    def verifier_echeances(self):
        maintenant = self.horloge()
        while self.clics and maintenant - self.clics[0].t > FENETRE_CLIC_S:
            self.clics.popleft()
        if self.etat == Etat.PRET and maintenant >= self.echeance_grace:
            self.executer()
        elif self.etat in (Etat.COLLECTE, Etat.ATTENTE_CLIC) and maintenant >= self.echeance_timeout:
            manque = self.commande.manque()
            self.feedback("Commande incomplète (%s manquant), abandon" % manque)
            self.reinitialiser()

    def reinitialiser(self):
        self.commande.reinitialiser()
        self.clics.clear()
        self.etat = Etat.ATTENTE
        self.echeance_grace = None
        self.echeance_timeout = None
        self.afficher()

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def executer(self):
        c = self.commande
        self.journal("EXECUTE %s" % c)
        if MONOMODAL_INTERDIT and not c.est_multimodale():
            self.feedback("Commande monomodale refusée : complétez par un geste ou un pointage")
        elif c.action == CREATE:
            self.executer_creation(c)
        elif c.action == MOVE:
            objet = self.objet_ou_erreur(c)
            if objet is not None:
                x, y = c.position()
                self.envoyer("PALETTE_CMD MOVE id=%d x=%d y=%d" % (objet[0], x, y))
                self.feedback("Je déplace le %s" % self.decrire(objet[1], objet[2]))
        elif c.action == DELETE:
            objet = self.objet_ou_erreur(c)
            if objet is not None:
                self.envoyer("PALETTE_CMD DELETE id=%d" % objet[0])
                self.feedback("Je supprime le %s" % self.decrire(objet[1], objet[2]))
        self.reinitialiser()

    def executer_creation(self, c):
        couleur = c.couleur_finale()
        if couleur is None:
            self.feedback("Il n'y a pas de forme à cet endroit pour choisir la couleur")
            return
        position = c.position()
        if position is None:
            x0, y0, x1, y1 = ZONE_PALETTE
            position = (random.randint(x0, x1), random.randint(y0, y1))
        self.envoyer("PALETTE_CMD CREATE forme=%s x=%d y=%d couleur=%s" % (c.forme, position[0], position[1], couleur))
        self.feedback("Je crée un %s" % self.decrire(c.forme, couleur))

    def objet_ou_erreur(self, c):
        objet = c.objet_designe()
        if objet is None:
            self.feedback("Je ne trouve pas de %s à cet endroit" % self.decrire(c.forme, c.couleur, "forme"))
        return objet

    @staticmethod
    def decrire(forme, couleur, defaut="forme"):
        texte = NOMS_FORMES.get(forme, defaut)
        if couleur in NOMS_COULEURS:
            texte += " " + NOMS_COULEURS[couleur]
        return texte

    # ------------------------------------------------------------------
    # Feedback
    # ------------------------------------------------------------------
    def feedback(self, texte):
        self.journal("> " + texte)
        self.envoyer('%s Say="%s"' % (TTS_AGENT, texte))
        self.envoyer("PALETTE_CMD FEEDBACK texte=%s" % texte)

    def afficher(self):
        texte = "[%s] %s" % (self.etat.name, self.commande)
        self.journal(texte)
        self.envoyer("PALETTE_CMD STATE texte=%s" % texte)


def main():
    moteur = MoteurFusion()
    IvyInit(IVY_AGENT_NAME, "%s is ready" % IVY_AGENT_NAME)
    IvyBindMsg(moteur.on_sra5, r"^sra5 Parsed=(.*?) Confidence=([0-9.,']+)")
    IvyBindMsg(moteur.on_ndollar, r"^NDollarIvy Template=(\S+) Confidence=([0-9.,]+)")
    IvyBindMsg(moteur.on_onedollar, r"^OneDollarIvy Recognized=(\S+) Confidence=([0-9.,]+)")
    IvyBindMsg(moteur.on_clic, r"^PALETTE_CLICK x=(-?\d+) y=(-?\d+) formes=(\S+)")
    IvyStart(IVY_BUS)
    print("Fusion engine ready on %s (Ctrl+C to stop)" % IVY_BUS)
    try:
        moteur.boucle()
    except KeyboardInterrupt:
        pass
    finally:
        moteur.actif = False
        IvyStop()


if __name__ == "__main__":
    main()

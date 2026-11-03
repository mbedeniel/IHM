"""Fusion data structure: the multimodal command being built.

It is filled as speech, gesture and pointing events arrive, in any order,
then read by the fusion engine to decide when the command is complete and
which palette message to send. It is reset after each execution, after a
cancellation, or when the command times out.
"""

from dataclasses import dataclass, field

from vocabulaire import CREATE, DELETE, MOVE, COULEUR_DEFAUT

# Modalities
PAROLE, GESTE, POINTAGE = "parole", "geste", "pointage"

# Roles of a deictic designation, completed by a click on the palette
OBJET = "OBJET"      # "ce rectangle", "ça"       -> the shape to act on
COULEUR = "COULEUR"  # "de cette couleur"         -> colour of the clicked shape
LIEU = "LIEU"        # "ici"                      -> a position


@dataclass
class Clic:
    x: int
    y: int
    formes: list          # [(id, type, colour)] under the cursor, topmost first
    t: float = 0.0


@dataclass
class Designation:
    role: str
    clic: Clic = None


@dataclass
class CommandeMultimodale:
    action: str = None
    forme: str = None
    couleur: str = None               # RED / GREEN / BLUE, named by speech
    designations: list = field(default_factory=list)
    modalites: set = field(default_factory=set)

    def reinitialiser(self):
        self.__init__()

    def est_vide(self):
        return self.action is None and self.forme is None and self.couleur is None and not self.designations

    # ------------------------------------------------------------------
    # Filling
    # ------------------------------------------------------------------
    def set_action(self, action, modalite):
        self.action = action
        self.modalites.add(modalite)
        if action in (MOVE, DELETE):
            # Acting on an existing shape always needs it to be designated.
            self.ajouter_designation(OBJET, modalite, en_tete=True)
        else:
            self.designations = [d for d in self.designations if d.role != OBJET]

    def set_forme(self, forme, modalite):
        self.forme = forme
        self.modalites.add(modalite)

    def set_couleur(self, couleur, modalite):
        self.couleur = couleur
        self.modalites.add(modalite)

    def ajouter_designation(self, role, modalite, en_tete=False):
        self.modalites.add(modalite)
        if any(d.role == role for d in self.designations):
            return
        if en_tete:
            self.designations.insert(0, Designation(role))
        else:
            self.designations.append(Designation(role))

    def designations_en_attente(self):
        return [d for d in self.designations if d.clic is None]

    def attribuer_clic(self, clic):
        """Give the click to the first designation waiting for one."""
        en_attente = self.designations_en_attente()
        if not en_attente:
            return False
        en_attente[0].clic = clic
        self.modalites.add(POINTAGE)
        return True

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------
    def designation(self, role):
        for d in self.designations:
            if d.role == role:
                return d
        return None

    def manque(self):
        """What is still missing, or None if the command can be executed."""
        if self.action is None:
            return "action"
        if self.designations_en_attente():
            return "pointage"
        if self.action == CREATE and self.forme is None:
            return "forme"
        if self.action == MOVE and self.designation(LIEU) is None:
            return "destination"
        return None

    def est_complete(self):
        return self.manque() is None

    def est_multimodale(self):
        return len(self.modalites) >= 2

    def objet_designe(self):
        """(id, type, colour) of the designated shape matching the type and
        colour already given (colour removes the ambiguity), or None."""
        d = self.designation(OBJET)
        if d is None or d.clic is None:
            return None
        for forme in d.clic.formes:  # topmost first
            _, type_forme, couleur = forme
            if self.forme is not None and type_forme != self.forme:
                continue
            if self.couleur is not None and couleur != self.couleur:
                continue
            return forme
        return None

    def couleur_finale(self):
        """Named colour, colour of the shape designated by "de cette couleur",
        or the default one. None if the designation points to no shape."""
        d = self.designation(COULEUR)
        if d is not None:
            return d.clic.formes[0][2] if d.clic.formes else None
        return self.couleur or COULEUR_DEFAUT

    def position(self):
        d = self.designation(LIEU)
        return (d.clic.x, d.clic.y) if d is not None and d.clic is not None else None

    def __str__(self):
        roles = " ".join("%s%s" % (d.role.lower(), "" if d.clic is None else "@(%d,%d)" % (d.clic.x, d.clic.y))
                         for d in self.designations)
        return "action=%s forme=%s couleur=%s designations=[%s] modalites=%s" % (
            self.action, self.forme, self.couleur, roles, "+".join(sorted(self.modalites)) or "-")

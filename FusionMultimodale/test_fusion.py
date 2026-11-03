"""Scenario tests of the fusion engine, without Ivy (fake clock and bus).

Run: python test_fusion.py
"""

from commande import Clic
from moteur_fusion import GRACE_S, TIMEOUT_S, Etat, MoteurFusion
from vocabulaire import formater_sra5, parse_phrase, parse_sra5


class Banc:
    """Drives the engine like the Ivy callbacks would."""

    def __init__(self):
        self.t = 0.0
        self.envoyes = []
        self.moteur = MoteurFusion(envoyer=self.envoyes.append, horloge=lambda: self.t, journal=lambda _: None)

    def attendre(self, secondes):
        self.t += secondes
        self.moteur.verifier_echeances()

    def dire(self, phrase, confiance=0.9):
        message = formater_sra5(parse_phrase(phrase), confiance)
        parsed, conf = message[len("sra5 Parsed="):].split(" Confidence=")
        self.moteur.traiter(("PAROLE", parse_sra5(parsed), float(conf.split()[0].replace(",", "."))))

    def geste(self, nom, confiance=0.9):
        self.moteur.traiter(("GESTE", nom, confiance))

    def clic(self, x, y, formes=()):
        self.moteur.traiter(("CLIC", Clic(x, y, list(formes))))

    def palette(self):
        return [m for m in self.envoyes if m.startswith("PALETTE_CMD") and " FEEDBACK " not in m
                and " STATE " not in m]

    def feedbacks(self):
        return [m for m in self.envoyes if m.startswith("PALETTE_CMD FEEDBACK")]


def test_creer_geste_puis_couleur_et_ici():
    b = Banc()
    b.dire("créer")
    b.geste("rectangle")
    assert b.moteur.etat == Etat.PRET          # complete, still open for options
    b.dire("rouge")
    b.dire("ici")
    assert b.moteur.etat == Etat.ATTENTE_CLIC
    b.clic(300, 200)
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == ["PALETTE_CMD CREATE forme=RECTANGLE x=300 y=200 couleur=RED"], b.envoyes


def test_clic_avant_la_parole_et_ordre_lieu_couleur():
    # "créer un cercle ici de cette couleur": sra5 answers after both clicks.
    b = Banc()
    b.clic(100, 100)                                   # ici (empty place)
    b.clic(400, 300, [(7, "TRIANGLE", "BLUE")])        # de cette couleur
    b.dire("créer un cercle ici de cette couleur")
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == ["PALETTE_CMD CREATE forme=CIRCLE x=100 y=100 couleur=BLUE"], b.envoyes


def test_ordre_couleur_puis_lieu():
    b = Banc()
    b.clic(400, 300, [(7, "TRIANGLE", "GREEN")])
    b.clic(150, 120)
    b.dire("créer un losange de cette couleur ici")
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == ["PALETTE_CMD CREATE forme=DIAMOND x=150 y=120 couleur=GREEN"], b.envoyes


def test_monomodal_refuse():
    b = Banc()
    b.dire("créer un rectangle rouge")
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == []
    assert "monomodale" in b.feedbacks()[-1]


def test_deplacer_geste_avec_desambiguisation_couleur():
    b = Banc()
    b.geste("deplacer")
    b.dire("ce rectangle rouge")
    assert b.moteur.etat == Etat.ATTENTE_CLIC
    b.clic(200, 200, [(2, "RECTANGLE", "BLUE"), (1, "RECTANGLE", "RED")])  # two rectangles there
    assert b.moteur.etat == Etat.COLLECTE    # destination still missing
    b.dire("ici")
    b.clic(500, 400)
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == ["PALETTE_CMD MOVE id=1 x=500 y=400"], b.envoyes


def test_mets_ca_ici():
    b = Banc()
    b.clic(200, 200, [(3, "CIRCLE", "GRAY")])
    b.clic(600, 100)
    b.dire("mets ça ici")
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == ["PALETTE_CMD MOVE id=3 x=600 y=100"], b.envoyes


def test_objet_introuvable():
    b = Banc()
    b.dire("déplacer ce triangle")
    b.clic(200, 200, [(3, "CIRCLE", "GRAY")])
    b.dire("ici")
    b.clic(10, 10)
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == []
    assert "ne trouve pas" in b.feedbacks()[-1]


def test_supprimer_par_geste():
    b = Banc()
    b.geste("supprimer")
    b.clic(50, 50, [(4, "DIAMOND", "RED")])
    b.attendre(GRACE_S + 0.1)
    assert b.palette() == ["PALETTE_CMD DELETE id=4"], b.envoyes


def test_timeout_commande_incomplete():
    b = Banc()
    b.dire("créer")
    assert b.moteur.etat == Etat.COLLECTE
    b.attendre(TIMEOUT_S + 0.1)
    assert b.moteur.etat == Etat.ATTENTE
    assert "incomplète" in b.feedbacks()[-1]


def test_annuler_et_confiance_basse():
    b = Banc()
    b.dire("créer un cercle ici")
    b.dire("annuler")
    assert b.moteur.etat == Etat.ATTENTE
    b.dire("créer", confiance=0.2)
    assert b.moteur.etat == Etat.ATTENTE


def test_clic_trop_ancien_ignore():
    b = Banc()
    b.clic(100, 100)
    b.attendre(5.0)
    b.dire("créer un cercle ici")
    assert b.moteur.etat == Etat.ATTENTE_CLIC


def test_format_sra5_reel():
    champs = parse_sra5("action=CREATE where=undefined form=RECTANGLE color=GRREN localisation=THERE")
    assert champs["action"] == "CREATE" and champs["color"] == "GREEN" and champs["where"] is None
    assert parse_sra5("'cetobjet'")["where"] == "THIS"


if __name__ == "__main__":
    tests = [(nom, f) for nom, f in sorted(globals().items()) if nom.startswith("test_")]
    for nom, f in tests:
        f()
        print("OK", nom)
    print("%d tests passed" % len(tests))

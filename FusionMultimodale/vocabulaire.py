"""Vocabulary shared by the fusion engine, the palette and the speech simulator.

Speech results follow the semantic output of sra5/grammaire_fusion.grxml:

  sra5 Parsed=action=CREATE where=THIS form=RECTANGLE color=RED localisation=THERE order=CL Confidence=0,85 NP=3 Num_A=0

Missing parts are "undefined" (or "none"). The engine also accepts the
token format of the lab statement (sra5 Parsed='cetobjet' Confidence=0,8 ...)
and short French phrases, both parsed with EXPRESSIONS below.
"""

import re
import unicodedata

IVY_BUS = "127.255.255.255:2010"

# Shapes and colours known by the palette
FORMES = ("RECTANGLE", "CIRCLE", "TRIANGLE", "DIAMOND")
COULEURS = {
    "RED": (220, 40, 40),
    "GREEN": (40, 170, 60),
    "BLUE": (40, 80, 220),
}
COULEUR_DEFAUT = "GRAY"
RGB_DEFAUT = (127, 127, 127)

NOMS_FORMES = {"RECTANGLE": "rectangle", "CIRCLE": "cercle", "TRIANGLE": "triangle", "DIAMOND": "losange"}
NOMS_COULEURS = {"RED": "rouge", "GREEN": "vert", "BLUE": "bleu", "GRAY": "gris"}

# Actions
CREATE, MOVE, DELETE, CANCEL = "CREATE", "MOVE", "DELETE", "CANCEL"
NOMS_ACTIONS = {CREATE: "créer", MOVE: "déplacer", DELETE: "supprimer", CANCEL: "annuler"}

# Special values of the speech fields
THIS = "THIS"              # where=THIS        : "ce", "cet objet", "ça"
THIS_COLOR = "THIS_COLOR"  # color=THIS_COLOR  : "de cette couleur"
THERE = "THERE"            # localisation=THERE: "ici", "là"

# Gesture names ($N / $1 templates) -> (field, value)
GESTES = {
    "rectangle": ("form", "RECTANGLE"), "carre": ("form", "RECTANGLE"), "square": ("form", "RECTANGLE"),
    "cercle": ("form", "CIRCLE"), "circle": ("form", "CIRCLE"),
    "triangle": ("form", "TRIANGLE"),
    "losange": ("form", "DIAMOND"), "diamond": ("form", "DIAMOND"),
    "deplacer": ("action", MOVE), "fleche": ("action", MOVE), "move": ("action", MOVE),
    "supprimer": ("action", DELETE), "croix": ("action", DELETE), "delete": ("action", DELETE),
}

# French expressions -> (field, value). Used for the token format and the simulator.
EXPRESSIONS = [
    ("creer", "action", CREATE), ("dessiner", "action", CREATE), ("tracer", "action", CREATE),
    ("deplacer", "action", MOVE), ("bouger", "action", MOVE), ("mettre", "action", MOVE),
    ("mets", "action", MOVE), ("met", "action", MOVE),
    ("supprimer", "action", DELETE), ("effacer", "action", DELETE),
    ("annuler", "action", CANCEL),
    ("cet objet", "where", THIS), ("cette forme", "where", THIS), ("ca", "where", THIS),
    ("ce", "where", THIS), ("cet", "where", THIS), ("cette", "where", THIS),
    ("rectangle", "form", "RECTANGLE"), ("carre", "form", "RECTANGLE"),
    ("cercle", "form", "CIRCLE"), ("rond", "form", "CIRCLE"),
    ("triangle", "form", "TRIANGLE"), ("losange", "form", "DIAMOND"),
    ("rouge", "color", "RED"), ("vert", "color", "GREEN"), ("bleu", "color", "BLUE"),
    ("de cette couleur", "color", THIS_COLOR), ("de la meme couleur", "color", THIS_COLOR),
    # "là" is left out: without its accent it is the article "la".
    ("ici", "localisation", THERE), ("a cet endroit", "localisation", THERE), ("labas", "localisation", THERE),
]

CHAMPS = ("action", "where", "form", "color", "localisation", "order")
VALEURS_VIDES = ("", "none", "undefined", "null")
CORRECTIONS = {"GRREN": "GREEN"}   # typo of the original grammar


def normaliser(texte):
    """Lowercase, no accents, no punctuation."""
    texte = unicodedata.normalize("NFD", texte.lower())
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", texte).strip()


def champs_vides():
    return {champ: None for champ in CHAMPS}


def parse_phrase(texte):
    """Parse a French phrase (or compact tokens like 'cetobjet') into fields.
    The relative order of color and localisation is kept in 'order'."""
    champs = champs_vides()
    lookup = {}
    for expression, champ, valeur in EXPRESSIONS:
        lookup[expression] = (champ, valeur)
        lookup[expression.replace(" ", "")] = (champ, valeur)
    longueur_max = max(len(e.split()) for e, _, _ in EXPRESSIONS)

    mots = normaliser(texte).split()
    ordre = ""
    i = 0
    while i < len(mots):
        for k in range(min(longueur_max, len(mots) - i), 0, -1):
            cle = " ".join(mots[i:i + k])
            if cle in lookup:
                champ, valeur = lookup[cle]
                if champs[champ] is None:
                    champs[champ] = valeur
                    if champ == "color":
                        ordre += "C"
                    elif champ == "localisation":
                        ordre += "L"
                i += k
                break
        else:
            i += 1  # garbage word
    if len(ordre) == 2:
        champs["order"] = ordre
    return champs


def parse_sra5(parsed):
    """Fields of a 'Parsed=' value, in either the key=value or the token format."""
    texte = parsed.strip().strip("'\"")
    if "=" not in texte:
        return parse_phrase(texte)
    champs = champs_vides()
    for cle, valeur in re.findall(r"(\w+)=('[^']*'|\S+)", texte):
        valeur = valeur.strip("'\";")
        if cle in champs and valeur.lower() not in VALEURS_VIDES:
            champs[cle] = CORRECTIONS.get(valeur.upper(), valeur.upper())
    return champs


def formater_sra5(champs, confiance=0.9, np=1):
    """sra5-like message, as sent by the speech simulator."""
    parsed = " ".join("%s=%s" % (c, champs.get(c) or "undefined") for c in CHAMPS)
    return "sra5 Parsed=%s Confidence=%s NP=%d Num_A=0" % (parsed, ("%.2f" % confiance).replace(".", ","), np)


def lire_confiance(texte):
    try:
        return float(texte.strip("'\"").replace(",", "."))
    except ValueError:
        return 0.0

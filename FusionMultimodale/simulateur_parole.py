"""Speech recognition simulator: one button per spoken expression.

Each button (or a typed phrase) sends the same Ivy message as sra5 would
with sra5/grammaire_fusion.grxml, so the simulator and sra5 can be swapped:

  sra5 Parsed=action=CREATE where=undefined form=undefined color=undefined localisation=undefined order=undefined Confidence=0,90 NP=1 Num_A=0
"""

import tkinter as tk

from ivy.std_api import IvyInit, IvySendMsg, IvyStart, IvyStop

from vocabulaire import IVY_BUS, formater_sra5, parse_phrase

IVY_AGENT_NAME = "sra5_simulateur"

GROUPES = [
    ("Actions", ["créer", "déplacer", "supprimer", "annuler"]),
    ("Désignation", ["ce / cet objet", "ici", "de cette couleur"]),
    ("Formes", ["rectangle", "cercle", "triangle", "losange"]),
    ("Couleurs", ["rouge", "vert", "bleu"]),
]
EXEMPLES = [
    "créer un rectangle rouge ici",
    "créer un cercle ici de cette couleur",
    "déplacer ce triangle ici",
    "déplacer ce rectangle bleu ici",
    "mets ça ici",
]


class Simulateur:
    def __init__(self, root):
        self.np = 0
        self.root = root
        root.title("Simulateur sra5")

        for ligne, (titre, expressions) in enumerate(GROUPES):
            tk.Label(root, text=titre, font=("Segoe UI", 9, "bold")).grid(row=ligne, column=0, sticky="w", padx=6)
            for colonne, expression in enumerate(expressions):
                tk.Button(root, text=expression, width=16,
                          command=lambda e=expression: self.envoyer(e.split(" / ")[0])
                          ).grid(row=ligne, column=colonne + 1, padx=2, pady=2)

        ligne = len(GROUPES)
        tk.Label(root, text="Phrase", font=("Segoe UI", 9, "bold")).grid(row=ligne, column=0, sticky="w", padx=6)
        self.phrase = tk.StringVar(value=EXEMPLES[0])
        champ = tk.Entry(root, textvariable=self.phrase, width=52)
        champ.grid(row=ligne, column=1, columnspan=3, sticky="we", padx=2)
        champ.bind("<Return>", lambda _: self.envoyer(self.phrase.get()))
        tk.Button(root, text="Dire", width=16, command=lambda: self.envoyer(self.phrase.get())
                  ).grid(row=ligne, column=4, padx=2, pady=6)

        tk.Label(root, text="Confiance", font=("Segoe UI", 9, "bold")).grid(row=ligne + 1, column=0, sticky="w", padx=6)
        self.confiance = tk.Scale(root, from_=0.0, to=1.0, resolution=0.05, orient="horizontal", length=200)
        self.confiance.set(0.9)
        self.confiance.grid(row=ligne + 1, column=1, columnspan=2, sticky="w")

        self.dernier = tk.StringVar(value="Exemples : " + " | ".join(EXEMPLES[1:]))
        tk.Label(root, textvariable=self.dernier, wraplength=640, justify="left", fg="#555"
                 ).grid(row=ligne + 2, column=0, columnspan=5, sticky="w", padx=6, pady=6)

    def envoyer(self, phrase):
        champs = parse_phrase(phrase)
        if not any(champs.values()):
            self.dernier.set("Rien de reconnu dans « %s »" % phrase)
            return
        self.np += 1
        message = formater_sra5(champs, self.confiance.get(), self.np)
        IvySendMsg(message)
        self.dernier.set("« %s »\n%s" % (phrase, message))


def main():
    IvyInit(IVY_AGENT_NAME, "%s is ready" % IVY_AGENT_NAME)
    IvyStart(IVY_BUS)
    root = tk.Tk()
    Simulateur(root)
    try:
        root.mainloop()
    finally:
        IvyStop()


if __name__ == "__main__":
    main()

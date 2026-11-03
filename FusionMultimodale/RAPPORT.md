# Moteur de fusion multimodale – « Put that there »

UPSSITECH SRI 5A – IHM – Bureau d'étude Lab 3-5

## 1. Objectif

Interagir avec une palette de dessin **sans aucun bouton** en combinant trois modalités :

* la **parole** (sra5 + grammaire `grammaire_fusion.grxml`, ou le simulateur `simulateur_parole.py`) ;
* le **geste 2D** (notre agent `NDollarIvy`, implémentation du $N Multistroke Recognizer, Lab 2) ;
* le **pointage** (clic souris sur la palette).

Le moteur de fusion reçoit les événements de ces trois sources sur le bus Ivy, les combine dans une structure
de données et pilote la palette. Un retour est donné par la synthèse vocale (ppilot5) et par une barre d'état
dans la palette.

## 2. Architecture

```
 ┌────────────┐  sra5 Parsed=...            ┌──────────────────┐  PALETTE_CMD CREATE/MOVE/DELETE  ┌────────────────┐
 │ sra5 /     │ ──────────────────────────> │                  │ ───────────────────────────────> │ PaletteFusion  │
 │ simulateur │                             │                  │  PALETTE_CMD FEEDBACK/STATE      │ (pygame)       │
 └────────────┘                             │   MoteurFusion   │ <─────────────────────────────── │                │
 ┌────────────┐  NDollarIvy Template=...    │                  │  PALETTE_CLICK x y formes        └────────────────┘
 │ NDollarIvy │ ──────────────────────────> │ (machine à états)│
 └────────────┘                             │                  │  ppilot5 Say="..."               ┌────────────────┐
                                            │                  │ ───────────────────────────────> │ ppilot5 (TTS)  │
                                            └──────────────────┘                                  └────────────────┘
                                  bus Ivy 127.255.255.255:2010
```

Chaque outil est un agent Ivy indépendant (processus séparé). Le simulateur de parole envoie exactement les
mêmes messages que sra5 : les deux sont interchangeables.

### Protocole Ivy

| Émetteur | Message | Rôle |
|---|---|---|
| sra5 / simulateur | `sra5 Parsed=action=<A> where=<W> form=<F> color=<C> localisation=<L> order=<CL\|LC> Confidence=0,90 NP=1 Num_A=0` | énoncé reconnu (champs absents = `undefined`) |
| NDollarIvy | `NDollarIvy Template=<nom\|NONE> Confidence=<0..1> Strokes=<n>` | geste reconnu |
| OneDollarIvy (accepté aussi) | `OneDollarIvy Recognized=<nom> Confidence=<c>` | geste ($1) |
| PaletteFusion | `PALETTE_CLICK x=<x> y=<y> formes=<id:TYPE:COULEUR,...\|NONE>` | clic + formes sous le curseur (dessus d'abord) |
| MoteurFusion | `PALETTE_CMD CREATE forme=<TYPE> x=<x> y=<y> couleur=<COULEUR>` | créer |
| MoteurFusion | `PALETTE_CMD MOVE id=<id> x=<x> y=<y>` / `PALETTE_CMD DELETE id=<id>` | déplacer / supprimer |
| MoteurFusion | `PALETTE_CMD FEEDBACK texte=...` / `PALETTE_CMD STATE texte=...` | retour visuel |
| MoteurFusion | `ppilot5 Say="..."` | retour vocal |
| PaletteFusion | `PALETTE_DONE <CMD> id=<id>` | acquittement |

Le clic transporte la liste des formes sous le curseur : le moteur n'a pas besoin d'une copie du modèle de la
palette pour résoudre « ce rectangle rouge ».

## 3. Grammaires

### Parole (`sra5/grammaire_fusion.grxml`)

`[action] [pointage] [forme] ( [couleur] [localisation] | localisation couleur )`, tout est optionnel
pour pouvoir découper une commande en plusieurs énoncés ou compléter par un geste.

| Règle | Expressions | Valeur |
|---|---|---|
| action | créer, dessiner, tracer / déplacer, bouger, mets, mettre / supprimer, effacer / annuler | CREATE / MOVE / DELETE / CANCEL |
| pointage | ce, cet, cette, cet objet, cette forme, ça | THIS |
| forme | rectangle, carré / cercle, rond / triangle / losange | RECTANGLE / CIRCLE / TRIANGLE / DIAMOND |
| couleur | rouge / vert / bleu / de cette couleur, de la même couleur | RED / GREEN / BLUE / THIS_COLOR |
| localisation | ici, là, à cet endroit | THERE |

Le champ `order` (CL ou LC) conserve l'ordre « couleur / localisation » pour associer correctement les deux
clics de « ici de cette couleur » et « de cette couleur ici ».

### Gestes (`NDollarRecognizer`)

| Geste | Tracé | Sens pour la fusion |
|---|---|---|
| `rectangle`, `cercle`, `triangle`, `losange` | 1 ou plusieurs traits | forme |
| `deplacer` | flèche (2 traits) | action MOVE |
| `supprimer` | croix (2 traits) | action DELETE |

$N est indépendant de l'ordre et du sens des traits ; de nouveaux gestes peuvent être appris (touche L).

## 4. Aspects temporels – chronogrammes

Contraintes : la reconnaissance vocale n'émet son résultat **qu'à la fin de l'énoncé**, donc souvent **après**
les clics faits en parlant ; le geste arrive ~0,9 s après le dernier trait. Le moteur :

* garde les clics non attribués dans un tampon pendant `FENETRE_CLIC_S = 4 s` ;
* attribue les clics aux désignations **dans l'ordre** (le plus ancien à la première désignation en attente) ;
* une fois la commande complète, attend `GRACE_S = 2 s` d'éventuelles options (couleur, position) avant d'exécuter ;
* abandonne une commande incomplète après `TIMEOUT_S = 8 s` sans nouvel événement.

**C1 – « Créer » (parole) + geste rectangle + « rouge ici » + clic**

```
Parole   : [créer]                      [rouge ici]
Geste    :          ~~rectangle~~ ▶R
Pointage :                                  ●(300,200)
Moteur   : COLLECTE ──────────────PRET───ATTENTE_CLIC─PRET ── 2 s ──▶ CREATE RECTANGLE RED (300,200)
```

**C2 – « Créer un cercle ici de cette couleur » en un seul énoncé (clics pendant la phrase)**

```
Parole   : [créer un cercle  ici  de cette couleur]▶
Pointage :                    ●(100,100)  ●(400,300) sur un triangle bleu
Moteur   : ATTENTE (clics en tampon) ──────────────▶ PRET ── 2 s ──▶ CREATE CIRCLE BLUE (100,100)
```

**C3 – Déplacer avec désambiguïsation par la couleur**

```
Geste    : ~~flèche~~▶deplacer
Parole   :              [ce rectangle rouge]          [ici]
Pointage :                     ●(200,200) : {rect bleu id2, rect rouge id1}   ●(500,400)
Moteur   : ATTENTE_CLIC ─────── COLLECTE ─────── ATTENTE_CLIC ── PRET ── 2 s ──▶ MOVE id=1 (500,400)
```

**C4 – « Mets ça ici » (Put that there)**

```
Parole   : [mets   ça      ici]▶
Pointage :          ●forme  ●destination
Moteur   : ATTENTE ─────────────▶ PRET ── 2 s ──▶ MOVE
```

**C5 – Commande incomplète**

```
Parole   : [créer]
Moteur   : COLLECTE ─────────── 8 s ───────────▶ « Commande incomplète (forme manquant) », ATTENTE
```

## 5. Contrôleur de dialogue

### Événements

| Événement | Source |
|---|---|
| `INFO` | énoncé (action, pointage, forme, couleur, localisation) ou geste (forme / action) |
| `ANNULER` | parole « annuler » |
| `CLIC` | palette |
| `T_GRACE` | délai de grâce écoulé (commande complète) |
| `T_TIMEOUT` | aucun événement depuis 8 s |

Les messages de confiance trop faible (parole < 0,5, geste < 0,7 ou `NONE`) ne sont pas des événements : ils
produisent seulement un retour « je n'ai pas compris ».

### Actions

* **A1 stocker** l'information dans la commande (une désignation « ce / ici / de cette couleur » ajoute une
  désignation en attente de clic ; déplacer/supprimer ajoutent toujours la désignation de l'objet) ;
* **A2 attribuer** les clics du tampon aux désignations en attente ;
* **A3 tamponner** le clic ;
* **A4 exécuter** (vérifie la multimodalité, résout l'objet / la couleur, envoie `PALETTE_CMD`, retour vocal) ;
* **A5 réinitialiser** la commande et le tampon ;
* **A6 évaluer** l'état suivant : désignation en attente → ATTENTE_CLIC, sinon complète → PRET (arme T_GRACE),
  sinon → COLLECTE ; réarme T_TIMEOUT.

### Automate

```mermaid
stateDiagram-v2
    [*] --> ATTENTE
    ATTENTE --> ATTENTE : CLIC / A3
    ATTENTE --> COLLECTE : INFO / A1 A2 A6
    ATTENTE --> ATTENTE_CLIC : INFO (désignation) / A1 A2 A6
    ATTENTE --> PRET : INFO (complète) / A1 A2 A6
    COLLECTE --> COLLECTE : INFO / A1 A2 A6
    COLLECTE --> ATTENTE_CLIC : INFO (désignation) / A1 A2 A6
    COLLECTE --> PRET : INFO (complète) / A1 A2 A6
    COLLECTE --> COLLECTE : CLIC / A3
    ATTENTE_CLIC --> ATTENTE_CLIC : CLIC (reste une désignation) / A6
    ATTENTE_CLIC --> COLLECTE : CLIC (incomplète) / A6
    ATTENTE_CLIC --> PRET : CLIC (complète) / A6
    ATTENTE_CLIC --> ATTENTE_CLIC : INFO / A1 A6
    PRET --> PRET : INFO (option) / A1 A2 A6
    PRET --> ATTENTE_CLIC : INFO (désignation) / A1 A2 A6
    PRET --> PRET : CLIC / A3
    PRET --> ATTENTE : T_GRACE / A4 A5
    COLLECTE --> ATTENTE : T_TIMEOUT / A5
    ATTENTE_CLIC --> ATTENTE : T_TIMEOUT / A5
    COLLECTE --> ATTENTE : ANNULER / A5
    ATTENTE_CLIC --> ATTENTE : ANNULER / A5
    PRET --> ATTENTE : ANNULER / A5
```

Cas particulier : une **nouvelle action différente** de l'action en cours exécute d'abord la commande si elle
est PRET (A4), sinon l'abandonne (A5), puis est traitée comme un `INFO` depuis ATTENTE.

### Matrice états / événements

| État \ Événement | INFO | CLIC | T_GRACE | T_TIMEOUT | ANNULER |
|---|---|---|---|---|---|
| **ATTENTE** | A1 A2 A6 → COLLECTE / ATTENTE_CLIC / PRET | A3 → ATTENTE | – | – | – |
| **COLLECTE** | A1 A2 A6 → COLLECTE / ATTENTE_CLIC / PRET | A3 → COLLECTE | – | A5 → ATTENTE | A5 → ATTENTE |
| **ATTENTE_CLIC** | A1 A6 → ATTENTE_CLIC | attribuer, A6 → ATTENTE_CLIC / COLLECTE / PRET | – | A5 → ATTENTE | A5 → ATTENTE |
| **PRET** | A1 A2 A6 → PRET / ATTENTE_CLIC | A3 → PRET | A4 A5 → ATTENTE | – | A5 → ATTENTE |

Le code (`MoteurFusion.traiter`, `evaluer`, `verifier_echeances`) est déduit directement de cette matrice.
Tous les événements passent par une file unique et sont traités par un seul thread : les callbacks Ivy (threads
du bus) ne font que déposer les événements dans la file, il n'y a donc pas d'accès concurrent à la commande.

## 6. Structure de données de fusion

`CommandeMultimodale` (`commande.py`), remplie au fil des messages :

| Donnée | Contenu |
|---|---|
| `action` | CREATE / MOVE / DELETE |
| `forme` | type donné par la parole ou le geste |
| `couleur` | couleur nommée (parole uniquement) |
| `designations` | liste ordonnée de `Designation(role, clic)` avec `role` ∈ {OBJET, COULEUR, LIEU} |
| `modalites` | ensemble des modalités utilisées {parole, geste, pointage} |

Méthodes : `set_action`, `set_forme`, `set_couleur`, `ajouter_designation`, `attribuer_clic`,
`designations_en_attente`, `manque` / `est_complete`, `est_multimodale`, `objet_designe` (filtre les formes
sous le clic par type puis par couleur → désambiguïsation), `couleur_finale`, `position`, `reinitialiser`.

Règles de complétude :

* CREATE : forme connue, aucune désignation en attente (couleur et position **optionnelles** ; sans position,
  la forme est placée aléatoirement) ;
* MOVE : objet désigné **et** destination désignée ;
* DELETE : objet désigné.

**Réinitialisation** : après exécution (réussie ou refusée), sur « annuler », sur timeout d'une commande
incomplète, ou lorsqu'une nouvelle action remplace une commande incomplète.

**Contraintes du cahier des charges** :

1. *Aucune interaction monomodale* : à l'exécution, si une seule modalité a servi (`est_multimodale()` faux),
   la commande est refusée avec un message vocal (« créer un rectangle rouge » dit seul est refusé ;
   il faut un geste ou un pointage) ;
2. *Créer = parole + geste* : « créer » puis le geste de la forme (C1) ;
3. *Couleur et position optionnelles, ordre libre* : champ `order` + attribution ordonnée des clics (C2) ;
4. *Couleur nommée uniquement par la parole* : les gestes ne portent que formes et actions ;
5. *Désignation vocale complétée par un clic* : « ici », « ce », « de cette couleur » créent une désignation
   qui attend un clic (avant ou après l'énoncé).

## 7. Conception logicielle

```mermaid
classDiagram
    class MoteurFusion {
        -Etat etat
        -CommandeMultimodale commande
        -deque clics
        -Queue evenements
        +on_sra5(agent, parsed, confiance)
        +on_ndollar(agent, nom, confiance)
        +on_clic(agent, x, y, formes)
        +boucle()
        +traiter(evenement)
        +evaluer()
        +verifier_echeances()
        +executer()
        +feedback(texte)
    }
    class Etat {
        <<enumeration>>
        ATTENTE
        COLLECTE
        ATTENTE_CLIC
        PRET
    }
    class CommandeMultimodale {
        +action
        +forme
        +couleur
        +designations
        +modalites
        +set_action() set_forme() set_couleur()
        +ajouter_designation() attribuer_clic()
        +manque() est_complete() est_multimodale()
        +objet_designe() couleur_finale() position()
        +reinitialiser()
    }
    class Designation { +role +clic }
    class Clic { +x +y +formes +t }
    class PaletteFusion {
        -formes
        +executer(nom, args)
        +envoyer_clic(position)
    }
    class Forme { <<abstract>> +update() +is_clicked() +set_location() +set_color() }
    class NDollarIvy { +recognize_current_gesture() +learn_current_gesture() }
    class Recognizer { +recognize(strokes) +add_gesture(nom, strokes) }
    class Simulateur { +envoyer(phrase) }

    MoteurFusion --> Etat
    MoteurFusion *-- CommandeMultimodale
    CommandeMultimodale *-- Designation
    Designation --> Clic
    PaletteFusion o-- Forme
    Forme <|-- Rectangle
    Forme <|-- Cercle
    Forme <|-- Triangle
    Forme <|-- Losange
    NDollarIvy *-- Recognizer
    MoteurFusion ..> PaletteFusion : Ivy PALETTE_CMD
    PaletteFusion ..> MoteurFusion : Ivy PALETTE_CLICK
    NDollarIvy ..> MoteurFusion : Ivy NDollarIvy Template
    Simulateur ..> MoteurFusion : Ivy sra5 Parsed
```

| Fichier | Contenu |
|---|---|
| `moteur_fusion.py` | agent Ivy + automate du contrôleur de dialogue |
| `commande.py` | structure de données de fusion |
| `vocabulaire.py` | formes, couleurs, gestes, analyse des messages sra5 |
| `palette_fusion.py` | palette sans bouton (réutilise les classes de `../Palette`) |
| `simulateur_parole.py` | panneau de simulation de sra5 (boutons + phrase libre) |
| `test_fusion.py` | 12 scénarios de test de l'automate (horloge simulée, sans Ivy) |
| `../NDollarRecognizer/` | reconnaisseur $N (Lab 2) |
| `../sra5/grammaire_fusion.grxml` | grammaire de parole |
| `lancer_fusion.bat` | point d'entrée |

## 8. Utilisation

```
lancer_fusion.bat         (sra5 + ppilot5 + palette + $N + moteur)
lancer_fusion.bat simu    (simulateur de parole à la place de sra5)
```

Exemples de commandes :

| Parole | Geste | Pointage | Résultat |
|---|---|---|---|
| « créer » … « rouge ici » | rectangle | clic | rectangle rouge au clic |
| « créer un cercle ici de cette couleur » | – | 2 clics (lieu, forme modèle) | cercle de la couleur de la forme cliquée |
| « créer un losange de cette couleur ici » | – | 2 clics (forme modèle, lieu) | idem, ordre inverse |
| « ce rectangle rouge » … « ici » | flèche | 2 clics | déplace le rectangle rouge (même s'il y a un rectangle bleu au même endroit) |
| « mets ça ici » | – | 2 clics | déplace la forme cliquée |
| « déplacer ce triangle ici » | – | 2 clics | déplace le triangle |
| – (ou « ce cercle ») | croix | 1 clic | supprime la forme |
| « créer un rectangle rouge » | – | – | **refusé** (monomodal) |

*Captures d'écran : à ajouter (palette avec barre de retour, fenêtre $N, simulateur).*

## 9. Validation

* `python test_fusion.py` : 12 scénarios (C1 à C5, ordre libre, désambiguïsation, objet introuvable,
  suppression par geste, annulation, confiance faible, clic trop ancien, format sra5 réel) – tous passent ;
* test d'intégration bout en bout sur le bus Ivy (palette + moteur dans des processus séparés) :
  création, déplacement et suppression acquittés par `PALETTE_DONE`, retours `ppilot5 Say` émis ;
* `python ../NDollarRecognizer/test_ndollar.py` : reconnaissance avec un autre ordre / sens des traits,
  une autre taille et une rotation, avec les deux appariements (golden section et Protractor), ainsi que
  l'apprentissage d'un nouveau geste.

## 10. Limites et perspectives

* L'attribution des clics repose sur leur ordre : un clic parasite dans la fenêtre de 4 s peut être attribué
  à tort (visible dans la barre d'état, corrigeable par « annuler ») ;
* le délai de grâce de 2 s ajoute une latence à l'exécution ; une fusion plus fine pourrait l'annuler lorsque
  tous les champs possibles sont renseignés ;
* extensions possibles : changer la couleur d'une forme (`PALETTE_CMD COLOR` est déjà géré par la palette),
  feedback prosodique SSML, gestes de désignation (cercle autour d'une forme) remplaçant le clic.

## Bibliographie

* R. Bolt, *"Put-that-there": Voice and Gesture at the Graphics Interface*, SIGGRAPH'80.
* D. Lalanne et al., *Fusion Engines for Multimodal Input: A Survey*, ICMI-MLMI'09.
* L. Anthony, J. O. Wobbrock, *A Lightweight Multistroke Recognizer for User Interface Prototypes*, GI 2010.
* M. Serrano, *Interaction multimodale en entrée : conception et prototypage*, thèse, Université de Grenoble, 2010.

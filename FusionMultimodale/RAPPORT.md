# Multimodal fusion engine – "Put that there"

UPSSITECH SRI 5A – HCI – Design project Lab 3-5

A French PDF version of this report, with the launch instructions, is available in [RAPPORT.pdf](RAPPORT.pdf).

## 1. Goal

Interact with a drawing palette **without any button** by combining three modalities:

* **speech** (sra5 + grammar `grammaire_fusion.grxml`, or the simulator `simulateur_parole.py`);
* **2D gesture** (our `NDollarIvy` agent, implementation of the $N Multistroke Recognizer, Lab 2);
* **pointing** (mouse click on the palette).

The fusion engine receives the events of these three sources on the Ivy bus, combines them in a data
structure and drives the palette. Feedback is given by speech synthesis (ppilot5) and by a status bar
in the palette.

The speech grammar is in French: the spoken commands below are quoted in French, with their meaning in
parentheses.

## 2. Architecture

```
 ┌────────────┐  sra5 Parsed=...            ┌──────────────────┐  PALETTE_CMD CREATE/MOVE/DELETE  ┌────────────────┐
 │ sra5 /     │ ──────────────────────────> │                  │ ───────────────────────────────> │ PaletteFusion  │
 │ simulator  │                             │                  │  PALETTE_CMD FEEDBACK/STATE      │ (pygame)       │
 └────────────┘                             │   MoteurFusion   │ <─────────────────────────────── │                │
 ┌────────────┐  NDollarIvy Template=...    │                  │  PALETTE_CLICK x y formes        └────────────────┘
 │ NDollarIvy │ ──────────────────────────> │ (state machine)  │
 └────────────┘                             │                  │  ppilot5 Say="..."               ┌────────────────┐
                                            │                  │ ───────────────────────────────> │ ppilot5 (TTS)  │
                                            └──────────────────┘                                  └────────────────┘
                                  Ivy bus 127.255.255.255:2010
```

Each tool is an independent Ivy agent (separate process). The speech simulator sends exactly the same
messages as sra5: the two are interchangeable.

### Ivy protocol

| Sender | Message | Role |
|---|---|---|
| sra5 / simulator | `sra5 Parsed=action=<A> where=<W> form=<F> color=<C> localisation=<L> order=<CL\|LC> Confidence=0,90 NP=1 Num_A=0` | recognized utterance (missing fields = `undefined`) |
| NDollarIvy | `NDollarIvy Template=<name\|NONE> Confidence=<0..1> Strokes=<n>` | recognized gesture |
| OneDollarIvy (also accepted) | `OneDollarIvy Recognized=<name> Confidence=<c>` | gesture ($1) |
| PaletteFusion | `PALETTE_CLICK x=<x> y=<y> formes=<id:TYPE:COLOUR,...\|NONE>` | click + shapes under the cursor (topmost first) |
| MoteurFusion | `PALETTE_CMD CREATE forme=<TYPE> x=<x> y=<y> couleur=<COLOUR>` | create |
| MoteurFusion | `PALETTE_CMD MOVE id=<id> x=<x> y=<y>` / `PALETTE_CMD DELETE id=<id>` | move / delete |
| MoteurFusion | `PALETTE_CMD FEEDBACK texte=...` / `PALETTE_CMD STATE texte=...` | visual feedback |
| MoteurFusion | `ppilot5 Say="..."` | voice feedback |
| PaletteFusion | `PALETTE_DONE <CMD> id=<id>` | acknowledgement |

The click carries the list of the shapes under the cursor: the engine does not need a copy of the
palette's model to resolve "ce rectangle rouge" (this red rectangle).

## 3. Grammars

### Speech (`sra5/grammaire_fusion.grxml`)

`[action] [pointing] [shape] ( [colour] [location] | location colour )`, everything is optional so that a
command can be split into several utterances or completed by a gesture.

| Rule | Expressions (French) | Value |
|---|---|---|
| action | créer, dessiner, tracer (create, draw) / déplacer, bouger, mets, mettre (move, put) / supprimer, effacer (delete, erase) / annuler (cancel) | CREATE / MOVE / DELETE / CANCEL |
| pointing | ce, cet, cette, cet objet, cette forme, ça (this, this object, this shape, that) | THIS |
| shape | rectangle, carré (square) / cercle, rond (circle) / triangle / losange (diamond) | RECTANGLE / CIRCLE / TRIANGLE / DIAMOND |
| colour | rouge / vert / bleu (red / green / blue) / de cette couleur, de la même couleur (of this colour, of the same colour) | RED / GREEN / BLUE / THIS_COLOR |
| location | ici, là, à cet endroit (here, there, at this place) | THERE |

The `order` field (CL or LC) keeps the "colour / location" order so that the two clicks of
"ici de cette couleur" (here, of this colour) and "de cette couleur ici" (of this colour, here) are
assigned correctly.

### Gestures (`NDollarRecognizer`)

| Gesture | Drawing | Meaning for the fusion |
|---|---|---|
| `rectangle`, `cercle`, `triangle`, `losange` | 1 or several strokes | shape |
| `deplacer` | arrow (2 strokes) | action MOVE |
| `supprimer` | cross (2 strokes) | action DELETE |

$N does not depend on the order or direction of the strokes; new gestures can be learned (key L).

## 4. Timing – chronograms

Constraints: speech recognition sends its result **only at the end of the utterance**, so often **after**
the clicks made while speaking; the gesture arrives ~0.9 s after the last stroke. The engine:

* keeps unassigned clicks in a buffer for `FENETRE_CLIC_S = 4 s`;
* assigns clicks to designations **in order** (the oldest one to the first pending designation);
* once the command is complete, waits `GRACE_S = 2 s` for optional information (colour, position) before
  executing;
* abandons an incomplete command after `TIMEOUT_S = 8 s` without a new event.

**C1 – "Créer" (create, speech) + rectangle gesture + "rouge ici" (red here) + click**

```
Speech   : [créer]                      [rouge ici]
Gesture  :          ~~rectangle~~ ▶R
Pointing :                                  ●(300,200)
Engine   : COLLECTE ──────────────PRET───ATTENTE_CLIC─PRET ── 2 s ──▶ CREATE RECTANGLE RED (300,200)
```

**C2 – "Créer un cercle ici de cette couleur" (create a circle here of this colour) in one utterance (clicks during the sentence)**

```
Speech   : [créer un cercle  ici  de cette couleur]▶
Pointing :                    ●(100,100)  ●(400,300) on a blue triangle
Engine   : ATTENTE (clicks buffered) ──────────────▶ PRET ── 2 s ──▶ CREATE CIRCLE BLUE (100,100)
```

**C3 – Move with disambiguation by colour**

```
Gesture  : ~~arrow~~▶deplacer
Speech   :              [ce rectangle rouge]          [ici]
Pointing :                     ●(200,200) : {blue rect id2, red rect id1}   ●(500,400)
Engine   : ATTENTE_CLIC ─────── COLLECTE ─────── ATTENTE_CLIC ── PRET ── 2 s ──▶ MOVE id=1 (500,400)
```

**C4 – "Mets ça ici" (Put that there)**

```
Speech   : [mets   ça      ici]▶
Pointing :          ●shape  ●destination
Engine   : ATTENTE ─────────────▶ PRET ── 2 s ──▶ MOVE
```

**C5 – Incomplete command**

```
Speech   : [créer]
Engine   : COLLECTE ─────────── 8 s ───────────▶ "Commande incomplète (forme manquant)", ATTENTE
```

(Voice and status-bar feedback: "incomplete command (shape missing)".)

## 5. Dialogue controller

States: `ATTENTE` (idle), `COLLECTE` (collecting information), `ATTENTE_CLIC` (waiting for a click),
`PRET` (ready, command complete).

### Events

| Event | Source |
|---|---|
| `INFO` | utterance (action, pointing, shape, colour, location) or gesture (shape / action) |
| `ANNULER` (cancel) | speech "annuler" |
| `CLIC` (click) | palette |
| `T_GRACE` | grace delay elapsed (complete command) |
| `T_TIMEOUT` | no event for 8 s |

Messages with too low a confidence (speech < 0.5, gesture < 0.7 or `NONE`) are not events: they only
produce an "I did not understand" feedback.

### Actions

* **A1 store** the information in the command (a "ce / ici / de cette couleur" designation adds a
  designation waiting for a click; move/delete always add the designation of the object);
* **A2 assign** the buffered clicks to the pending designations;
* **A3 buffer** the click;
* **A4 execute** (checks multimodality, resolves the object / colour, sends `PALETTE_CMD`, voice feedback);
* **A5 reset** the command and the buffer;
* **A6 evaluate** the next state: pending designation → ATTENTE_CLIC, else complete → PRET (arms T_GRACE),
  else → COLLECTE; re-arms T_TIMEOUT.

### State machine

```mermaid
stateDiagram-v2
    [*] --> ATTENTE
    ATTENTE --> ATTENTE : CLIC / A3
    ATTENTE --> COLLECTE : INFO / A1 A2 A6
    ATTENTE --> ATTENTE_CLIC : INFO (designation) / A1 A2 A6
    ATTENTE --> PRET : INFO (complete) / A1 A2 A6
    COLLECTE --> COLLECTE : INFO / A1 A2 A6
    COLLECTE --> ATTENTE_CLIC : INFO (designation) / A1 A2 A6
    COLLECTE --> PRET : INFO (complete) / A1 A2 A6
    COLLECTE --> COLLECTE : CLIC / A3
    ATTENTE_CLIC --> ATTENTE_CLIC : CLIC (designation left) / A6
    ATTENTE_CLIC --> COLLECTE : CLIC (incomplete) / A6
    ATTENTE_CLIC --> PRET : CLIC (complete) / A6
    ATTENTE_CLIC --> ATTENTE_CLIC : INFO / A1 A6
    PRET --> PRET : INFO (option) / A1 A2 A6
    PRET --> ATTENTE_CLIC : INFO (designation) / A1 A2 A6
    PRET --> PRET : CLIC / A3
    PRET --> ATTENTE : T_GRACE / A4 A5
    COLLECTE --> ATTENTE : T_TIMEOUT / A5
    ATTENTE_CLIC --> ATTENTE : T_TIMEOUT / A5
    COLLECTE --> ATTENTE : ANNULER / A5
    ATTENTE_CLIC --> ATTENTE : ANNULER / A5
    PRET --> ATTENTE : ANNULER / A5
```

Special case: a **new action different** from the current one first executes the command if it is PRET
(A4), otherwise abandons it (A5), then is processed as an `INFO` from ATTENTE.

### State / event matrix

| State \ Event | INFO | CLIC | T_GRACE | T_TIMEOUT | ANNULER |
|---|---|---|---|---|---|
| **ATTENTE** | A1 A2 A6 → COLLECTE / ATTENTE_CLIC / PRET | A3 → ATTENTE | – | – | – |
| **COLLECTE** | A1 A2 A6 → COLLECTE / ATTENTE_CLIC / PRET | A3 → COLLECTE | – | A5 → ATTENTE | A5 → ATTENTE |
| **ATTENTE_CLIC** | A1 A6 → ATTENTE_CLIC | assign, A6 → ATTENTE_CLIC / COLLECTE / PRET | – | A5 → ATTENTE | A5 → ATTENTE |
| **PRET** | A1 A2 A6 → PRET / ATTENTE_CLIC | A3 → PRET | A4 A5 → ATTENTE | – | A5 → ATTENTE |

The code (`MoteurFusion.traiter`, `evaluer`, `verifier_echeances`) is derived directly from this matrix.
All events go through a single queue and are processed by a single thread: the Ivy callbacks (bus threads)
only put the events in the queue, so there is no concurrent access to the command.

## 6. Fusion data structure

`CommandeMultimodale` (`commande.py`), filled as the messages arrive:

| Field | Content |
|---|---|
| `action` | CREATE / MOVE / DELETE |
| `forme` | shape type given by speech or gesture |
| `couleur` | named colour (speech only) |
| `designations` | ordered list of `Designation(role, clic)` with `role` ∈ {OBJET, COULEUR, LIEU} (object, colour, place) |
| `modalites` | set of the modalities used {parole, geste, pointage} (speech, gesture, pointing) |

Methods: `set_action`, `set_forme`, `set_couleur`, `ajouter_designation`, `attribuer_clic`,
`designations_en_attente`, `manque` / `est_complete`, `est_multimodale`, `objet_designe` (filters the shapes
under the click by type then by colour → disambiguation), `couleur_finale`, `position`, `reinitialiser`.

Completeness rules:

* CREATE: known shape, no pending designation (colour and position are **optional**; without a position,
  the shape is placed randomly);
* MOVE: object designated **and** destination designated;
* DELETE: object designated.

**Reset**: after execution (successful or refused), on "annuler" (cancel), on timeout of an incomplete
command, or when a new action replaces an incomplete command.

**Requirements of the specification**:

1. *No monomodal interaction*: at execution, if only one modality was used (`est_multimodale()` false),
   the command is refused with a voice message ("créer un rectangle rouge" (create a red rectangle) said
   alone is refused; a gesture or a pointing is needed);
2. *Create = speech + gesture*: "créer" (create) then the gesture of the shape (C1);
3. *Optional colour and position, free order*: `order` field + ordered assignment of the clicks (C2);
4. *Colour named by speech only*: gestures carry only shapes and actions;
5. *Speech designation completed by a click*: "ici" (here), "ce" (this), "de cette couleur" (of this
   colour) create a designation that waits for a click (before or after the utterance).

## 7. Software design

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
    class Designation {
        +role
        +clic
    }
    class Clic {
        +x
        +y
        +formes
        +t
    }
    class PaletteFusion {
        -formes
        +executer(nom, args)
        +envoyer_clic(position)
    }
    class Forme {
        <<abstract>>
        +update()
        +is_clicked()
        +set_location()
        +set_color()
    }
    class NDollarIvy {
        +recognize_current_gesture()
        +learn_current_gesture()
    }
    class Recognizer {
        +recognize(strokes)
        +add_gesture(nom, strokes)
    }
    class Simulateur {
        +envoyer(phrase)
    }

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

| File | Content |
|---|---|
| `moteur_fusion.py` | Ivy agent + dialogue controller state machine |
| `commande.py` | fusion data structure |
| `vocabulaire.py` | shapes, colours, gestures, parsing of the sra5 messages |
| `palette_fusion.py` | button-less palette (reuses the classes of `../Palette`) |
| `simulateur_parole.py` | sra5 simulation panel (buttons + free phrase) |
| `test_fusion.py` | 12 test scenarios of the state machine (simulated clock, no Ivy) |
| `../NDollarRecognizer/` | $N recognizer (Lab 2) |
| `../sra5/grammaire_fusion.grxml` | speech grammar |
| `lancer_fusion.bat` | entry point |

## 8. Usage

```
lancer_fusion.bat         (sra5 + ppilot5 + palette + $N + engine)
lancer_fusion.bat simu    (speech simulator instead of sra5)
```

Example commands:

| Speech | Gesture | Pointing | Result |
|---|---|---|---|
| "créer" … "rouge ici" (create … red here) | rectangle | click | red rectangle at the click |
| "créer un cercle ici de cette couleur" (create a circle here of this colour) | – | 2 clicks (place, model shape) | circle with the colour of the clicked shape |
| "créer un losange de cette couleur ici" (create a diamond of this colour here) | – | 2 clicks (model shape, place) | same, reverse order |
| "ce rectangle rouge" … "ici" (this red rectangle … here) | arrow | 2 clicks | moves the red rectangle (even if a blue rectangle is at the same place) |
| "mets ça ici" (put that there) | – | 2 clicks | moves the clicked shape |
| "déplacer ce triangle ici" (move this triangle here) | – | 2 clicks | moves the triangle |
| – (or "ce cercle", this circle) | cross | 1 click | deletes the shape |
| "créer un rectangle rouge" (create a red rectangle) | – | – | **refused** (monomodal) |

*Demo video: [`demo.mp4`](../demo.mp4), at the root of the repository.*

## 9. Validation

* `python test_fusion.py`: 12 scenarios (C1 to C5, free order, disambiguation, object not found,
  deletion by gesture, cancellation, low confidence, click too old, real sra5 format) – all pass;
* end-to-end integration test on the Ivy bus (palette + engine in separate processes):
  creation, move and deletion acknowledged by `PALETTE_DONE`, `ppilot5 Say` feedback sent;
* `python ../NDollarRecognizer/test_ndollar.py`: recognition with another stroke order / direction,
  another size and a rotation, with both matchings (golden section and Protractor), and learning of a new
  gesture.

## 10. Limitations and future work

* Click assignment relies on their order: a stray click within the 4 s window can be assigned wrongly
  (visible in the status bar, can be fixed with "annuler");
* the 2 s grace delay adds latency to execution; a finer fusion could skip it when all possible fields are
  filled;
* possible extensions: changing the colour of a shape (`PALETTE_CMD COLOR` is already handled by the
  palette), prosodic SSML feedback, designation gestures (circle around a shape) replacing the click.

## Bibliography

* R. Bolt, *"Put-that-there": Voice and Gesture at the Graphics Interface*, SIGGRAPH'80.
* D. Lalanne et al., *Fusion Engines for Multimodal Input: A Survey*, ICMI-MLMI'09.
* L. Anthony, J. O. Wobbrock, *A Lightweight Multistroke Recognizer for User Interface Prototypes*, GI 2010.
* M. Serrano, *Interaction multimodale en entrée : conception et prototypage*, PhD thesis, Université de Grenoble, 2010.

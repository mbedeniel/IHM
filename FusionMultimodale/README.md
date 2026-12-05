# Multimodal fusion engine – "Put that there" (Lab 3-5)

Create, move and delete shapes on a button-less palette by combining **speech** (sra5),
**gestures** ($N recognizer) and **pointing** (mouse), as asked in
[lab3-5_fusion.md](https://github.com/truillet/upssitech/blob/master/SRI/5A/IHM/TP/lab3-5_fusion.md).

The design (chronograms, state machine, state/event matrix, data structure, class diagram)
is in [RAPPORT.md](RAPPORT.md). A French PDF of the report, including these launch
instructions, is in [RAPPORT.pdf](RAPPORT.pdf).

## Run

From the `HCI` folder, in PowerShell:

```
# Everything with real speech recognition: sra5 + ppilot5 + palette + NDollarIvy + fusion engine
cd FusionMultimodale; .\lancer_fusion.bat

# Same, with the speech simulator panel instead of sra5 (no microphone needed)
cd FusionMultimodale; .\lancer_fusion.bat simu
```

In `cmd.exe`, drop the `.\`: `cd FusionMultimodale` then `lancer_fusion.bat` or `lancer_fusion.bat simu`.
You can also double-click `lancer_fusion.bat` in the Explorer (sra5 mode).

Each agent opens in its own window; the fusion engine stays in the launching console
(Ctrl+C to stop it, then close the other windows).

Requires the repository's `.venv` (pygame, ivy-python) and the sibling folders
`../Palette`, `../NDollarRecognizer`, `../sra5`, `../ppilot5`.

### Run each agent separately

One terminal per agent, from the `HCI` folder (PowerShell). Start the palette first so it
receives the first commands; the order of the others does not matter.

```
# 1. Palette (drawing window)
cd FusionMultimodale; ..\.venv\Scripts\python.exe palette_fusion.py

# 2. Fusion engine (console shows the automaton state)
cd FusionMultimodale; ..\.venv\Scripts\python.exe moteur_fusion.py

# 3. $N gesture recognizer
cd NDollarRecognizer; ..\.venv\Scripts\python.exe NDollarIvy.py

# 4a. Real speech recognition (sra5 with the fusion grammar)
cd sra5; .\sra5.exe -b 127.255.255.255:2010 -g grammaire_fusion.grxml -p on

# 4b. ...or the speech simulator instead of sra5
cd FusionMultimodale; ..\.venv\Scripts\python.exe simulateur_parole.py

# 5. Speech synthesis (optional, voice feedback)
cd ppilot5; .\ppilot5.exe -b 127.255.255.255:2010 -r ppilot5
```

Optional: the $1 recognizer (`cd OneDollarIvy; ..\.venv\Scripts\python.exe OneDollarIvy.py`)
can replace or complement $N, the engine accepts its messages too.

### Tests

```
cd FusionMultimodale; ..\.venv\Scripts\python.exe test_fusion.py     # fusion automaton, no Ivy
cd NDollarRecognizer; ..\.venv\Scripts\python.exe test_ndollar.py    # $N recognizer, no Ivy
```

To watch the bus while testing, `ivyprobe.py` from the course (`TP/Code/ivyprobe.py`) or the
Ivy visionneur can be connected to `127.255.255.255:2010`.

## Try

The speech grammar is in French; the meaning of each phrase is given in parentheses.

| Say | Draw | Click | Result |
|---|---|---|---|
| "créer" … "rouge ici" (create … red here) | rectangle | place | red rectangle there |
| "créer un cercle ici de cette couleur" (create a circle here of this colour) | – | place, then a shape | circle with that shape's colour |
| "ce rectangle rouge" … "ici" (this red rectangle … here) | arrow | shape, place | moves the red rectangle |
| "mets ça ici" (put that there) | – | shape, place | moves it |
| – | cross | shape | deletes it |
| "annuler" (cancel) | | | cancels the current command |

A command that uses only one modality is refused (lab constraint).

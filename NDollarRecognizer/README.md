# $N Multistroke Recognizer – Ivy agent (Lab 2)

Python implementation of the **$N Multistroke Recognizer** (Anthony & Wobbrock, GI 2010),
the extension of the $1 Recognizer asked for in
[lab2_gestes.md](https://github.com/truillet/upssitech/blob/master/SRI/5A/IHM/TP/lab2_gestes.md).

| File | Role |
|---|---|
| `ndollar.py` | The algorithm (pseudo-code of `ndollar.pdf`): Heap permutations of strokes × directions, resample (96 pts), rotate to indicative angle, 1D-aware scaling, start-angle pruning, golden section search **or** Protractor |
| `default_gestures.py` | Built-in templates: `rectangle`, `cercle`, `triangle`, `losange` (shapes) and `deplacer` (arrow), `supprimer` (cross) |
| `NDollarIvy.py` | pygame drawing window + learning module + Ivy agent |
| `test_ndollar.py` | Offline tests (other order/direction/size/rotation + learning a new gesture) |
| `data/templates.json` | Learned templates (created on first export / learning) |

## Run

```
pip install -r requirements.txt
python NDollarIvy.py
python test_ndollar.py      # offline check
```

Draw one or several strokes with the left button. Recognition runs after 0.9 s pen up
(or Enter / right click).

| Key | Action |
|---|---|
| R | recognition mode |
| L | learn a new gesture: type its name, Enter, draw, Enter (repeat to add examples) |
| T | list templates |
| D | delete the templates of the last recognized gesture |
| E / I | export / import `data/templates.json` |
| P | toggle Protractor (much faster) / golden section search |
| S | require the same number of strokes |
| C | clear, H help, Esc quit |

## Ivy messages (bus `127.255.255.255:2010`)

Sent:

```
NDollarIvy Template=<name|NONE> Confidence=<0.00-1.00> Strokes=<n>
```

`NONE` when the best score is below 0.75. Regexp to bind:
`^NDollarIvy Template=(\S+) Confidence=([0-9.]+) Strokes=(\d+)`

Received (optional remote control):

```
NDollarIvy Command=Recognition|Clear|Quit
```

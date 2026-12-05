# IHM – Multimodal interaction labs (UPSSITECH SRI 5A)

Labs of the [IHM course](https://github.com/truillet/upssitech/tree/master/SRI/5A/IHM),
all agents communicating over the [Ivy](https://github.com/truillet/ivy) software bus
(`127.255.255.255:2010`).

| Folder | Content |
|---|---|
| [FusionMultimodale/](FusionMultimodale/) | **Lab 3-5** – multimodal fusion engine ("put that there"): fusion engine, button-less palette, speech simulator, launcher, report ([RAPPORT.md](FusionMultimodale/RAPPORT.md), French PDF: [RAPPORT.pdf](FusionMultimodale/RAPPORT.pdf)) |
| [NDollarRecognizer/](NDollarRecognizer/) | **Lab 2** – $N multistroke gesture recognizer, Ivy agent with gesture learning |
| [OneDollarIvy/](OneDollarIvy/) | $1 gesture recognizer (Python version provided by the course) |
| [Palette/](Palette/) | Drawing palette in pygame (shape classes reused by the fusion palette) |
| [sra5/](sra5/) | Speech recognition agent (course binary) + grammars, incl. `grammaire_fusion.grxml` |
| [ppilot5/](ppilot5/) | Speech synthesis agent (course binary) |
| [demo.mp4](demo.mp4) | Demo video of the fusion project |

The chronograms of the multimodal commands are in [RAPPORT.md, section 4](FusionMultimodale/RAPPORT.md#4-timing--chronograms).

## Setup (Windows)

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Run the fusion project

```
cd FusionMultimodale; .\lancer_fusion.bat         # with sra5 (microphone)
cd FusionMultimodale; .\lancer_fusion.bat simu    # with the speech simulator
```

See [FusionMultimodale/README.md](FusionMultimodale/README.md) for running each agent separately
and for the tests.

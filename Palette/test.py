"""Simple Ivy receiver for Palette multimodale.

Run this script in a separate terminal before or while running logic.py.
It listens for PALETTE_INTERACTION messages and prints their contents.
"""

import re

from ivy.std_api import IvyBindMsg, IvyInit, IvyStart, IvyStop, IvyMainLoop

IVY_AGENT_NAME = "Palette test receiver"
MESSAGE_PATTERN = re.compile(
    r"^PALETTE_INTERACTION forme=(\S+) couleur=(\S+) x=(-?\d+) y=(-?\d+)$"
)


def on_palette_interaction(agent, forme, couleur, x, y):
    """Print the values captured from a Palette interaction message."""
    print(
        f"[Palette] forme={forme} | couleur={couleur} | "
        f"position=({x}, {y})",
        flush=True,
    )


def main():
    # Ivy callbacks receive the sending agent first, followed by regex groups.
    IvyInit(IVY_AGENT_NAME)
    IvyBindMsg(
        on_palette_interaction,
        MESSAGE_PATTERN.pattern,
    )

    try:
        IvyStart()
        print("Listening for Palette messages on the Ivy bus...", flush=True)
        print("Press Ctrl+C to stop.", flush=True)
        IvyMainLoop()
    except KeyboardInterrupt:
        print("\nStopping Ivy receiver...", flush=True)
    finally:
        IvyStop()


if __name__ == "__main__":
    main()

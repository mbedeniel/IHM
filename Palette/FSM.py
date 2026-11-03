"""Finite State Machine"""

from enum import Enum, auto

class FSM(Enum):
    INITIAL = auto()
    AFFICHER_FORMES = auto()
    DEPLACER_FORMES_SELECTION = auto()
    DEPLACER_FORMES_DESTINATION = auto()
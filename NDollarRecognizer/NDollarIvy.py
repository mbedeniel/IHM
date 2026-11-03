#!/usr/bin/env python
#
# $N multistroke gesture recognizer, Ivy agent.
# Requires pygame and ivy-python.
#
# Draw one or several strokes with the left mouse button. Recognition runs
# when the pen stays up for RECO_DELAY_MS (or on Enter / right click), and
# the result is sent on the Ivy bus:
#
#   NDollarIvy Template=<name> Confidence=<0.00-1.00> Strokes=<n>
#
# Name is NONE when the best score is under SCORE_THRESHOLD.
#
# Keys:
#   R recognition mode       L learn a new gesture (type its name, Enter)
#   T list templates         D delete the templates of the last result
#   E export templates       I import templates
#   P toggle Protractor      S toggle "same number of strokes"
#   C clear the canvas       H help          Esc quit
#

import json
import os
from enum import Enum, auto

import pygame
from ivy.std_api import IvyBindMsg, IvyInit, IvySendMsg, IvyStart, IvyStop

from default_gestures import default_gestures
from ndollar import MAX_STROKES, Recognizer

IVY_AGENT_NAME = "NDollarIvy"
IVY_BUS = "127.255.255.255:2010"
TEMPLATES_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "templates.json")

WIDTH, HEIGHT = 800, 640
RECO_DELAY_MS = 900
SCORE_THRESHOLD = 0.75   # arbitrary, as in OneDollarIvy

LEFT = 1
RIGHT = 3

BG = (150, 150, 150)
INK = (255, 255, 255)
TEXT = (0, 0, 0)
LEARN_BG = (170, 150, 120)

HELP_LINES = [
    "Draw with the left button, one or several strokes.",
    "Recognition after %d ms pen up, or Enter / right click." % RECO_DELAY_MS,
    "",
    "R  recognition mode       L  learn a new gesture",
    "T  list templates         D  delete last recognized gesture",
    "E  export templates       I  import templates",
    "P  toggle Protractor      S  toggle same number of strokes",
    "C  clear the canvas       Esc  quit",
    "",
    "Ivy out: NDollarIvy Template=<name> Confidence=<c> Strokes=<n>",
    "Ivy in : NDollarIvy Command=<Recognition|Clear|Quit>",
]


class FSM(Enum):
    RECOGNITION = auto()
    LEARNING_NAME = auto()     # typing the name of the new gesture
    LEARNING_DRAW = auto()     # drawing examples of the new gesture
    TEMPLATES = auto()
    HELP = auto()


class NDollarIvy:

    def __init__(self, screen):
        self.screen = screen
        self.font = pygame.font.SysFont("consolas", 16)
        self.font_big = pygame.font.SysFont("consolas", 22, bold=True)
        self.mae = FSM.RECOGNITION

        self.recognizer = Recognizer()
        self.use_protractor = False
        self.same_strokes = False

        self.strokes = []          # finished strokes of the current gesture
        self.current = None        # stroke being drawn
        self.last_pen_up = None    # ticks of the last stroke end

        self.last_result = None
        self.recognized_strokes = []
        self.learn_name = ""
        self.status = ""

        self.load_templates()

    # ------------------------------------------------------------------
    # Templates (learning module)
    # ------------------------------------------------------------------
    def load_templates(self, path=TEMPLATES_FILE):
        self.recognizer.delete_all()
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                self.recognizer.from_dict(json.load(f))
            self.status = "Templates imported from %s" % os.path.basename(path)
        else:
            self.recognizer.from_dict(default_gestures())
            self.status = "Default templates loaded"

    def save_templates(self, path=TEMPLATES_FILE):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.recognizer.to_dict(), f)
        self.status = "Templates exported to %s" % os.path.basename(path)

    def learn_current_gesture(self):
        if not self.strokes:
            self.status = "Draw the gesture before pressing Enter"
            return
        try:
            n = self.recognizer.add_gesture(self.learn_name, self.strokes)
            self.status = "'%s' learned (%d example(s)). Draw another one or press R" % (self.learn_name, n)
            self.save_templates()
        except ValueError as e:
            self.status = str(e)
        self.strokes = []

    # ------------------------------------------------------------------
    # Recognition
    # ------------------------------------------------------------------
    def recognize_current_gesture(self):
        strokes = [s for s in self.strokes if len(s) > 1]
        self.last_pen_up = None
        if sum(len(s) for s in strokes) < 10:
            self.status = "Not enough points - try again!"
            self.strokes = []
            return

        result = self.recognizer.recognize(strokes, self.same_strokes, self.use_protractor)
        name = result.name if result.score >= SCORE_THRESHOLD and result.name != "No match" else "NONE"
        self.last_result = (name, result)
        IvySendMsg("%s Template=%s Confidence=%.2f Strokes=%d" % (IVY_AGENT_NAME, name, result.score, len(strokes)))
        self.status = "Sent: Template=%s Confidence=%.2f (%.0f ms)" % (name, result.score, result.time_ms)
        self.recognized_strokes = strokes
        self.strokes = []

    # ------------------------------------------------------------------
    # Ivy remote control (optional): NDollarIvy Command=<Recognition|Clear|Quit>
    # ------------------------------------------------------------------
    def on_command(self, agent, command):
        pygame.event.post(pygame.event.Event(pygame.USEREVENT, command=command.lower()))

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def handle_event(self, event):
        if event.type == pygame.USEREVENT:
            if event.command == "clear":
                self.strokes = []
                self.last_result = None
            elif event.command == "recognition":
                self.mae = FSM.RECOGNITION
            elif event.command == "quit":
                return False

        elif event.type == pygame.KEYDOWN:
            return self.handle_key(event)

        elif self.mae in (FSM.RECOGNITION, FSM.LEARNING_DRAW):
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == LEFT:
                if self.mae == FSM.RECOGNITION and self.last_pen_up is None:
                    self.last_result = None   # new gesture
                self.current = [event.pos]
                self.last_pen_up = None
            elif event.type == pygame.MOUSEMOTION and self.current is not None:
                self.current.append(event.pos)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == LEFT and self.current is not None:
                self.current.append(event.pos)
                if len(self.strokes) < MAX_STROKES:
                    self.strokes.append(self.current)
                else:
                    self.status = "Maximum %d strokes per gesture" % MAX_STROKES
                self.current = None
                self.last_pen_up = pygame.time.get_ticks()
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == RIGHT and self.mae == FSM.RECOGNITION:
                self.recognize_current_gesture()
        return True

    def handle_key(self, event):
        if event.key == pygame.K_ESCAPE:
            if self.mae == FSM.RECOGNITION:
                return False
            self.mae = FSM.RECOGNITION
            self.strokes = []
            return True

        if self.mae == FSM.LEARNING_NAME:
            if event.key == pygame.K_RETURN and self.learn_name.strip():
                self.learn_name = self.learn_name.strip().replace(" ", "_")
                self.mae = FSM.LEARNING_DRAW
                self.strokes = []
                self.status = "Draw '%s' then press Enter (Backspace: clear)" % self.learn_name
            elif event.key == pygame.K_BACKSPACE:
                self.learn_name = self.learn_name[:-1]
            elif event.unicode and event.unicode.isprintable():
                self.learn_name += event.unicode
            return True

        if self.mae == FSM.LEARNING_DRAW:
            if event.key == pygame.K_RETURN:
                self.learn_current_gesture()
            elif event.key in (pygame.K_BACKSPACE, pygame.K_c):
                self.strokes = []
            elif event.key == pygame.K_r:
                self.mae = FSM.RECOGNITION
                self.strokes = []
                self.status = "Recognition mode"
            return True

        if event.key == pygame.K_RETURN and self.mae == FSM.RECOGNITION:
            self.recognize_current_gesture()
        elif event.key == pygame.K_r:
            self.mae = FSM.RECOGNITION
            self.status = "Recognition mode"
        elif event.key == pygame.K_l:
            self.mae = FSM.LEARNING_NAME
            self.learn_name = ""
            self.strokes = []
            self.status = "Type the name of the new gesture, then Enter"
        elif event.key == pygame.K_t:
            self.mae = FSM.TEMPLATES
        elif event.key == pygame.K_h:
            self.mae = FSM.HELP
        elif event.key == pygame.K_SPACE and self.mae in (FSM.TEMPLATES, FSM.HELP):
            self.mae = FSM.RECOGNITION
        elif event.key == pygame.K_e:
            self.save_templates()
        elif event.key == pygame.K_i:
            self.load_templates()
        elif event.key == pygame.K_d and self.last_result is not None and self.last_result[0] != "NONE":
            name = self.last_result[0]
            self.recognizer.delete_gesture(name)
            self.status = "Templates '%s' deleted (press E to save)" % name
            self.last_result = None
        elif event.key == pygame.K_p:
            self.use_protractor = not self.use_protractor
            self.status = "Matcher: %s" % ("Protractor" if self.use_protractor else "Golden section search")
        elif event.key == pygame.K_s:
            self.same_strokes = not self.same_strokes
            self.status = "Same number of strokes required: %s" % self.same_strokes
        elif event.key == pygame.K_c:
            self.strokes = []
            self.last_result = None
        return True

    def tick(self):
        """Automatic recognition once the pen has been up long enough."""
        if (self.mae == FSM.RECOGNITION and self.current is None and self.strokes
                and self.last_pen_up is not None
                and pygame.time.get_ticks() - self.last_pen_up >= RECO_DELAY_MS):
            self.recognize_current_gesture()

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def text(self, s, pos, big=False):
        self.screen.blit((self.font_big if big else self.font).render(s, True, TEXT), pos)

    def draw_strokes(self, strokes, color):
        for stroke in strokes:
            if len(stroke) > 1:
                pygame.draw.lines(self.screen, color, False, stroke, 3)
            pygame.draw.circle(self.screen, color, stroke[0], 5)

    def draw(self):
        if self.mae == FSM.TEMPLATES:
            self.screen.fill(BG)
            self.text("Templates (space: back)", (20, 15), True)
            for i, (name, n) in enumerate(self.recognizer.gesture_names().items()):
                self.text("%-20s %d example(s)" % (name, n), (30, 60 + 22 * i))
            return

        if self.mae == FSM.HELP:
            self.screen.fill(BG)
            self.text("$N Recognizer - help (space: back)", (20, 15), True)
            for i, line in enumerate(HELP_LINES):
                self.text(line, (30, 60 + 22 * i))
            return

        self.screen.fill(LEARN_BG if self.mae in (FSM.LEARNING_NAME, FSM.LEARNING_DRAW) else BG)
        if self.last_result is not None and not self.strokes and self.current is None:
            self.draw_strokes(self.recognized_strokes, (220, 220, 220))
        self.draw_strokes(self.strokes, INK)
        if self.current:
            self.draw_strokes([self.current], INK)

        if self.mae == FSM.RECOGNITION:
            self.text("$N_Recognizer - recognition", (10, 10), True)
            self.text("Gestures: " + ", ".join(self.recognizer.gesture_names()), (10, 40))
            if self.last_result is not None:
                name, result = self.last_result
                self.text("Recognized: %s" % name, (10, 65), True)
                self.text("Best: %s  score %.2f%%" % (result.name, result.score * 100), (10, 92))
        elif self.mae == FSM.LEARNING_NAME:
            self.text("Learning - gesture name: %s_" % self.learn_name, (10, 10), True)
        else:
            self.text("Learning '%s' - %d stroke(s) drawn" % (self.learn_name, len(self.strokes)), (10, 10), True)

        matcher = "Protractor" if self.use_protractor else "GSS"
        self.text("[%s%s]  H: help" % (matcher, ", same #strokes" if self.same_strokes else ""), (10, HEIGHT - 50))
        self.text(self.status, (10, HEIGHT - 26))


def main():
    pygame.init()
    pygame.font.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("$N_Recognizer")
    clock = pygame.time.Clock()

    app = NDollarIvy(screen)

    IvyInit(IVY_AGENT_NAME, "%s is ready" % IVY_AGENT_NAME)
    IvyBindMsg(app.on_command, "^%s Command=(\\S+)" % IVY_AGENT_NAME)
    IvyStart(IVY_BUS)

    running = True
    try:
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif not app.handle_event(event):
                    running = False
            app.tick()
            app.draw()
            pygame.display.flip()
            clock.tick(100)
    finally:
        pygame.quit()
        IvyStop()


if __name__ == "__main__":
    main()

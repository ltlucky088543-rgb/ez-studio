#!/usr/bin/env python3
"""
EZ Studio - make EZ programs by dragging blocks or typing code, and watch
sprites act them out on a stage.

    python studio.py                  open the studio in your web browser
    python studio.py my_program.ez    open the studio with that program loaded

The studio is a tiny web server that only this computer can reach. The page
(studio.html) is the editor and the stage. This file runs programs with the
real EZ interpreter (ez.py) and streams what happens to the page.

How a program runs:
  * A project has code for the Stage plus code for each sprite.
  * Press Run: the Stage's code starts first, then every sprite's code runs
    at the same time. Variables the Stage makes are shared by every sprite.
  * "when" blocks (when key pressed, when I receive, ...) start new scripts
    when their event happens. A sprite can have many scripts running at once.
  * Clones are copies of a sprite with their own variables.
"""

import colorsys
import copy
import itertools
import json
import math
import os
import queue
import random
import re
import sys
import textwrap
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

import ez

ROOT = Path(__file__).resolve().parent
PAGE = ROOT / "studio.html"
MY_PROGRAMS = ROOT / "my programs"
EXAMPLES = ROOT / "examples"

FRAME = 1 / 30           # a loop that changes the stage runs one round per frame
HALF_W, HALF_H = 240, 180
RADIUS = 18              # how big a sprite is at size 100, for touching and edges
MAX_CLONES = 300
LISTENING_HATS = {"key", "clicked", "timer", "loudness"}  # events that come from outside
STACK_LOCK = threading.Lock()

KEY_NAMES = {" ": "space", "spacebar": "space", "space bar": "space", "return": "enter",
             "left arrow": "left", "right arrow": "right", "up arrow": "up",
             "down arrow": "down"}

# Sounds are made up on the spot by the page (studio.html). Seconds each one lasts:
SOUNDS = {"pop": 0.15, "beep": 0.3, "boing": 0.55, "coin": 0.45, "laser": 0.4, "jump": 0.35,
          "whoosh": 0.6, "explosion": 1.0, "chime": 1.2, "click": 0.06, "zap": 0.3,
          "meow": 0.7, "win": 0.9, "lose": 1.0}
DRUMS = ["snare drum", "bass drum", "side stick", "crash cymbal", "open hi-hat", "closed hi-hat",
         "tambourine", "hand clap", "claves", "wood block", "cowbell", "triangle", "bongo",
         "conga", "cabasa", "guiro", "vibraslap", "cuica"]
INSTRUMENTS = ["piano", "electric piano", "organ", "guitar", "electric guitar", "bass",
               "pizzicato", "cello", "trombone", "clarinet", "saxophone", "flute", "wooden flute",
               "bassoon", "choir", "vibraphone", "music box", "steel drum", "marimba",
               "synth lead", "synth pad"]
VOICES = ["alto", "tenor", "squeak", "giant", "kitten"]
LANGUAGES = {"english": "en-US", "spanish": "es-ES", "french": "fr-FR", "german": "de-DE",
             "italian": "it-IT", "portuguese": "pt-BR", "dutch": "nl-NL", "russian": "ru-RU",
             "japanese": "ja-JP", "chinese": "zh-CN", "mandarin": "zh-CN", "korean": "ko-KR",
             "hindi": "hi-IN", "arabic": "ar-SA", "turkish": "tr-TR", "polish": "pl-PL",
             "swedish": "sv-SE", "danish": "da-DK", "norwegian": "nb-NO", "welsh": "cy-GB",
             "romanian": "ro-RO", "greek": "el-GR", "finnish": "fi-FI", "czech": "cs-CZ"}
PROPERTY_SENSORS = {"x_of": "x", "y_of": "y", "direction_of": "direction", "size_of": "size",
                    "volume_of": "volume", "costume_number_of": "costume_number",
                    "costume_name_of": "costume_name"}

CSS_COLORS = dict(pair.split(":") for pair in (
    "aliceblue:f0f8ff antiquewhite:faebd7 aqua:00ffff aquamarine:7fffd4 azure:f0ffff beige:f5f5dc "
    "bisque:ffe4c4 black:000000 blanchedalmond:ffebcd blue:0000ff blueviolet:8a2be2 brown:a52a2a "
    "burlywood:deb887 cadetblue:5f9ea0 chartreuse:7fff00 chocolate:d2691e coral:ff7f50 "
    "cornflowerblue:6495ed cornsilk:fff8dc crimson:dc143c cyan:00ffff darkblue:00008b "
    "darkcyan:008b8b darkgoldenrod:b8860b darkgray:a9a9a9 darkgreen:006400 darkgrey:a9a9a9 "
    "darkkhaki:bdb76b darkmagenta:8b008b darkolivegreen:556b2f darkorange:ff8c00 "
    "darkorchid:9932cc darkred:8b0000 darksalmon:e9967a darkseagreen:8fbc8f darkslateblue:483d8b "
    "darkslategray:2f4f4f darkslategrey:2f4f4f darkturquoise:00ced1 darkviolet:9400d3 "
    "deeppink:ff1493 deepskyblue:00bfff dimgray:696969 dimgrey:696969 dodgerblue:1e90ff "
    "firebrick:b22222 floralwhite:fffaf0 forestgreen:228b22 fuchsia:ff00ff gainsboro:dcdcdc "
    "ghostwhite:f8f8ff gold:ffd700 goldenrod:daa520 gray:808080 green:008000 greenyellow:adff2f "
    "grey:808080 honeydew:f0fff0 hotpink:ff69b4 indianred:cd5c5c indigo:4b0082 ivory:fffff0 "
    "khaki:f0e68c lavender:e6e6fa lavenderblush:fff0f5 lawngreen:7cfc00 lemonchiffon:fffacd "
    "lightblue:add8e6 lightcoral:f08080 lightcyan:e0ffff lightgoldenrodyellow:fafad2 "
    "lightgray:d3d3d3 lightgreen:90ee90 lightgrey:d3d3d3 lightpink:ffb6c1 lightsalmon:ffa07a "
    "lightseagreen:20b2aa lightskyblue:87cefa lightslategray:778899 lightslategrey:778899 "
    "lightsteelblue:b0c4de lightyellow:ffffe0 lime:00ff00 limegreen:32cd32 linen:faf0e6 "
    "magenta:ff00ff maroon:800000 mediumaquamarine:66cdaa mediumblue:0000cd mediumorchid:ba55d3 "
    "mediumpurple:9370db mediumseagreen:3cb371 mediumslateblue:7b68ee mediumspringgreen:00fa9a "
    "mediumturquoise:48d1cc mediumvioletred:c71585 midnightblue:191970 mintcream:f5fffa "
    "mistyrose:ffe4e1 moccasin:ffe4b5 navajowhite:ffdead navy:000080 oldlace:fdf5e6 olive:808000 "
    "olivedrab:6b8e23 orange:ffa500 orangered:ff4500 orchid:da70d6 palegoldenrod:eee8aa "
    "palegreen:98fb98 paleturquoise:afeeee palevioletred:db7093 papayawhip:ffefd5 "
    "peachpuff:ffdab9 peru:cd853f pink:ffc0cb plum:dda0dd powderblue:b0e0e6 purple:800080 "
    "rebeccapurple:663399 red:ff0000 rosybrown:bc8f8f royalblue:4169e1 saddlebrown:8b4513 "
    "salmon:fa8072 sandybrown:f4a460 seagreen:2e8b57 seashell:fff5ee sienna:a0522d silver:c0c0c0 "
    "skyblue:87ceeb slateblue:6a5acd slategray:708090 slategrey:708090 snow:fffafa "
    "springgreen:00ff7f steelblue:4682b4 tan:d2b48c teal:008080 thistle:d8bfd8 tomato:ff6347 "
    "turquoise:40e0d0 violet:ee82ee wheat:f5deb3 white:ffffff whitesmoke:f5f5f5 yellow:ffff00 "
    "yellowgreen:9acd32").split())

_current = threading.local()  # which script is running on this thread


def clamp(value, low, high):
    return max(low, min(high, value))


def tidy(number):
    """Round off tiny float errors, so moving right lands on y = 0 and not 6e-17."""
    return ez.normalize(round(number, 6))


def as_number(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_color(text):
    """"red", "#f00", "#ff0000" or "rgb(255, 0, 0)" -> (r, g, b, alpha), or None."""
    t = str(text).strip().lower()
    if t in CSS_COLORS:
        t = "#" + CSS_COLORS[t]
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", t)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0
    m = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)", t)
    if m:
        r, g, b = (clamp(int(v), 0, 255) for v in m.groups()[:3])
        return r, g, b, clamp(float(m.group(4) or 1), 0, 1)
    return None


def language_code(text):
    t = text.strip()
    if t.lower() in LANGUAGES:
        return LANGUAGES[t.lower()]
    if re.fullmatch(r"[a-zA-Z]{2,3}(-[a-zA-Z]{2,4})?", t):
        return t
    raise ez.EZError(f'I don\'t know the language "{text}". Try one of: '
                     + ", ".join(name.title() for name in LANGUAGES))


def mark_touched():
    """Tell the running script it used the stage, so its loop waits for the next frame."""
    io = getattr(_current, "io", None)
    if io is not None:
        io.touched = True


# ======================================================================
#  The stage: the world all sprites share
# ======================================================================

class World:
    def __init__(self, emit):
        self.emit = emit
        self.lock = threading.RLock()
        self.keys = set()
        self.mouse_x = 0
        self.mouse_y = 0
        self.mouse_is_down = False
        self.loudness = -1
        self.mic_asked = False
        self.clients = lambda: 0          # replaced by the Studio: how many pages are open
        self.queries = {}
        self.query_ids = itertools.count(1)
        self.run = None
        self.stage = None
        self.reset([])

    def reset(self, specs, pictures=None):
        with self.lock:
            # how far each drawn costume reaches from its middle, for touching and edges
            self.picture_radius = {str(k): as_number(v, RADIUS) for k, v in (pictures or {}).items()}
            self.sprites = {}
            self.layers = []              # sprite ids from back to front
            for i, spec in enumerate(specs):
                self.sprites[i] = Sprite(self, i, spec)
                self.layers.append(i)
            self.next_id = len(specs)
            self.backdrops = ["white"]
            self.backdrop = "white"
            self.answer = ""
            self.timer_start = time.monotonic()
            self.monitors = {}

    # ---- sprites ----

    def all_sprites(self):
        with self.lock:
            return list(self.sprites.values())

    def find(self, name, everyone=False):
        wanted = str(name).strip().lower()
        found = [s for s in self.all_sprites() if s.name.lower() == wanted]
        if everyone:
            return found
        originals = [s for s in found if not s.is_clone]
        return (originals or found or [None])[0]

    def sprite_named(self, name):
        sprite = self.find(name)
        if sprite is None:
            names = ", ".join(f'"{s.name}"' for s in self.all_sprites() if not s.is_clone)
            raise ez.EZError(f'There\'s no sprite called "{name}". The sprites are: {names or "none"}')
        return sprite

    def emit_layers(self):
        with self.lock:
            order = list(self.layers)
        self.emit({"type": "layers", "order": order})

    def add_clone(self, source):
        with self.lock:
            clone = source.copy_as_clone(self.next_id)
            self.next_id += 1
            self.sprites[clone.id] = clone
            index = self.layers.index(source.id) if source.id in self.layers else len(self.layers)
            self.layers.insert(index, clone.id)  # just behind the sprite it copies
        self.emit_layers()
        return clone

    def remove_sprite(self, sprite):
        with self.lock:
            self.sprites.pop(sprite.id, None)
            if sprite.id in self.layers:
                self.layers.remove(sprite.id)
        self.emit({"type": "remove", "id": sprite.id})
        self.emit_layers()

    def move_layer(self, sprite, way, amount):
        with self.lock:
            if sprite.id not in self.layers:
                return
            index = self.layers.index(sprite.id)
            self.layers.remove(sprite.id)
            if way == "front":
                index = len(self.layers)
            elif way == "back":
                index = 0
            else:
                step = int(amount or 0)
                index = clamp(index + step if way == "forward" else index - step, 0, len(self.layers))
            self.layers.insert(index, sprite.id)
        self.emit_layers()

    def property_of(self, prop, name):
        if str(name).strip().lower() == "stage":
            if prop == "volume":
                return self.stage.volume if self.stage else 100
            if prop == "costume_number":
                return self.get_value("backdrop_number")
            if prop == "costume_name":
                return self.backdrop
            raise ez.EZError(f"The Stage doesn't have a {prop.replace('_', ' ')}.")
        s = self.sprite_named(name)
        return {"x": s.x, "y": s.y, "direction": s.direction, "size": s.size, "volume": s.volume,
                "costume_number": s.costume_index + 1, "costume_name": s.costume or "turtle"}[prop]

    def variable_of(self, var, name):
        if str(name).strip().lower() == "stage":
            values = self.run.shared_vars if self.run else {}
        else:
            sprite = self.sprite_named(name)
            values = sprite.runtime.globals.vars if sprite.runtime else {}
        value = values.get(var, 0)
        return 0 if isinstance(value, (ez.Function, ez.Builtin)) else value

    # ---- backdrops, pen, keys, values ----

    def switch_backdrop(self, value, wait, io):
        if ez.is_number(value):
            name = self.backdrops[(int(round(value)) - 1) % len(self.backdrops)]
        else:
            name = str(value)
        self.backdrop = name
        self.emit({"type": "world", "bg": name})
        if self.run is not None:
            self.run.backdrop_switched(name, wait, io)

    def next_backdrop(self, io):
        names = self.backdrops
        index = names.index(self.backdrop) if self.backdrop in names else -1
        self.switch_backdrop(names[(index + 1) % len(names)], False, io)

    def set_backdrops(self, names):
        self.backdrops = list(names)
        self.switch_backdrop(names[0], False, None)

    def erase_all(self):
        for sprite in self.all_sprites():
            sprite.lines = []
        self.emit({"type": "erase"})

    def key_pressed(self, key):
        key = key.strip().lower()
        key = KEY_NAMES.get(key, key)
        if key == "any":
            return bool(self.keys)
        return key in self.keys

    def get_value(self, name):
        """Values about the whole stage. None means it isn't one of these."""
        if name == "mouse_x":
            return tidy(self.mouse_x)
        if name == "mouse_y":
            return tidy(self.mouse_y)
        if name == "timer":
            return tidy(round(time.monotonic() - self.timer_start, 3))
        if name == "loudness":
            if not self.mic_asked:  # ask the page to start listening to the microphone
                self.mic_asked = True
                self.emit({"type": "mic"})
            return self.loudness
        if name == "backdrop_number":
            return self.backdrops.index(self.backdrop) + 1 if self.backdrop in self.backdrops else 0
        if name == "backdrop_name":
            return self.backdrop
        if name == "answer":
            return ez.auto_number(self.answer)
        return None

    # ---- asking the page (it can see colors on the screen, and it can talk) ----

    def ask_page(self, request, default, timeout=0.6, io=None):
        if not self.clients():
            return default
        qid = next(self.query_ids)
        event, box = threading.Event(), {}
        with self.lock:
            self.queries[qid] = (event, box)
        self.emit(dict(request, type="query", qid=qid))
        deadline = time.monotonic() + timeout
        try:
            while not event.wait(0.05):
                if io is not None:
                    io.check_stop()
                if time.monotonic() > deadline:
                    return default
        finally:
            with self.lock:
                self.queries.pop(qid, None)
        return box.get("result", default)

    def answer_query(self, qid, result):
        with self.lock:
            entry = self.queries.get(qid)
        if entry:
            entry[1]["result"] = result
            entry[0].set()

    # ---- variable monitors (show variable score) ----

    def monitor(self, runtime, show, what, name):
        owner = runtime.original()
        key = f"{owner.key}/{name}"
        with self.lock:
            if show:
                self.monitors[key] = (owner, what, name)
            else:
                self.monitors.pop(key, None)

    def monitor_items(self):
        with self.lock:
            entries = list(self.monitors.items())
        items = []
        for key, (rt, what, name) in entries:
            env = rt.globals.find(name)
            value = env.vars[name] if env is not None and not env.is_builtin else None
            local = env is rt.globals and rt.key != "stage"
            label = f"{rt.target.name}: {name}" if local else name
            if what == "list":
                texts = [ez.to_text(v) for v in value] if isinstance(value, list) else []
                items.append({"id": key, "label": label, "items": texts})
            else:
                items.append({"id": key, "label": label,
                              "value": "" if value is None else ez.to_text(value)})
        return items


# ======================================================================
#  Targets: the Stage and each sprite
# ======================================================================

class Target:
    """What both sprites and the Stage can do: sound, music, speech, backdrops, events."""

    is_sprite = False

    def __init__(self, world):
        self.world = world
        self.runtime = None
        self.volume = 100
        self.sound_effects = {"pitch": 0, "pan": 0}
        self.tempo = 60
        self.instrument = 1
        self.voice = "alto"
        self.language = "en-US"

    def only_sprites(self):
        raise ez.EZError("The Stage can't do that - only sprites can move, turn, draw, change "
                         "costume or size, or check what they touch. Put this in a sprite's code.")

    def flush(self):
        pass

    def set_bubble(self, text, think=False):
        pass

    def get_value(self, name):
        if name == "volume":
            return self.volume
        if name == "tempo":
            return self.tempo
        value = self.world.get_value(name)
        if value is None:
            self.only_sprites()
        return value

    # ---- sound ----

    def sound_info(self):
        return {"volume": self.volume, "pitch": self.sound_effects["pitch"],
                "pan": self.sound_effects["pan"]}

    def play_sound(self, name, wait, io):
        key = name.strip().lower()
        if key not in SOUNDS:
            raise ez.EZError(f'There\'s no sound called "{name}". Try one of: ' + ", ".join(SOUNDS))
        self.flush()
        self.world.emit(dict(self.sound_info(), type="sound", sound=key))
        if wait:
            io.pause(SOUNDS[key] / 2 ** (self.sound_effects["pitch"] / 120))

    def stop_sounds(self):
        self.world.emit({"type": "stop_sounds"})

    def seconds_for(self, beats):
        return max(0, beats) * 60 / self.tempo

    def play_drum(self, number, beats, io):
        drum = int(round(number))
        if not 1 <= drum <= len(DRUMS):
            raise ez.EZError(f"Drums go from 1 to {len(DRUMS)}.")
        self.flush()
        self.world.emit(dict(self.sound_info(), type="drum", drum=drum))
        io.pause(self.seconds_for(beats))

    def play_note(self, note, beats, io):
        seconds = self.seconds_for(beats)
        self.flush()
        self.world.emit(dict(self.sound_info(), type="note", note=clamp(note, 0, 130),
                             instrument=self.instrument, seconds=seconds))
        io.pause(seconds)

    def rest(self, beats, io):
        io.pause(self.seconds_for(beats))

    def setting(self, name, op, value):
        if name == "size":
            self.change_size(op, value)
        elif name == "volume":
            self.volume = tidy(clamp(value if op == "set" else self.volume + value, 0, 100))
        elif name == "tempo":
            self.tempo = tidy(clamp(value if op == "set" else self.tempo + value, 20, 500))
        elif name == "instrument":
            number = int(round(value))
            if not 1 <= number <= len(INSTRUMENTS):
                raise ez.EZError(f"Instruments go from 1 to {len(INSTRUMENTS)}.")
            self.instrument = number
        elif name == "voice":
            voice = value.strip().lower()
            if voice not in VOICES:
                raise ez.EZError("The voices are: " + ", ".join(f'"{v}"' for v in VOICES))
            self.voice = voice
        elif name == "language":
            self.language = language_code(value)
        else:
            raise ez.EZError(f"I don't know how to set {name}.")

    def effect(self, op, name, value):
        if name in ez.SOUND_EFFECTS:
            new = value if op == "set" else self.sound_effects[name] + value
            self.sound_effects[name] = tidy(clamp(new, -360, 360) if name == "pitch" else clamp(new, -100, 100))
        else:
            self.graphic_effect(op, name, value)

    def clear_effects(self, which):
        if which == "sound":
            self.sound_effects = {"pitch": 0, "pan": 0}
        else:
            self.clear_graphic_effects()

    def speak(self, text, io):
        words = text
        if self.voice == "kitten":
            words = " ".join("meow" for _ in text.split()) or "meow"
        self.flush()
        self.world.ask_page({"kind": "speak", "text": words, "voice": self.voice,
                             "language": self.language, "volume": self.volume},
                            None, timeout=4 + len(words) * 0.15, io=io)

    # ---- the whole stage ----

    def switch_backdrop(self, value, wait, io):
        self.world.switch_backdrop(value, wait, io)

    def next_backdrop(self, io):
        self.world.next_backdrop(io)

    def set_backdrops(self, names):
        self.world.set_backdrops(names)

    def erase_all(self):
        self.world.erase_all()

    def key_pressed(self, key):
        mark_touched()
        return self.world.key_pressed(key)

    def monitor(self, show, what, name):
        self.world.monitor(self.runtime, show, what, name)

    # ---- events and clones ----

    def broadcast(self, message, wait, io):
        self.runtime.run.broadcast(message, wait, io)

    def stop_other_scripts(self, io):
        self.runtime.stop_scripts(keep=io)

    def create_clone(self, name):
        self.runtime.run.create_clone(self.runtime, name)

    def delete_clone(self):
        self.runtime.run.delete_clone(self.runtime)

    # ---- sensing ----

    def sense(self, name, args):
        if name == "mouse_down":
            mark_touched()
            return self.world.mouse_is_down
        if name in PROPERTY_SENSORS:
            return self.world.property_of(PROPERTY_SENSORS[name], ez.to_text(args[0]))
        if name == "variable_of":
            return self.world.variable_of(ez.to_text(args[0]), ez.to_text(args[1]))
        self.only_sprites()


class StageTarget(Target):
    """What the Stage's own code works with."""

    id = "stage"
    name = "Stage"
    is_clone = False

    def __getattr__(self, name):  # anything only sprites can do
        if name.startswith("__"):
            raise AttributeError(name)

        def refuse(*args, **kwargs):
            self.only_sprites()
        return refuse


DEFAULT_PEN = (37, 99, 235)  # a nice blue


class Sprite(Target):
    is_sprite = True

    def __init__(self, world, sprite_id, spec):
        super().__init__(world)
        self.id = sprite_id
        self.name = str(spec.get("name") or f"Sprite{sprite_id + 1}")
        costume = spec.get("costume")
        self.costumes = [str(costume) if costume and costume != "turtle" else None]
        self.costume_index = 0
        self.x = tidy(clamp(as_number(spec.get("x")), -HALF_W, HALF_W))
        self.y = tidy(clamp(as_number(spec.get("y")), -HALF_H, HALF_H))
        self.direction = 90      # 0 = up, 90 = right, 180 = down, 270 = left
        self.visible = True
        self.bubble = None
        self.thinking = False
        self.size = 100
        self.effects = dict.fromkeys(ez.GRAPHIC_EFFECTS, 0)
        self.rotation = "all around"
        self.draggable = False
        self.pen_is_down = False
        h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in DEFAULT_PEN))
        self.pen_hsv = [h * 100, s * 100, v * 100]
        self.pen_transparency = 0
        self.pen_color = "#2563eb"
        self.pen_size = 3
        self.lines = []          # pen lines (and stamps) the page hasn't drawn yet
        self.dirty = True        # something changed that the page hasn't seen
        self.is_clone = False

    @property
    def costume(self):
        return self.costumes[self.costume_index]

    def state(self):
        return {"x": self.x, "y": self.y, "dir": self.direction, "visible": self.visible,
                "costume": self.costume, "bubble": self.bubble, "think": self.thinking,
                "name": self.name, "size": self.size, "rotation": self.rotation,
                "effects": {k: v for k, v in self.effects.items() if v},
                "draggable": self.draggable}

    def changed(self):
        self.dirty = True
        mark_touched()

    def flush(self):
        """Send whatever changed to the page."""
        if self.dirty or self.lines:
            lines, self.lines = self.lines, []
            self.dirty = False
            self.world.emit({"type": "sprite", "id": self.id, "state": self.state(), "lines": lines})

    def copy_as_clone(self, new_id):
        clone = copy.copy(self)
        clone.id = new_id
        clone.is_clone = True
        clone.runtime = None
        clone.costumes = list(self.costumes)
        clone.effects = dict(self.effects)
        clone.sound_effects = dict(self.sound_effects)
        clone.pen_hsv = list(self.pen_hsv)
        clone.lines = []
        clone.bubble = None
        clone.thinking = False
        clone.dirty = True
        return clone

    def get_value(self, name):
        if name in ("x_position", "y_position", "direction", "size", "costume_number", "costume_name"):
            mark_touched()
            return {"x_position": self.x, "y_position": self.y, "direction": self.direction,
                    "size": self.size, "costume_number": self.costume_index + 1,
                    "costume_name": self.costume or "turtle"}[name]
        return super().get_value(name)

    def set_value(self, name, value):
        if name == "x_position":
            self.go_to(value, self.y)
        elif name == "y_position":
            self.go_to(self.x, value)
        else:
            self.point(value)

    # ---- moving ----

    def radius(self):
        base = self.world.picture_radius.get(self.costume, RADIUS) if self.costume else RADIUS
        return base * self.size / 100

    def go_to(self, x, y, draw=True):
        x = tidy(clamp(x, -HALF_W, HALF_W))
        y = tidy(clamp(y, -HALF_H, HALF_H))
        if draw and self.pen_is_down and (x, y) != (self.x, self.y):
            self.lines.append([self.x, self.y, x, y, self.pen_color, self.pen_size])
        self.x, self.y = x, y
        self.changed()

    def move(self, steps, way=None):
        if way is None:
            angle = math.radians(self.direction)
            dx, dy = math.sin(angle), math.cos(angle)
        else:
            dx, dy = {"right": (1, 0), "left": (-1, 0), "up": (0, 1), "down": (0, -1)}[way]
        self.go_to(self.x + steps * dx, self.y + steps * dy)

    def turn(self, degrees):
        self.point(self.direction + degrees)

    def point(self, direction):
        self.direction = tidy(direction % 360)
        self.changed()

    def place_xy(self, place):
        """Where random, mouse or another sprite is."""
        key = place.strip().lower()
        if key in ("random", "random position"):
            return random.randint(-HALF_W, HALF_W), random.randint(-HALF_H, HALF_H)
        if key in ("mouse", "mouse-pointer", "mouse pointer", "mouse_pointer"):
            return self.world.mouse_x, self.world.mouse_y
        other = self.world.sprite_named(place)
        return other.x, other.y

    def go_to_place(self, place):
        self.go_to(*self.place_xy(place))

    def point_towards(self, place):
        if place.strip().lower() in ("random", "random position"):
            self.point(random.randint(0, 359))
            return
        x, y = self.place_xy(place)
        dx, dy = x - self.x, y - self.y
        if dx or dy:
            self.point(math.degrees(math.atan2(dx, dy)))

    def glide(self, x, y, seconds, io):
        start_x, start_y, start = self.x, self.y, time.monotonic()
        while seconds > 0:
            t = (time.monotonic() - start) / seconds
            if t >= 1:
                break
            self.go_to(start_x + (x - start_x) * t, start_y + (y - start_y) * t)
            io.frame()
        self.go_to(x, y)
        self.flush()

    def glide_to_place(self, place, seconds, io):
        self.glide(*self.place_xy(place), seconds, io)

    def touching_edge(self):
        mark_touched()
        r = self.radius()
        return abs(self.x) >= HALF_W - r or abs(self.y) >= HALF_H - r

    def bounce(self):
        r = min(self.radius(), HALF_H - 1)
        angle = math.radians(self.direction)
        dx, dy = math.sin(angle), math.cos(angle)
        direction = self.direction
        if (self.x >= HALF_W - r and dx > 0) or (self.x <= r - HALF_W and dx < 0):
            direction = -direction
        if (self.y >= HALF_H - r and dy > 0) or (self.y <= r - HALF_H and dy < 0):
            direction = 180 - direction
        self.point(direction)
        inside_x = clamp(self.x, r - HALF_W, HALF_W - r)
        inside_y = clamp(self.y, r - HALF_H, HALF_H - r)
        if (inside_x, inside_y) != (self.x, self.y):
            self.go_to(inside_x, inside_y)

    def set_rotation_style(self, style):
        key = style.strip().lower().replace("’", "'").replace("_", " ")
        styles = {"left-right": "left-right", "left right": "left-right",
                  "don't rotate": "don't rotate", "dont rotate": "don't rotate",
                  "do not rotate": "don't rotate", "all around": "all around"}
        if key not in styles:
            raise ez.EZError('The rotation styles are "left-right", "don\'t rotate" and "all around".')
        self.rotation = styles[key]
        self.changed()

    def set_drag_mode(self, mode):
        key = mode.strip().lower()
        if key not in ("draggable", "not draggable"):
            raise ez.EZError('The drag modes are "draggable" and "not draggable".')
        self.draggable = key == "draggable"
        self.changed()

    # ---- other sprites and the mouse ----

    def touching(self, name):
        mark_touched()
        key = str(name).strip().lower()
        if key == "edge":
            return self.touching_edge()
        if key in ("mouse", "mouse-pointer", "mouse pointer", "mouse_pointer"):
            return self.visible and math.hypot(self.x - self.world.mouse_x,
                                               self.y - self.world.mouse_y) < self.radius() + 4
        others = self.world.find(name, everyone=True)
        if not others:
            self.world.sprite_named(name)  # says which sprites there are
        return self.visible and any(
            o is not self and o.visible
            and math.hypot(self.x - o.x, self.y - o.y) < self.radius() + o.radius()
            for o in others)

    def distance_to(self, name):
        mark_touched()
        key = str(name).strip().lower()
        if key in ("mouse", "mouse-pointer", "mouse pointer", "mouse_pointer"):
            x, y = self.world.mouse_x, self.world.mouse_y
        else:
            other = self.world.sprite_named(name)
            x, y = other.x, other.y
        return tidy(math.hypot(self.x - x, self.y - y))

    def sense(self, name, args):
        if name in ("touching_color", "color_touching"):
            mark_touched()
            self.flush()
            colors = [ez.to_text(a) for a in args]
            return bool(self.world.ask_page({"kind": name, "id": self.id, "colors": colors}, False))
        return super().sense(name, args)

    # ---- looks ----

    def set_bubble(self, text, think=False):
        self.bubble = text or None
        self.thinking = bool(think and text)
        self.changed()

    def set_visible(self, visible):
        self.visible = visible
        self.changed()

    def set_costume(self, costume):
        if costume in self.costumes:
            self.costume_index = self.costumes.index(costume)
        else:
            self.costumes[self.costume_index] = costume
        self.changed()

    def set_costume_number(self, number):
        self.costume_index = (int(round(number)) - 1) % len(self.costumes)
        self.changed()

    def next_costume(self):
        self.costume_index = (self.costume_index + 1) % len(self.costumes)
        self.changed()

    def set_costumes(self, costumes):
        self.costumes = list(costumes)
        self.costume_index = 0
        self.changed()

    def change_size(self, op, value):
        self.size = tidy(clamp(value if op == "set" else self.size + value, 5, 1000))
        self.changed()

    def graphic_effect(self, op, name, value):
        new = value if op == "set" else self.effects[name] + value
        if name == "ghost":
            new = clamp(new, 0, 100)
        elif name == "brightness":
            new = clamp(new, -100, 100)
        self.effects[name] = tidy(new)
        self.changed()

    def clear_graphic_effects(self):
        self.effects = dict.fromkeys(ez.GRAPHIC_EFFECTS, 0)
        self.changed()

    def move_layer(self, way, amount):
        self.world.move_layer(self, way, amount)
        mark_touched()

    # ---- pen ----

    def set_pen(self, down):
        self.pen_is_down = down

    def set_pen_color(self, color):
        if ez.is_number(color):  # a number picks a color from the rainbow (0 to 100)
            self.pen_hsv[0] = color % 100
            self.update_pen()
            return
        rgba = parse_color(color)
        if rgba is None:
            self.pen_color = color  # the page may still know it
            return
        r, g, b, a = rgba
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        self.pen_hsv = [h * 100, s * 100, v * 100]
        self.pen_transparency = (1 - a) * 100
        self.update_pen()

    def pen_param(self, op, param, value):
        if param == "size":
            self.set_pen_size(value if op == "set" else self.pen_size + value)
            return
        if param == "transparency":
            current = self.pen_transparency
        else:
            index = {"color": 0, "saturation": 1, "brightness": 2}[param]
            current = self.pen_hsv[index]
        new = value if op == "set" else current + value
        new = new % 100 if param == "color" else clamp(new, 0, 100)
        if param == "transparency":
            self.pen_transparency = new
        else:
            self.pen_hsv[index] = new
        self.update_pen()

    def update_pen(self):
        h, s, v = self.pen_hsv
        r, g, b = colorsys.hsv_to_rgb(h / 100, s / 100, v / 100)
        alpha = round(1 - self.pen_transparency / 100, 3)
        self.pen_color = f"rgba({round(r * 255)}, {round(g * 255)}, {round(b * 255)}, {alpha})"

    def set_pen_size(self, size):
        self.pen_size = clamp(size, 1, 1200)

    def stamp(self):
        self.lines.append({"stamp": self.state()})
        mark_touched()


# ======================================================================
#  Running scripts
# ======================================================================

class EvalIO:
    """For working out values outside any script, like the key in a 'when' block."""

    fast = 0

    def __init__(self, target):
        self.stage = target

    def value(self, name):
        return self.stage.get_value(name)


class StudioIO:
    """Like ez.ConsoleIO, but for one running script in the studio."""

    def __init__(self, run, script):
        self.run = run
        self.world = run.world
        self.script = script
        self.stage = script.runtime.target
        self.who = self.stage.name if self.stage.is_sprite else None
        self.last_frame = time.monotonic()
        self.touched = False
        self.fast = 0

    def check_stop(self):
        if self.script.stop_event.is_set() or self.run.stop_event.is_set():
            raise ez.ProgramStopped()

    def started(self):
        # Sprites wait until the Stage's code has made its shared variables:
        # that's done once the Stage's main script finishes or pauses.
        if self.script.is_stage_main:
            self.run.stage_ready.set()

    def pause(self, seconds):
        self.started()
        if seconds > 0 and self.script.stop_event.wait(seconds):
            raise ez.ProgramStopped()
        self.check_stop()

    def say(self, text):
        self.world.emit({"type": "say", "text": text, "who": self.who})
        self.stage.set_bubble(text)

    def say_for(self, text, seconds):
        self.say(text)
        self.wait(seconds)
        self.stage.set_bubble(None)

    def think(self, text):
        self.world.emit({"type": "say", "text": text, "who": self.who, "think": True})
        self.stage.set_bubble(text, think=True)

    def think_for(self, text, seconds):
        self.think(text)
        self.wait(seconds)
        self.stage.set_bubble(None)

    def ask(self, prompt):
        self.started()
        self.stage.set_bubble(prompt)
        self.stage.flush()
        self.world.emit({"type": "ask", "prompt": prompt, "who": self.who})
        answers = self.run.studio.answers
        while True:
            try:
                answer = answers.get(timeout=0.1)
                break
            except queue.Empty:
                self.check_stop()
        self.stage.set_bubble(None)
        self.world.answer = answer
        return answer

    def wait(self, seconds):
        self.stage.flush()
        self.pause(seconds)
        self.last_frame = time.monotonic()

    def clear(self):
        self.world.emit({"type": "clear"})

    def tick(self):
        """After each round of a loop: obey Stop, and if the round used the stage,
        wait for the next frame so you can see things move."""
        self.check_stop()
        self.started()
        if self.touched and not self.fast:
            self.touched = False
            self.frame()

    def frame(self):
        self.stage.flush()
        self.pause(self.last_frame + FRAME - time.monotonic())
        self.last_frame = time.monotonic()

    def value(self, name):
        return self.stage.get_value(name)

    def reset_timer(self):
        self.world.timer_start = time.monotonic()


class Runtime:
    """One sprite, clone or the Stage: its variables, 'when' blocks and running scripts."""

    def __init__(self, run, target, key, handlers, main, shared_vars=None, clone_of=None):
        self.run = run
        self.target = target
        self.key = key              # which code it runs: "stage" or the sprite's number
        self.handlers = handlers    # its 'when' blocks
        self.main = main            # everything else: runs when you press Run
        self.clone_of = clone_of
        self.is_clone = clone_of is not None
        self.scripts = []
        self.deleted = False
        target.runtime = self
        self.base = ez.Interpreter(io=EvalIO(target), shared_vars=shared_vars)
        self.globals = self.base.globals
        if clone_of is not None:
            self.copy_vars_from(clone_of)

    def original(self):
        runtime = self
        while runtime.clone_of is not None:
            runtime = runtime.clone_of
        return runtime

    def copy_vars_from(self, other):
        def copied(value):
            if isinstance(value, list):
                return [copied(v) for v in value]
            if isinstance(value, ez.Function) and value.closure is other.globals:
                return ez.Function(value.name, value.params, value.body, self.globals, value.fast)
            return value
        self.globals.vars.update({k: copied(v) for k, v in other.globals.vars.items()})

    def stop_scripts(self, keep=None):
        for script in list(self.scripts):
            if script.io is not keep:
                script.stop_event.set()

    def evaluate(self, node):
        return None if node is None else self.base.evaluate(node, self.globals)


class Script:
    def __init__(self, run, runtime, body, hat=None, is_main=False, wait_for_stage=False):
        self.run = run
        self.runtime = runtime
        self.body = body
        self.hat = hat
        self.is_stage_main = is_main and runtime.key == "stage"
        self.wait_for_stage = wait_for_stage
        self.stop_event = threading.Event()
        self.done = False
        self.io = StudioIO(run, self)
        self.interp = ez.Interpreter(io=self.io, globals_env=runtime.globals)
        self.thread = threading.Thread(target=self.main, daemon=True)

    def main(self):
        run, key = self.run, self.runtime.key
        _current.io = self.io
        try:
            if self.wait_for_stage:
                while not run.stage_ready.wait(0.05):
                    self.io.check_stop()
            self.interp.run_block(self.body, self.interp.globals)
        except (ez.StopLoop, ez.ReturnValue, ez.ProgramStopped, ez.StopScript):
            pass
        except ez.QuitProgram:
            run.halt()  # "stop all" / "quit" ends every script
        except ez.SkipLoop as s:
            run.fail("'skip' only works inside a loop.", s.line, key)
        except ez.EZError as e:
            run.fail(e.message, e.line, key)
        except RecursionError:
            run.fail("That went too deep - is a function calling itself forever?", None, key)
        except Exception as e:  # a bug in EZ itself, not in the program
            run.fail(f"Something went wrong inside EZ: {e!r}", None, key)
        finally:
            self.done = True
            if self.is_stage_main:
                run.stage_ready.set()
            try:
                if not self.runtime.deleted:  # a deleted clone is already gone from the page
                    self.runtime.target.flush()
            except Exception:
                pass
            run.script_finished(self)


class Run:
    """Everything about one press of the Run button."""

    def __init__(self, studio):
        self.studio = studio
        self.world = studio.world
        self.lock = threading.RLock()
        self.stop_event = threading.Event()
        self.stage_ready = threading.Event()
        self.result = {"type": "done", "stopped": False}
        self.runtimes = []
        self.scripts = []        # scripts that are running right now
        self.shared_vars = {}
        self.active = 0
        self.starting = True     # still starting scripts: don't call it finished yet
        self.finished = False
        self.idle = False
        self.clones = 0

    # ---- starting and finishing scripts ----

    def start_script(self, runtime, body, hat=None, is_main=False, wait_for_stage=False,
                     restart=False):
        with self.lock:
            if self.stop_event.is_set() or self.finished or runtime.deleted:
                return None
            if hat is not None:
                running = [s for s in runtime.scripts if s.hat is hat and not s.done]
                if running:
                    if not restart:
                        return None
                    for s in running:  # start it again from the top
                        s.stop_event.set()
            script = Script(self, runtime, body, hat, is_main, wait_for_stage)
            runtime.scripts.append(script)
            self.scripts.append(script)
            self.active += 1
            was_idle, self.idle = self.idle, False
        if was_idle:
            self.world.emit({"type": "status", "text": "Running"})
        with STACK_LOCK:
            threading.stack_size(16 * 1024 * 1024)  # room for deep recursion
            try:
                script.thread.start()
            finally:
                threading.stack_size(0)
        return script

    def script_finished(self, script):
        with self.lock:
            if script in script.runtime.scripts:
                script.runtime.scripts.remove(script)
            if script in self.scripts:
                self.scripts.remove(script)
            self.active -= 1
        self.check_finished()

    def listening(self):
        return any(h.hat in LISTENING_HATS
                   for rt in self.runtimes if not rt.deleted for h in rt.handlers)

    def check_finished(self):
        announce = result = None
        with self.lock:
            if self.finished or self.active > 0 or self.starting:
                return
            if not self.stop_event.is_set() and self.listening():
                # Nothing is running, but 'when' blocks are waiting for keys or clicks.
                self.idle = True
                announce = True
            else:
                self.finished = True
                self.stop_event.set()
                result = dict(self.result)
        if announce:
            self.world.emit({"type": "status", "text": "Waiting for keys and clicks"})
        if result:
            self.world.emit(result)

    def halt(self, by_user=False):
        with self.lock:
            if by_user and "error" not in self.result:
                self.result["stopped"] = True
            self.stop_event.set()
            scripts = list(self.scripts)
        for script in scripts:
            script.stop_event.set()

    def fail(self, message, line, key):
        with self.lock:
            if "error" not in self.result:
                self.result.update(error=message, line=line, target=key)
        self.halt()  # one mistake stops everything, so you can see where it was

    # ---- events ----

    def arg_text(self, runtime, hat):
        try:
            return ez.to_text(runtime.evaluate(hat.arg)).strip().lower()
        except ez.EZError:
            return None

    def fire(self, hat_name, runtimes=None, wanted=None, restart=True, wait_for_stage=False):
        started = []
        for rt in list(self.runtimes if runtimes is None else runtimes):
            if rt.deleted:
                continue
            for hat in rt.handlers:
                if hat.hat != hat_name:
                    continue
                if wanted is not None and self.arg_text(rt, hat) != wanted:
                    continue
                script = self.start_script(rt, hat.body, hat=hat, restart=restart,
                                           wait_for_stage=wait_for_stage)
                if script is not None:
                    started.append(script)
        return started

    def key_pressed(self, key):
        for rt in list(self.runtimes):
            if rt.deleted:
                continue
            for hat in rt.handlers:
                if hat.hat == "key":
                    wanted = self.arg_text(rt, hat)
                    wanted = KEY_NAMES.get(wanted, wanted)
                    if wanted in (key, "any"):
                        self.start_script(rt, hat.body, hat=hat, restart=False)

    def clicked(self, target_id):
        for rt in list(self.runtimes):
            if not rt.deleted and rt.target.id == target_id:
                self.fire("clicked", runtimes=[rt])
                return

    def broadcast(self, message, wait, io):
        started = self.fire("receive", wanted=message.strip().lower())
        if wait:
            self.wait_for(started, io)

    def backdrop_switched(self, name, wait, io):
        started = self.fire("backdrop", wanted=name.strip().lower())
        if wait and io is not None:
            self.wait_for(started, io)

    def wait_for(self, scripts, io):
        while any(not s.done for s in scripts):
            io.pause(1 / 30)

    # ---- clones ----

    def create_clone(self, runtime, name):
        if name is None:
            if runtime.key == "stage":
                raise ez.EZError('The Stage can\'t make a clone of itself. Write: create clone of "Cat"')
            source = runtime
        else:
            source = self.world.sprite_named(name).runtime
        with self.lock:
            if self.clones >= MAX_CLONES or self.stop_event.is_set() or source is None:
                return
            self.clones += 1
        sprite = self.world.add_clone(source.target)
        clone = Runtime(self, sprite, source.key, source.handlers, [], shared_vars=self.shared_vars,
                        clone_of=source)
        with self.lock:
            self.runtimes.append(clone)
        sprite.flush()
        self.fire("clone", runtimes=[clone])

    def delete_clone(self, runtime):
        if not runtime.is_clone:
            return  # only clones can be deleted
        with self.lock:
            if runtime.deleted:
                return
            runtime.deleted = True
            self.clones -= 1
            if runtime in self.runtimes:
                self.runtimes.remove(runtime)
        runtime.stop_scripts()
        self.world.remove_sprite(runtime.target)
        raise ez.StopScript()

    # ---- timer and loudness events, and variable monitors ----

    def watch(self):
        previous, last_items = {}, None
        while True:
            stopped = self.stop_event.wait(1 / 15)
            try:
                items = self.world.monitor_items()
                if items != last_items:
                    last_items = items
                    self.world.emit({"type": "monitors", "items": items})
            except Exception:
                pass
            if stopped:
                return
            for rt in list(self.runtimes):
                if rt.deleted:
                    continue
                for hat in rt.handlers:
                    if hat.hat not in ("timer", "loudness"):
                        continue
                    try:
                        limit = rt.evaluate(hat.arg)
                    except ez.EZError:
                        continue
                    if not ez.is_number(limit):
                        continue
                    above = self.world.get_value(hat.hat) > limit
                    key = (id(rt), id(hat))
                    if above and not previous.get(key):
                        self.start_script(rt, hat.body, hat=hat)
                    previous[key] = above


def parse(code):
    return ez.Parser(ez.tokenize(code)).parse_program()


def split_program(program):
    """'when' blocks wait for their events; everything else runs when you press Run."""
    return ([n for n in program if n.kind == "when"], [n for n in program if n.kind != "when"])


class Studio:
    def __init__(self):
        self.lock = threading.Lock()
        self.run_lock = threading.Lock()
        self.clients = []                 # one event queue per open page
        self.answers = queue.Queue()
        self.world = World(self.emit)
        self.world.clients = lambda: len(self.clients)
        self.current = None

    def emit(self, event):
        with self.lock:
            for client in self.clients:
                client.put(event)

    def connect(self):
        client = queue.Queue()
        with self.lock:
            self.clients.append(client)
        return client

    def disconnect(self, client):
        with self.lock:
            if client in self.clients:
                self.clients.remove(client)

    def start(self, project):
        stage_code = str(project.get("stage") or "")
        specs = [s for s in (project.get("sprites") or []) if isinstance(s, dict)]
        try:
            stage_parts = split_program(parse(stage_code))
        except ez.EZError as e:
            return {"ok": False, "error": e.message, "line": e.line, "target": "stage"}
        sprite_parts = []
        for i, spec in enumerate(specs):
            try:
                sprite_parts.append(split_program(parse(str(spec.get("code") or ""))))
            except ez.EZError as e:
                return {"ok": False, "error": e.message, "line": e.line, "target": i}

        with self.run_lock:
            self.stop(by_user=False)
            while not self.answers.empty():
                self.answers.get_nowait()
            pictures = project.get("pictures")
            self.world.reset(specs, pictures if isinstance(pictures, dict) else None)
            run = Run(self)
            self.current = run
            self.world.run = run
            self.emit({"type": "reset"})
            self.world.emit_layers()
            self.emit({"type": "monitors", "items": []})
            stage = StageTarget(self.world)
            self.world.stage = stage
            stage_rt = Runtime(run, stage, "stage", *stage_parts)
            run.shared_vars = stage_rt.globals.vars
            run.runtimes.append(stage_rt)
            for sprite, (handlers, main) in zip(self.world.all_sprites(), sprite_parts):
                run.runtimes.append(Runtime(run, sprite, sprite.id, handlers, main,
                                            shared_vars=run.shared_vars))
            # The Stage starts first; sprites start once it has made its variables.
            run.start_script(stage_rt, stage_rt.main, is_main=True)
            run.fire("run", runtimes=[stage_rt])
            for rt in run.runtimes[1:]:
                run.start_script(rt, rt.main, is_main=True, wait_for_stage=True)
                run.fire("run", runtimes=[rt], wait_for_stage=True)
            threading.Thread(target=run.watch, daemon=True).start()
            run.starting = False
            run.check_finished()
        return {"ok": True}

    def stop(self, by_user=True):
        run = self.current
        if run is None:
            return
        run.halt(by_user)
        me = threading.current_thread()
        deadline = time.monotonic() + 2
        with run.lock:
            scripts = list(run.scripts)
        for script in scripts:
            if script.thread is not me:
                script.thread.join(max(0, deadline - time.monotonic()))
        self.emit({"type": "stop_sounds"})
        run.check_finished()

    # ---- things the page tells us ----

    def key(self, key, down):
        keys = self.world.keys
        if down:
            new = key not in keys
            keys.add(key)
            run = self.current
            if new and run is not None and not run.finished:
                run.key_pressed(key)
        else:
            keys.discard(key)

    def mouse(self, x, y, down):
        self.world.mouse_x = clamp(as_number(x), -HALF_W, HALF_W)
        self.world.mouse_y = clamp(as_number(y), -HALF_H, HALF_H)
        if down is not None:
            self.world.mouse_is_down = bool(down)

    def click(self, target_id):
        run = self.current
        if run is not None and not run.finished:
            run.clicked(target_id)

    def drag(self, sprite_id, x, y):
        with self.world.lock:
            sprite = self.world.sprites.get(sprite_id)
        if sprite is not None and sprite.draggable:
            sprite.go_to(as_number(x), as_number(y), draw=False)
            sprite.flush()


# ======================================================================
#  Turning code into blocks
# ======================================================================

def to_blocks(source):
    tokens = ez.tokenize(source, keep_comments=True)
    program = ez.Parser(tokens, source=source).parse_program()
    return [block_from(node) for node in program if node.kind != "picture"]


def to_project(source):
    """Split a file into the Stage's code, each sprite's code, and the drawings."""
    tokens = ez.tokenize(source, keep_comments=True)
    program = ez.Parser(tokens, source=source).parse_program()
    pictures = {n.name: n.data for n in program if n.kind == "picture"}
    sprite_nodes = [n for n in program if n.kind == "sprite"]
    rest = [n for n in program if n.kind not in ("sprite", "picture")]
    pieces, last = [], 0
    for node in program:
        if node.kind in ("sprite", "picture"):  # cut these out; what's left is the Stage's code
            pieces.append(source[last:node.start])
            last = node.end
    pieces.append(source[last:])
    leftover = re.sub(r"\n{3,}", "\n\n", "".join(pieces)).strip("\n")
    leftover = leftover + "\n" if leftover.strip() else ""
    if not sprite_nodes:  # a plain program: it's all the turtle's code
        return {"stage": {"code": "", "blocks": []}, "pictures": pictures,
                "sprites": [{"name": "Turtle", "costume": None, "x": 0, "y": 0,
                             "code": leftover, "blocks": [block_from(n) for n in rest]}]}
    sprites = []
    for node in sprite_nodes:
        code = textwrap.dedent(source[node.body_start:node.body_end]).strip("\n")
        sprites.append({"name": node.name, "costume": node.costume, "x": node.x, "y": node.y,
                        "code": code + "\n" if code.strip() else "",
                        "blocks": [block_from(child) for child in node.body if child.kind != "picture"]})
    return {"stage": {"code": leftover, "blocks": [block_from(n) for n in rest]},
            "sprites": sprites, "pictures": pictures}


def code_of(node):
    if node is None:
        return ""
    if isinstance(node, str):  # random / mouse
        return node
    if hasattr(node, "src"):
        return node.src
    if node.kind == "name":
        return node.name
    if node.kind in ("num", "str"):
        return ez.to_text(node.value, quoted=True)
    return ""


WHEN_BLOCKS = {"run": "when_run", "key": "when_key", "clicked": "when_clicked",
               "backdrop": "when_backdrop", "timer": "when_timer", "loudness": "when_loudness",
               "receive": "when_receive", "clone": "when_clone"}
WHEN_FIELDS = {"key": "key", "backdrop": "value", "timer": "n", "loudness": "n", "receive": "msg"}


def block_from(n):
    def block(kind, body=None, else_body=None, **fields):
        result = {"type": kind, "f": fields}
        if body is not None:
            result["body"] = [block_from(child) for child in body]
        if else_body is not None:
            result["else"] = [block_from(child) for child in else_body]
        return result

    def set_or_change(op, set_name, change_name, field, value):
        text = code_of(value).rstrip().rstrip("%").rstrip()  # "100%": the block adds the % itself
        return block(set_name if op == "set" else change_name, **{field: text})

    k = n.kind
    if k == "comment":
        return block("note", text=n.text)
    if k == "say":
        value = ", ".join(code_of(v) for v in n.values)
        if n.seconds is not None:
            return block("say_for", value=value, secs=code_of(n.seconds))
        return block("say", value=value)
    if k == "think":
        if n.seconds is not None:
            return block("think_for", value=code_of(n.value), secs=code_of(n.seconds))
        return block("think", value=code_of(n.value))
    if k == "assign":
        t = n.target
        if n.op == "=" and n.value.kind == "ask" and t.kind == "name":
            prompt = code_of(n.value.prompt) if n.value.prompt is not None else '""'
            return block("ask", var=t.name, prompt=prompt)
        if t.kind == "name" and t.name in ("x_position", "y_position") and n.op in ("=", "+="):
            axis = "x" if t.name == "x_position" else "y"
            return block(("set_" if n.op == "=" else "change_") + axis, n=code_of(n.value))
        if t.kind == "index" and n.op == "=" and t.target.kind == "name":
            return block("list_replace", list=t.target.name, index=code_of(t.index),
                         value=code_of(n.value))
        return block("set", var=code_of(t), op=n.op, value=code_of(n.value))
    if k == "forever":
        return block("forever", n.body)
    if k == "repeat":
        return block("repeat", n.body, count=code_of(n.count))
    if k == "until":
        return block("until", n.body, cond=code_of(n.cond))
    if k == "while":
        return block("while", n.body, cond=code_of(n.cond))
    if k == "if":
        if n.else_body is None:
            return block("if", n.body, cond=code_of(n.cond))
        return block("ifelse", n.body, n.else_body, cond=code_of(n.cond))
    if k == "for_range":
        if n.step is None:
            return block("for", n.body, var=n.var, start=code_of(n.start), end=code_of(n.end))
        return block("for_step", n.body, var=n.var, start=code_of(n.start),
                     end=code_of(n.end), step=code_of(n.step))
    if k == "for_each":
        return block("for_each", n.body, var=n.var, list=code_of(n.items))
    if k == "define":
        return block("define_fast" if n.fast else "define", n.body, name=n.name,
                     params=", ".join(n.params))
    if k == "return":
        return block("return", value=code_of(n.value))
    if k in ("stop", "skip", "clear", "bounce", "stamp", "stop_script", "stop_others",
             "stop_sounds", "reset_timer", "next_costume", "next_backdrop", "delete_clone"):
        return block(k)
    if k == "quit":
        return block("stop_all" if getattr(n, "how", "") == "stop all" else "quit")
    if k == "erase":
        return block("erase_all")
    if k == "wait":
        return block("wait", secs=code_of(n.seconds))
    if k == "wait_until":
        return block("wait_until", cond=code_of(n.cond))
    if k in ("add", "remove"):
        return block(k, value=code_of(n.value), target=code_of(n.target))
    if k == "move":
        if n.way:
            return block("move_dir", way=n.way, steps=code_of(n.amount))
        return block("move", steps=code_of(n.amount))
    if k == "turn":
        return block("turn", way=n.way, deg=code_of(n.amount))
    if k == "point":
        return block("point", dir=code_of(n.direction))
    if k == "point_towards":
        return block("point_towards", target=code_of(n.place))
    if k == "goto":
        return block("goto", x=code_of(n.x), y=code_of(n.y))
    if k == "goto_place":
        return block("goto_place", place=code_of(n.place))
    if k == "glide":
        return block("glide", x=code_of(n.x), y=code_of(n.y), secs=code_of(n.seconds))
    if k == "glide_place":
        return block("glide_place", place=code_of(n.place), secs=code_of(n.seconds))
    if k == "rotation_style":
        return block("rotation_style", style=code_of(n.value))
    if k == "drag_mode":
        return block("set_drag", mode=code_of(n.value))
    if k == "pen":
        if n.action in ("down", "up"):
            return block("pen_" + n.action)
        return block("pen_" + n.action, value=code_of(n.value))
    if k == "pen_param":
        if n.param == "size":
            if n.op == "set":
                return block("pen_size", value=code_of(n.value))
            return block("change_pen_size", n=code_of(n.value))
        return block("set_pen_param" if n.op == "set" else "change_pen_param",
                     param=n.param, n=code_of(n.value))
    if k == "visible":
        return block("show" if n.visible else "hide")
    if k in ("costume", "costumes", "backdrops", "speak"):
        return block(k, value=code_of(n.value))
    if k == "backdrop":
        if n.word == "background":
            return block("background", value=code_of(n.value))
        return block("backdrop_wait" if n.wait else "backdrop", value=code_of(n.value))
    if k == "setting":
        if n.name == "size":
            return set_or_change(n.op, "set_size", "change_size", "n", n.value)
        if n.name == "volume":
            return set_or_change(n.op, "set_volume", "change_volume", "n", n.value)
        if n.name == "tempo":
            return set_or_change(n.op, "set_tempo", "change_tempo", "n", n.value)
        field = {"instrument": "inst", "voice": "voice", "language": "lang"}[n.name]
        return block("set_" + n.name, **{field: code_of(n.value)})
    if k == "effect":
        if n.name in ez.SOUND_EFFECTS:
            kind = "set_sound_effect" if n.op == "set" else "change_sound_effect"
        else:
            kind = "set_effect" if n.op == "set" else "change_effect"
        return block(kind, effect=n.name, n=code_of(n.value))
    if k == "clear_effects":
        return block("clear_sound_effects" if n.which == "sound" else "clear_effects")
    if k == "layer":
        if n.way in ("front", "back"):
            return block("layer_front", where=n.way)
        return block("layer_step", way=n.way, n=code_of(n.amount))
    if k == "sound":
        return block("play_sound_wait" if n.wait else "start_sound", sound=code_of(n.value))
    if k == "drum":
        return block("play_drum", drum=code_of(n.value), beats=code_of(n.beats))
    if k == "note":
        return block("play_note", note=code_of(n.value), beats=code_of(n.beats))
    if k == "rest":
        return block("rest", beats=code_of(n.beats))
    if k == "monitor":
        return block(("show_" if n.show else "hide_") + ("var" if n.what == "variable" else "list"),
                     name=n.name)
    if k == "broadcast":
        return block("broadcast_wait" if n.wait else "broadcast", msg=code_of(n.value))
    if k == "when":
        fields = {WHEN_FIELDS[n.hat]: code_of(n.arg)} if n.hat in WHEN_FIELDS else {}
        return block(WHEN_BLOCKS[n.hat], n.body, **fields)
    if k == "clone":
        return block("create_clone", target="myself" if n.target is None else code_of(n.target))
    if k == "list_delete":
        if n.index is None:
            return block("list_delete_all", list=code_of(n.target))
        return block("list_delete", index=code_of(n.index), list=code_of(n.target))
    if k == "list_insert":
        return block("list_insert", value=code_of(n.value), index=code_of(n.index),
                     list=code_of(n.target))
    if k == "sprite":
        raise ez.EZError("A sprite can't go inside other code. Use the + Sprite button "
                         "under the stage to add one.", n.line)
    return block("line", code=code_of(getattr(n, "expr", None)))


# ======================================================================
#  Saving and opening .ez files
# ======================================================================

def list_programs():
    groups = []
    for title, folder in (("My programs", MY_PROGRAMS), ("Examples", EXAMPLES)):
        files = sorted(folder.glob("*.ez"), key=lambda f: f.stem.lower()) if folder.is_dir() else []
        groups.append({"title": title, "files": [
            {"name": f.stem, "path": f.relative_to(ROOT).as_posix()} for f in files]})
    return groups


def program_path(relative):
    """Only .ez files inside this folder may be opened."""
    try:
        path = (ROOT / relative).resolve()
    except (OSError, ValueError):
        return None
    if path.suffix.lower() != ".ez" or ROOT not in path.parents:
        return None
    return path


def save_program(name, code):
    name = re.sub(r"[^\w \-]", "", str(name)).strip()[:60]
    if not name:
        return {"ok": False, "error": "Please give your program a name with letters or numbers."}
    MY_PROGRAMS.mkdir(exist_ok=True)
    path = MY_PROGRAMS / f"{name}.ez"
    path.write_text(code, encoding="utf-8")
    return {"ok": True, "name": name, "path": path.relative_to(ROOT).as_posix()}


# ======================================================================
#  The web server
# ======================================================================

class Handler(BaseHTTPRequestHandler):
    studio = None  # set in main()

    def log_message(self, *args):
        pass  # keep the terminal quiet

    def from_this_computer(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    def send_body(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status=200):
        self.send_body(json.dumps(data).encode(), "application/json", status)

    def do_GET(self):
        if not self.from_this_computer():
            return self.send_json({"error": "forbidden"}, 403)
        url = urlparse(self.path)
        if url.path == "/":
            self.send_body(PAGE.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/events":
            self.stream_events()
        elif url.path == "/files":
            self.send_json(list_programs())
        elif url.path == "/file":
            path = program_path(parse_qs(url.query).get("path", [""])[0])
            if path is None or not path.is_file():
                return self.send_json({"error": "not found"}, 404)
            self.send_json({"name": path.stem, "code": path.read_text(encoding="utf-8-sig")})
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        # Only the studio page itself may send commands (blocks other websites).
        if not self.from_this_computer() or self.headers.get("Content-Type") != "application/json":
            return self.send_json({"error": "forbidden"}, 403)
        length = int(self.headers.get("Content-Length") or 0)
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except ValueError:
            return self.send_json({"error": "bad request"}, 400)
        studio = self.studio
        path = urlparse(self.path).path
        if path == "/run":
            return self.send_json(studio.start(data))
        if path == "/stop":
            studio.stop()
        elif path == "/answer":
            studio.answers.put(str(data.get("text", "")))
        elif path == "/key":
            if data.get("clear"):
                studio.world.keys.clear()
            else:
                studio.key(str(data.get("key", "")).lower(), bool(data.get("down")))
        elif path == "/mouse":
            studio.mouse(data.get("x"), data.get("y"), data.get("down"))
        elif path == "/click":
            studio.click(data.get("id"))
        elif path == "/drag":
            studio.drag(data.get("id"), data.get("x"), data.get("y"))
        elif path == "/query":
            studio.world.answer_query(data.get("qid"), data.get("result"))
        elif path == "/loudness":
            studio.world.loudness = as_number(data.get("value"), -1)
        elif path in ("/to_blocks", "/to_project"):
            convert = to_blocks if path == "/to_blocks" else to_project
            try:
                return self.send_json({"ok": True, "result": convert(str(data.get("code", "")))})
            except ez.EZError as e:
                return self.send_json({"ok": False, "error": e.message, "line": e.line})
        elif path == "/save":
            return self.send_json(save_program(data.get("name", ""), str(data.get("code", ""))))
        else:
            return self.send_json({"error": "not found"}, 404)
        self.send_json({"ok": True})

    def stream_events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        client = self.studio.connect()
        try:
            while True:
                try:
                    events = [client.get(timeout=10)]
                except queue.Empty:
                    self.wfile.write(b": still here\n\n")
                    self.wfile.flush()
                    continue
                while len(events) < 200:
                    try:
                        events.append(client.get_nowait())
                    except queue.Empty:
                        break
                self.wfile.write(b"".join(b"data: " + json.dumps(e).encode() + b"\n\n"
                                          for e in events))
                self.wfile.flush()
        except OSError:
            pass  # the page was closed
        finally:
            self.studio.disconnect(client)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows this would let two studios share a port


def main(argv):
    args = argv[1:]
    port = 8765
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    studio = Studio()
    Handler.studio = studio
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        server = Server(("127.0.0.1", 0), Handler)  # that port is busy, pick any free one
    url = f"http://127.0.0.1:{server.server_address[1]}/"

    files = [a for a in args if a.lower().endswith(".ez")]
    if files:
        path = Path(files[0]).resolve()
        if ROOT in path.parents and path.is_file():
            url += "?open=" + quote(path.relative_to(ROOT).as_posix())
        else:
            print(f"Note: I can only open programs inside {ROOT}")

    print("EZ Studio is running at", url)
    print("Keep this window open while you use it. Press Ctrl+C here to quit.")
    if "--no-browser" not in args:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBye!")
    finally:
        studio.stop()
        server.server_close()


if __name__ == "__main__":
    sys.exit(main(sys.argv))

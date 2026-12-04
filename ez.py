#!/usr/bin/env python3
"""
EZ - a little programming language where the code says what it does.

    python ez.py my_program.ez     run a program
    python ez.py                   interactive mode: type code, see it run

How it works, in three steps:
    1. tokenize()    chops the code into words, numbers, text and symbols
    2. Parser        arranges those pieces into a tree of instructions
    3. Interpreter   walks the tree and does what each instruction says
"""

import difflib
import getpass
import math
import os
import random
import re
import sys
import time

VERSION = "1.0"
MAX_DEPTH = 1000  # how deep functions may call themselves


# ======================================================================
#  Errors and signals
# ======================================================================

class EZError(Exception):
    """A friendly error message for the person writing EZ code."""

    def __init__(self, message, line=None):
        super().__init__(message)
        self.message = message
        self.line = line


class StopLoop(Exception):
    def __init__(self, line):
        self.line = line


class SkipLoop(Exception):
    def __init__(self, line):
        self.line = line


class ReturnValue(Exception):
    def __init__(self, value):
        self.value = value


class QuitProgram(Exception):
    pass


class ProgramStopped(Exception):
    """The Stop button was pressed in EZ Studio."""


class StopScript(Exception):
    """'stop this script' (or a clone deleting itself)."""


# Words people often type from other languages, and what to say instead.
HINTS = {
    "print": "In EZ you show things with 'say', like: say \"hi\"",
    "echo": "In EZ you show things with 'say', like: say \"hi\"",
    "puts": "In EZ you show things with 'say', like: say \"hi\"",
    "console": "In EZ you show things with 'say', like: say \"hi\"",
    "loop": "To loop forever, write: forever { ... }",
    "def": "To make a function, write: define greet(name) { ... }",
    "function": "To make a function, write: define greet(name) { ... }",
    "func": "To make a function, write: define greet(name) { ... }",
    "fn": "To make a function, write: define greet(name) { ... }",
    "break": "To leave a loop, write: stop",
    "continue": "To jump to the next round of a loop, write: skip",
    "sleep": "To pause, write: wait 1",
    "input": "To ask something, write: answer = ask \"Your question?\"",
    "elif": "Write 'else if' instead.",
    "elseif": "Write 'else if' instead.",
    "exit": "To end the program, write: quit",
    "let": "You don't need 'let' - just write: x = 5",
    "var": "You don't need 'var' - just write: x = 5",
    "const": "You don't need 'const' - just write: x = 5",
    "len": "Use length(...) to count things.",
    "then": "You don't need 'then' - just put { after the condition.",
    "True": "EZ writes it in lowercase: true",
    "False": "EZ writes it in lowercase: false",
    "None": "EZ calls it: nothing",
    "null": "EZ calls it: nothing",
    "nil": "EZ calls it: nothing",
}

SYMBOL_HINTS = {
    "!": "Use the word 'not' instead of '!' (and != means 'not equal').",
    "&": "Use the word 'and' instead of '&'.",
    "|": "Use the word 'or' instead of '|'.",
    ":": "EZ puts { } around blocks of code instead of using ':'.",
    ".": "Decimal numbers need a digit in front, like 0.5. "
         "To add to a list, write: add item to my_list",
}


# ======================================================================
#  Values: how EZ shows them and checks them
# ======================================================================

class Function:
    def __init__(self, name, params, body, closure, fast=False):
        self.name = name
        self.params = params
        self.body = body
        self.closure = closure
        self.fast = fast  # "define fast": runs without waiting for the screen to redraw


class Builtin:
    def __init__(self, name, fn, min_args, max_args, usage):
        self.name = name
        self.fn = fn
        self.min_args = min_args
        self.max_args = max_args
        self.usage = usage


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def normalize(v):
    """Turn 5.0 into 5 so whole numbers stay whole."""
    if isinstance(v, float) and v.is_integer() and abs(v) < 2 ** 53:
        return int(v)
    return v


def truthy(v):
    return not (v is None or v is False or v == 0 and is_number(v)
                or v == "" or v == [])


def to_text(v, quoted=False):
    if v is None:
        return "nothing"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, float):
        if math.isinf(v):
            return "infinity" if v > 0 else "-infinity"
        if v.is_integer() and abs(v) < 1e16:
            return str(int(v))
        return repr(round(v, 10))
    if isinstance(v, int):
        return str(v)
    if isinstance(v, str):
        return '"' + v + '"' if quoted else v
    if isinstance(v, list):
        return "[" + ", ".join(to_text(x, True) for x in v) + "]"
    if isinstance(v, (Function, Builtin)):
        return f"<function {v.name}>"
    return str(v)


def type_name(v):
    if v is None:
        return "nothing"
    if isinstance(v, bool):
        return "true/false"
    if is_number(v):
        return "a number"
    if isinstance(v, str):
        return "text"
    if isinstance(v, list):
        return "a list"
    if isinstance(v, (Function, Builtin)):
        return "a function"
    return "something unknown"


def values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(values_equal(x, y) for x, y in zip(a, b))
    if is_number(a) and is_number(b):
        return a == b
    return type(a) is type(b) and a == b


def auto_number(s):
    """'42' -> 42 and '3.5' -> 3.5, anything else stays text."""
    t = s.strip()
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if re.fullmatch(r"-?\d*\.\d+", t):
        return normalize(float(t))
    return s


# ======================================================================
#  Step 1: Tokenizer - chop the code into pieces
# ======================================================================

STATEMENT_WORDS = {"say", "forever", "repeat", "while", "if", "else", "for",
                   "define", "return", "stop", "skip", "wait", "add",
                   "remove", "clear", "quit"}
EXPRESSION_WORDS = {"and", "or", "not", "is", "contains", "true", "false",
                    "nothing", "ask", "random"}
KEYWORDS = STATEMENT_WORDS | EXPRESSION_WORDS

# Commands for sprites on the stage (EZ Studio). These words still work as
# variable names: "move = 5" sets a variable, "move 5 steps" moves a sprite.
GRAPHIC_EFFECTS = {"color", "fisheye", "whirl", "pixelate", "mosaic", "brightness", "ghost"}
SOUND_EFFECTS = {"pitch", "pan"}
PEN_PARAMS = {"color", "saturation", "brightness", "transparency", "size"}
SET_WORDS = ({"rotation", "size", "pen", "volume", "instrument", "tempo", "voice", "language",
              "drag"} | GRAPHIC_EFFECTS | SOUND_EFFECTS)
CHANGE_WORDS = {"size", "pen", "volume", "tempo"} | GRAPHIC_EFFECTS | SOUND_EFFECTS
WHEN_WORDS = {"run", "key", "clicked", "this", "stage", "backdrop", "timer", "loudness", "I"}

# word -> the words allowed right after it (None means "anything except = += [ ...")
SOFT_COMMANDS = {
    "move": None, "turn": None, "point": None, "go": {"to", "forward", "backward"},
    "glide": {"to"}, "bounce": None, "pen": None, "hide": None, "show": None,
    "costume": None, "costumes": None, "background": None, "backdrop": None,
    "backdrops": None, "erase": None, "think": None, "next": {"costume", "backdrop"},
    "set": SET_WORDS, "change": CHANGE_WORDS, "play": {"sound", "drum", "note"},
    "start": {"sound"}, "rest": {"for"}, "speak": None, "stamp": None, "reset": {"timer"},
    "broadcast": None, "when": WHEN_WORDS, "create": {"clone"}, "delete": None, "insert": None,
}
STAGE_WORDS = set(SOFT_COMMANDS)

# Values about the stage and sprites. x_position, y_position and direction can be changed too.
STAGE_VALUES = {"x_position", "y_position", "direction", "size", "costume_number", "costume_name",
                "backdrop_number", "backdrop_name", "volume", "tempo", "mouse_x", "mouse_y",
                "loudness", "timer", "answer"}
SETTABLE_VALUES = {"x_position", "y_position", "direction"}

TWO_CHAR_OPS = {"+=", "-=", "*=", "/=", "%=", "==", "!=", "<=", ">="}
ONE_CHAR_OPS = set("+-*/%^<>=()[]{},")
ASSIGN_OPS = ("=", "+=", "-=", "*=", "/=", "%=")
ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'",
           "{": "{", "}": "}"}
DIGITS = "0123456789"


class Token:
    __slots__ = ("kind", "value", "line", "start", "end")

    def __init__(self, kind, value, line, start=0, end=0):
        self.kind = kind
        self.value = value
        self.line = line
        self.start = start  # where in the code this piece begins and ends
        self.end = end

    def __repr__(self):
        return f"Token({self.kind}, {self.value!r}, line {self.line})"


def tokenize(src, line=1, keep_comments=False):
    tokens = []
    i, n = 0, len(src)
    depth = 0  # inside ( ) or [ ] a line break doesn't end the statement
    line_start = True  # only spaces so far on this line

    def add(kind, value, start, end):
        nonlocal line_start
        tokens.append(Token(kind, value, line, start, end))
        line_start = kind == "NEWLINE"

    def statement_ends_at(j):
        while j < n and src[j] in " \t\r":
            j += 1
        return j >= n or src[j] in "\n;}#" or src.startswith("//", j)

    while i < n:
        c = src[i]
        if c in " \t\r":
            i += 1
        elif c == "\n":
            if depth == 0:
                add("NEWLINE", "\n", i, i + 1)
            line += 1
            i += 1
            line_start = True
        elif c == "#" or src.startswith("//", i):
            j = i
            while j < n and src[j] != "\n":
                j += 1
            if keep_comments and line_start and depth == 0:
                add("COMMENT", src[i + (1 if c == "#" else 2):j].strip(), i, j)
            i = j
        elif c == ";":
            add("NEWLINE", ";", i, i + 1)
            i += 1
        elif c in DIGITS:
            j = i
            while j < n and src[j] in DIGITS:
                j += 1
            if j + 1 < n and src[j] == "." and src[j + 1] in DIGITS:
                j += 1
                while j < n and src[j] in DIGITS:
                    j += 1
                add("NUMBER", normalize(float(src[i:j])), i, j)
            else:
                add("NUMBER", int(src[i:j]), i, j)
            i = j
        elif c.isalpha() or c == "_":
            j = i
            while j < n and (src[j].isalnum() or src[j] == "_"):
                j += 1
            word = src[i:j]
            add("KEYWORD" if word in KEYWORDS else "NAME", word, i, j)
            i = j
        elif c in "\"'":
            i = read_string(src, i, line, tokens)
            line_start = False
        else:
            two = src[i:i + 2]
            prev = tokens[-1] if tokens else None
            # x++ and x-- (only right after a variable, at the end of a statement)
            if (two in ("++", "--") and prev is not None
                    and (prev.kind == "NAME" or (prev.kind == "OP" and prev.value == "]"))
                    and statement_ends_at(i + 2)):
                add("OP", two, i, i + 2)
                i += 2
            elif two in TWO_CHAR_OPS:
                add("OP", two, i, i + 2)
                i += 2
            elif c in ONE_CHAR_OPS:
                if c in "([":
                    depth += 1
                elif c in ")]":
                    depth = max(0, depth - 1)
                add("OP", c, i, i + 1)
                i += 1
            else:
                msg = f"I don't know what the symbol '{c}' means."
                if c in SYMBOL_HINTS:
                    msg += " " + SYMBOL_HINTS[c]
                raise EZError(msg, line)
    add("NEWLINE", "\n", n, n)
    add("EOF", None, n, n)
    return tokens


def read_string(src, i, line, tokens):
    """Read "text" or 'text'. {name} inside text gets filled in later."""
    quote = src[i]
    start = i
    i += 1
    n = len(src)
    parts, buf = [], []
    missing_quote = f"This text is missing its closing quote ({quote})."
    while True:
        if i >= n or src[i] == "\n":
            raise EZError(missing_quote, line)
        ch = src[i]
        if ch == "\\":
            if i + 1 >= n or src[i + 1] == "\n":
                raise EZError(missing_quote, line)
            nxt = src[i + 1]
            buf.append(ESCAPES.get(nxt, "\\" + nxt))
            i += 2
        elif ch == quote:
            i += 1
            break
        elif ch == "{":
            j, nesting = i + 1, 1
            while j < n and src[j] != "\n":
                if src[j] == "{":
                    nesting += 1
                elif src[j] == "}":
                    nesting -= 1
                    if nesting == 0:
                        break
                j += 1
            if j >= n or src[j] != "}":
                raise EZError("A '{' inside text needs a matching '}'. "
                              "(To show a real curly brace, write \\{ )", line)
            code = src[i + 1:j]
            if not code.strip():
                raise EZError("There's an empty {} inside text. Put a variable in it, "
                              "like: \"Score: {score}\"", line)
            if buf:
                parts.append("".join(buf))
                buf = []
            parts.append(("code", code))
            i = j + 1
        else:
            buf.append(ch)
            i += 1
    if buf or not parts:
        parts.append("".join(buf))
    tokens.append(Token("STRING", parts, line, start, i))
    return i


# ======================================================================
#  Step 2: Parser - arrange the pieces into a tree
# ======================================================================

class Node:
    def __init__(self, kind, line, **fields):
        self.kind = kind
        self.line = line
        self.__dict__.update(fields)


def describe(tok):
    if tok.kind == "EOF":
        return "the end of the file"
    if tok.kind == "NEWLINE":
        return "the end of the line"
    if tok.kind == "STRING":
        return "some text"
    if tok.kind == "NUMBER":
        return f"the number {to_text(tok.value)}"
    return f"'{tok.value}'"


class Parser:
    def __init__(self, tokens, interactive=False, source=None):
        self.tokens = tokens
        self.pos = 0
        self.interactive = interactive
        self.source = source  # when given, expressions remember their original text
        self.last_end = 0

    # ---- small helpers ----

    def peek(self, ahead=0):
        return self.tokens[min(self.pos + ahead, len(self.tokens) - 1)]

    def advance(self):
        tok = self.peek()
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        self.last_end = tok.end
        return tok

    def spanned(self, parse):
        """Run a parse step and remember the exact code text it covered."""
        start = self.peek().start
        node = parse()
        if self.source is not None:
            node.src = self.source[start:self.last_end]
        return node

    def check(self, kind, value=None):
        tok = self.peek()
        return tok.kind == kind and (value is None or tok.value == value)

    def check_op(self, *values):
        tok = self.peek()
        return tok.kind == "OP" and tok.value in values

    def check_word(self, *words, ahead=0):
        tok = self.peek(ahead)
        return tok.kind in ("NAME", "KEYWORD") and tok.value in words

    def expect_op(self, value, message):
        if not self.check_op(value):
            raise EZError(message, self.peek().line)
        return self.advance()

    def expect_word(self, word, message):
        if not self.check_word(word):
            raise EZError(message, self.peek().line)
        return self.advance()

    def expect_name(self, message):
        tok = self.peek()
        if tok.kind != "NAME":
            if tok.kind == "KEYWORD":
                message += f" ('{tok.value}' is a special EZ word, so pick a different name.)"
            raise EZError(message, tok.line)
        return self.advance().value

    def skip_newlines(self):
        while self.check("NEWLINE"):
            self.advance()

    def at_statement_end(self):
        return self.check("NEWLINE") or self.check("EOF") or self.check_op("}")

    # ---- statements ----

    def parse_program(self):
        statements = []
        self.skip_newlines()
        while not self.check("EOF"):
            if self.check_op("}"):
                raise EZError("There's an extra '}' here that doesn't close anything.",
                              self.peek().line)
            statements.append(self.parse_statement())
            self.skip_newlines()
        return statements

    def parse_block(self, what):
        self.skip_newlines()
        start = self.peek()
        self.expect_op("{", f"I expected a '{{' to start the code for '{what}'.")
        body = []
        self.skip_newlines()
        while not self.check_op("}"):
            if self.check("EOF"):
                raise EZError(f"The '{{' for '{what}' is never closed. "
                              f"Add a '}}' where its code ends.", start.line)
            body.append(self.parse_statement())
            self.skip_newlines()
        self.advance()
        return body

    def parse_statement(self):
        first = self.peek()
        stmt = self.parse_statement_body()
        if not self.at_statement_end():
            tok = self.peek()
            msg = f"I didn't expect {describe(tok)} here."
            if first.kind == "NAME" and first.value in HINTS:
                msg += " " + HINTS[first.value]
            elif first.kind == "NAME":
                close = difflib.get_close_matches(first.value, STATEMENT_WORDS | STAGE_WORDS,
                                                  n=1, cutoff=0.6)
                if close:
                    msg += f" Did you mean '{close[0]}'?"
            raise EZError(msg, tok.line)
        return stmt

    def parse_statement_body(self):
        tok = self.peek()
        line = tok.line
        word = tok.value if tok.kind == "KEYWORD" else None

        if tok.kind == "COMMENT":
            self.advance()
            return Node("comment", line, text=tok.value)

        nxt = self.peek(1)
        if tok.kind == "NAME" and tok.value == "sprite" and nxt.kind == "STRING":
            return self.parse_sprite()
        if tok.kind == "NAME" and tok.value == "picture" and nxt.kind == "STRING":
            return self.parse_picture()
        if tok.kind == "NAME" and tok.value in SOFT_COMMANDS:
            allowed = SOFT_COMMANDS[tok.value]
            if allowed is None:
                # "costumes[1] = x" uses a variable, but "costumes ["🐱", "😺"]" is the command
                indexing = nxt.kind == "OP" and nxt.value == "[" and nxt.start == tok.end
                is_command = not indexing and not (nxt.kind == "OP" and nxt.value in ASSIGN_OPS + ("++", "--"))
            else:
                is_command = nxt.kind in ("NAME", "KEYWORD") and nxt.value in allowed
            if is_command:
                return self.parse_stage_command()

        if word == "say":
            self.advance()
            values = []
            if not self.at_statement_end():
                values.append(self.parse_expression())
                while self.check_op(","):
                    self.advance()
                    values.append(self.parse_expression())
            seconds = None
            if values and self.check("KEYWORD", "for"):  # say "hi" for 2 seconds
                self.advance()
                seconds = self.parse_expression()
                if self.check_word("seconds", "second"):
                    self.advance()
            return Node("say", line, values=values, seconds=seconds)

        if word == "forever":
            self.advance()
            return Node("forever", line, body=self.parse_block("forever"))

        if word == "repeat":
            self.advance()
            if self.check_word("until"):
                self.advance()
                cond = self.parse_condition()
                return Node("until", line, cond=cond, body=self.parse_block("repeat until"))
            if self.check_op("{"):
                raise EZError("How many times should I repeat? Write it like: repeat 5 { ... }"
                              "  (or use 'forever')", line)
            count = self.parse_expression()
            if self.check_word("times", "time"):
                self.advance()
            return Node("repeat", line, count=count, body=self.parse_block("repeat"))

        if word == "while":
            self.advance()
            cond = self.parse_condition()
            return Node("while", line, cond=cond, body=self.parse_block("while"))

        if word == "if":
            return self.parse_if()

        if word == "else":
            raise EZError("This 'else' doesn't have an 'if' right before it.", line)

        if word == "for":
            return self.parse_for()

        if word == "define":
            return self.parse_define()

        if word == "return":
            self.advance()
            value = None if self.at_statement_end() else self.parse_expression()
            return Node("return", line, value=value)

        if word == "stop":
            self.advance()
            if self.check_word("all"):  # stop all / stop all sounds
                self.advance()
                if self.check_word("sounds", "sound"):
                    self.advance()
                    return Node("stop_sounds", line)
                return Node("quit", line, how="stop all")
            if self.check_word("this"):  # stop this script
                self.advance()
                self.optional_words("script")
                return Node("stop_script", line)
            if self.check_word("other"):  # stop other scripts in sprite
                self.advance()
                self.optional_words("scripts", "script", "in", "sprite", "this")
                return Node("stop_others", line)
            return Node("stop", line)

        if word == "clear":
            self.advance()
            if self.check_word("graphic", "effects"):  # clear graphic effects
                self.optional_words("graphic", "effects", "effect")
                return Node("clear_effects", line, which="graphic")
            if self.check_word("sound"):  # clear sound effects
                self.optional_words("sound", "effects", "effect")
                return Node("clear_effects", line, which="sound")
            return Node("clear", line)

        if word in ("skip", "quit"):
            self.advance()
            return Node(word, line)

        if word == "wait":
            self.advance()
            if self.check_word("until"):  # wait until touching("Cat")
                self.advance()
                return Node("wait_until", line, cond=self.parse_condition())
            if self.at_statement_end():
                raise EZError("How long should I wait? Write it like: wait 1  (that's 1 second)", line)
            seconds = self.parse_expression()
            if self.check_word("seconds", "second"):
                self.advance()
            return Node("wait", line, seconds=seconds)

        if word == "add":
            self.advance()
            value = self.parse_expression()
            self.expect_word("to", "Write it like: add 5 to score  or  add \"apple\" to my_list")
            target = self.spanned(self.parse_postfix)
            return Node("add", line, value=value, target=target)

        if word == "remove":
            self.advance()
            value = self.parse_expression()
            self.expect_word("from", "Write it like: remove \"apple\" from my_list")
            target = self.spanned(self.parse_postfix)
            return Node("remove", line, value=value, target=target)

        # Otherwise: setting a variable (x = 5, x -= 10, x++) or a function call.
        expr = self.parse_expression()
        if self.check_op(*ASSIGN_OPS):
            op = self.advance().value
            self.check_target(expr, op, line)
            if self.at_statement_end():
                raise EZError(f"Put a value after '{op}', like: x {op} 5", line)
            value = self.parse_expression()
            return Node("assign", line, target=expr, op=op, value=value)
        if self.check_op("++", "--"):
            op = self.advance().value
            self.check_target(expr, op, line)
            return Node("assign", line, target=expr, op=op[0] + "=",
                        value=Node("num", line, value=1))
        if (not self.interactive and expr.kind == "binary" and expr.op == "=="
                and expr.left.kind == "name"):
            raise EZError(f"This line compares but doesn't do anything. To set a variable, "
                          f"use a single =, like: {expr.left.name} = ...", line)
        return Node("expr", line, expr=expr)

    def check_target(self, expr, op, line):
        if expr.kind not in ("name", "index"):
            raise EZError(f"'{op}' needs a variable on its left, like: score {op} 1", line)

    def parse_condition(self):
        if self.check_op("{"):
            raise EZError("I need a condition here, like: x > 5", self.peek().line)
        cond = self.parse_expression()
        if self.check_op("="):
            raise EZError("To compare things, use == (or the word 'is'). "
                          "A single = is for setting a variable.", self.peek().line)
        return cond

    def parse_if(self):
        line = self.advance().line
        cond = self.parse_condition()
        body = self.parse_block("if")
        else_body = None
        saved = self.pos
        while self.check("NEWLINE") or self.check("COMMENT"):
            self.advance()
        if self.check("KEYWORD", "else"):
            self.advance()
            if self.check("KEYWORD", "if"):
                else_body = [self.parse_if()]
            else:
                else_body = self.parse_block("else")
        else:
            self.pos = saved
        return Node("if", line, cond=cond, body=body, else_body=else_body)

    def parse_for(self):
        line = self.advance().line
        usage = ("Write it like: for each item in my_list { ... }  "
                 "or  for i from 1 to 10 { ... }")
        if self.check_word("each"):
            self.advance()
        var = self.expect_name(usage)
        if self.check_word("in"):
            self.advance()
            items = self.parse_expression()
            return Node("for_each", line, var=var, items=items,
                        body=self.parse_block("for each"))
        if self.check_word("from"):
            self.advance()
            start = self.parse_expression()
            self.expect_word("to", "Write it like: for i from 1 to 10 { ... }")
            end = self.parse_expression()
            step = None
            if self.check_word("step"):
                self.advance()
                step = self.parse_expression()
            return Node("for_range", line, var=var, start=start, end=end, step=step,
                        body=self.parse_block("for"))
        raise EZError(usage, line)

    def parse_define(self):
        line = self.advance().line
        fast = False
        if self.check_word("fast") and self.peek(1).kind == "NAME":  # runs without screen refresh
            self.advance()
            fast = True
        name = self.expect_name("Give your function a name, like: define greet(name) { ... }")
        params = []
        if self.check_op("("):
            self.advance()
            msg = "Inside ( ) list the names of the values it takes, like: define greet(name, age)"
            if not self.check_op(")"):
                params.append(self.expect_name(msg))
                while self.check_op(","):
                    self.advance()
                    params.append(self.expect_name(msg))
            self.expect_op(")", "I expected a ')' to close the list of values.")
        body = self.parse_block(f"define {name}")
        return Node("define", line, name=name, params=params, body=body, fast=fast)

    # ---- commands for sprites, the stage, sound and events (EZ Studio) ----

    def parse_stage_command(self):
        tok = self.advance()
        return getattr(self, "cmd_" + tok.value)(tok.line)

    def optional_words(self, *words):
        while self.check_word(*words):
            self.advance()

    def value_for(self, example):
        if self.at_statement_end():
            raise EZError(f"Write it like: {example}", self.peek().line)
        return self.parse_expression()

    def and_wait(self):
        """The "and wait" at the end of: broadcast "go" and wait"""
        if self.check("KEYWORD", "and") and self.check_word("wait", ahead=1):
            self.advance()
            self.advance()
            return True
        return False

    def place_ends(self, ahead):
        tok = self.peek(ahead)
        return (tok.kind in ("NEWLINE", "EOF") or (tok.kind == "OP" and tok.value == "}")
                or (tok.kind == "NAME" and tok.value == "in"))

    def parse_place(self, example, allow_xy=True):
        """random  /  mouse  /  "Cat"  /  x, y"""
        if self.at_statement_end():
            raise EZError(f"Where to? Write it like: {example}", self.peek().line)
        if self.check("KEYWORD", "random") and self.place_ends(1):
            self.advance()
            return {"place": "random"}
        if self.check_word("mouse", "mouse_pointer") and self.place_ends(1):
            self.advance()
            return {"place": "mouse"}
        first = self.parse_expression()
        if allow_xy and self.check_op(","):
            self.advance()
            return {"x": first, "y": self.parse_expression()}
        return {"place": first}

    def cmd_move(self, line):  # move 10 steps / move left 10
        way = self.advance().value if self.check_word("up", "down", "left", "right") else None
        amount = self.value_for("move 10 steps")
        self.optional_words("steps", "step")
        return Node("move", line, amount=amount, way=way)

    def cmd_turn(self, line):  # turn right 15 degrees
        if not self.check_word("right", "left"):
            raise EZError("Which way? Write it like: turn right 15  or  turn left 90", line)
        way = self.advance().value
        amount = self.value_for(f"turn {way} 90")
        self.optional_words("degrees", "degree")
        return Node("turn", line, amount=amount, way=way)

    def cmd_point(self, line):  # point in direction 90 / point towards "Cat"
        if self.check_word("towards", "toward"):
            self.advance()
            spot = self.parse_place('point towards "Cat"  or  point towards mouse', allow_xy=False)
            return Node("point_towards", line, place=spot["place"])
        if self.check_word("in"):
            self.advance()
            self.expect_word("direction", "Write it like: point in direction 90")
        return Node("point", line, direction=self.value_for("point in direction 90  (0 is up, 90 is right)"))

    def cmd_go(self, line):  # go to 0, 0 / go to random / go to front layer / go forward 1 layers
        if self.check_word("forward", "backward"):
            way = self.advance().value
            amount = self.value_for(f"go {way} 1 layers")
            self.optional_words("layers", "layer")
            return Node("layer", line, way=way, amount=amount)
        self.expect_word("to", "Write it like: go to 0, 0  or  go to random")
        if self.check_word("front", "back") and (self.at_end_after(1) or self.check_word("layer", ahead=1)):
            way = self.advance().value
            self.optional_words("layer")
            return Node("layer", line, way=way, amount=None)
        spot = self.parse_place("go to 0, 0  or  go to random  or  go to mouse")
        if "x" in spot:
            return Node("goto", line, x=spot["x"], y=spot["y"])
        return Node("goto_place", line, place=spot["place"])

    def cmd_glide(self, line):  # glide to 100, 0 in 1 second / glide to random in 1 second
        example = "glide to 100, 0 in 1 second"
        self.expect_word("to", f"Write it like: {example}")
        spot = self.parse_place(example)
        self.expect_word("in", f"How long should it take? Write it like: {example}")
        seconds = self.parse_expression()
        self.optional_words("seconds", "second", "secs")
        if "x" in spot:
            return Node("glide", line, x=spot["x"], y=spot["y"], seconds=seconds)
        return Node("glide_place", line, place=spot["place"], seconds=seconds)

    def cmd_bounce(self, line):  # bounce / bounce off the edge
        self.optional_words("off", "the", "edge", "edges", "walls")
        return Node("bounce", line)

    def cmd_pen(self, line):  # pen down / pen up / pen color "red" / pen size 5
        if self.check_word("down", "up"):
            return Node("pen", line, action=self.advance().value, value=None)
        if self.check_word("color", "colour", "size"):
            action = "size" if self.advance().value == "size" else "color"
            example = 'pen color "red"' if action == "color" else "pen size 5"
            return Node("pen", line, action=action, value=self.value_for(example))
        raise EZError('Write it like: pen down, pen up, pen color "red", or pen size 5', line)

    def cmd_show(self, line, visible=True):  # show / show variable score / show list my_list
        if self.check_word("variable", "list"):
            kind = self.advance().value
            verb = "show" if visible else "hide"
            name = self.expect_name(f"Which one? Write it like: {verb} {kind} score")
            return Node("monitor", line, show=visible, what=kind, name=name)
        return Node("visible", line, visible=visible)

    def cmd_hide(self, line):
        return self.cmd_show(line, visible=False)

    def cmd_costume(self, line):
        return Node("costume", line, value=self.value_for('costume "🐱"  or  costume 2'))

    def cmd_costumes(self, line):
        return Node("costumes", line, value=self.value_for('costumes ["🐱", "😺"]'))

    def cmd_background(self, line):
        return Node("backdrop", line, value=self.value_for('background "lightblue"'), wait=False,
                    word="background")

    def cmd_backdrop(self, line):  # backdrop "night" / backdrop "night" and wait
        if self.at_statement_end():
            raise EZError('Write it like: backdrop "lightblue"', line)
        value = self.spanned(self.parse_additive)
        return Node("backdrop", line, value=value, wait=self.and_wait(), word="backdrop")

    def cmd_backdrops(self, line):
        return Node("backdrops", line, value=self.value_for('backdrops ["white", "black"]'))

    def cmd_erase(self, line):  # erase all
        self.optional_words("all")
        return Node("erase", line)

    def cmd_think(self, line):  # think "Hmm..." / think "Hmm..." for 2 seconds
        value = self.value_for('think "Hmm..."')
        seconds = None
        if self.check("KEYWORD", "for"):
            self.advance()
            seconds = self.parse_expression()
            self.optional_words("seconds", "second", "secs")
        return Node("think", line, value=value, seconds=seconds)

    def cmd_next(self, line):  # next costume / next backdrop
        return Node("next_" + self.advance().value, line)

    def pen_param(self, verb):
        if not self.check_word(*PEN_PARAMS):
            raise EZError(f"Write it like: {verb} pen color 10  (color, saturation, brightness, "
                          f"transparency or size)", self.peek().line)
        return self.advance().value

    def cmd_set(self, line):
        what = self.advance().value
        if what == "rotation":
            self.expect_word("style", 'Write it like: set rotation style "left-right"')
            return Node("rotation_style", line, value=self.value_for('set rotation style "left-right"'))
        if what == "drag":
            self.expect_word("mode", 'Write it like: set drag mode "draggable"')
            return Node("drag_mode", line, value=self.value_for('set drag mode "draggable"'))
        if what == "pen":
            param = self.pen_param("set")
            self.expect_word("to", f"Write it like: set pen {param} to 50")
            return Node("pen_param", line, op="set", param=param,
                        value=self.value_for(f"set pen {param} to 50"))
        if what in GRAPHIC_EFFECTS | SOUND_EFFECTS:
            self.expect_word("effect", f"Write it like: set {what} effect to 50")
            self.expect_word("to", f"Write it like: set {what} effect to 50")
            return Node("effect", line, op="set", name=what,
                        value=self.value_for(f"set {what} effect to 50"))
        self.expect_word("to", f"Write it like: set {what} to ...")
        return Node("setting", line, op="set", name=what, value=self.value_for(f"set {what} to ..."))

    def cmd_change(self, line):
        what = self.advance().value
        if what == "pen":
            param = self.pen_param("change")
            self.expect_word("by", f"Write it like: change pen {param} by 10")
            return Node("pen_param", line, op="change", param=param,
                        value=self.value_for(f"change pen {param} by 10"))
        if what in GRAPHIC_EFFECTS | SOUND_EFFECTS:
            self.expect_word("effect", f"Write it like: change {what} effect by 25")
            self.expect_word("by", f"Write it like: change {what} effect by 25")
            return Node("effect", line, op="change", name=what,
                        value=self.value_for(f"change {what} effect by 25"))
        self.expect_word("by", f"Write it like: change {what} by 10")
        return Node("setting", line, op="change", name=what, value=self.value_for(f"change {what} by 10"))

    def cmd_play(self, line):  # play sound "pop" until done / play drum 1 for 0.25 beats / play note 60 ...
        what = self.advance().value
        if what == "sound":
            sound = self.value_for('play sound "pop"')
            wait = False
            if self.check_word("until"):
                self.advance()
                self.expect_word("done", 'Write it like: play sound "pop" until done')
                wait = True
            return Node("sound", line, value=sound, wait=wait)
        example = f"play {what} {'1' if what == 'drum' else '60'} for 0.25 beats"
        number = self.value_for(example)
        self.expect_word("for", f"How long? Write it like: {example}")
        beats = self.parse_expression()
        self.optional_words("beats", "beat")
        return Node(what, line, value=number, beats=beats)

    def cmd_start(self, line):  # start sound "pop"
        self.advance()
        return Node("sound", line, value=self.value_for('start sound "pop"'), wait=False)

    def cmd_rest(self, line):  # rest for 0.5 beats
        self.advance()
        beats = self.value_for("rest for 0.5 beats")
        self.optional_words("beats", "beat")
        return Node("rest", line, beats=beats)

    def cmd_speak(self, line):
        return Node("speak", line, value=self.value_for('speak "Hello!"'))

    def cmd_stamp(self, line):
        return Node("stamp", line)

    def cmd_reset(self, line):  # reset timer
        self.advance()
        return Node("reset_timer", line)

    def cmd_broadcast(self, line):  # broadcast "start" / broadcast "start" and wait
        if self.at_statement_end():
            raise EZError('Write it like: broadcast "start"', line)
        value = self.spanned(self.parse_additive)
        return Node("broadcast", line, value=value, wait=self.and_wait())

    def cmd_create(self, line):  # create clone of myself / create clone of "Cat"
        self.advance()
        self.expect_word("of", "Write it like: create clone of myself")
        if self.check_word("myself", "me"):
            self.advance()
            return Node("clone", line, target=None)
        return Node("clone", line, target=self.value_for("create clone of myself"))

    def cmd_delete(self, line):  # delete this clone / delete 1 of my_list / delete all of my_list
        if self.check_word("this") and self.check_word("clone", ahead=1):
            self.advance()
            self.advance()
            return Node("delete_clone", line)
        index = None
        if self.check_word("all") and self.check_word("of", ahead=1):
            self.advance()
        else:
            index = self.value_for("delete 1 of my_list  or  delete all of my_list")
        self.expect_word("of", "Write it like: delete 1 of my_list")
        return Node("list_delete", line, index=index, target=self.spanned(self.parse_postfix))

    def cmd_insert(self, line):  # insert "apple" at 1 of my_list
        value = self.value_for('insert "apple" at 1 of my_list')
        self.expect_word("at", 'Write it like: insert "apple" at 1 of my_list')
        index = self.parse_expression()
        self.expect_word("of", 'Write it like: insert "apple" at 1 of my_list')
        return Node("list_insert", line, value=value, index=index, target=self.spanned(self.parse_postfix))

    def cmd_when(self, line):
        """when run clicked / when key "space" pressed / when clicked / when backdrop switches to "x"
        / when timer > 5 / when loudness > 10 / when I receive "start" / when I start as a clone"""
        usage = 'Write it like: when key "space" pressed { ... }  or  when I receive "start" { ... }'
        word = self.advance().value
        arg = None
        if word == "run":
            self.optional_words("clicked", "is")
            hat = "run"
        elif word == "key":
            arg = self.value_for('when key "space" pressed { ... }')
            self.expect_word("pressed", 'Write it like: when key "space" pressed { ... }')
            hat = "key"
        elif word in ("clicked", "this", "stage"):
            self.optional_words("sprite", "stage", "is", "clicked")
            hat = "clicked"
        elif word == "backdrop":
            self.optional_words("switches", "to")
            arg = self.value_for('when backdrop switches to "night" { ... }')
            hat = "backdrop"
        elif word in ("timer", "loudness"):
            self.expect_op(">", f"Write it like: when {word} > 10 {{ ... }}")
            arg = self.parse_expression()
            hat = word
        elif self.check_word("receive", "get"):  # when I receive "start"
            self.advance()
            arg = self.value_for('when I receive "start" { ... }')
            hat = "receive"
        elif self.check_word("start"):  # when I start as a clone
            self.advance()
            self.optional_words("as", "a", "clone")
            hat = "clone"
        else:
            raise EZError(usage, line)
        body = self.parse_block("when")
        return Node("when", line, hat=hat, arg=arg, body=body)

    def parse_sprite(self):
        """sprite "Cat" costume "🐱" at 100, -50 { ...its own code... }"""
        start = self.advance()
        name = self.plain_text(self.advance(), 'A sprite\'s name must be plain text, like: sprite "Cat" { ... }')
        costume, x, y = None, 0, 0
        while True:
            if self.check_word("costume"):
                self.advance()
                costume = self.plain_text(self.advance(), 'Write the costume like: costume "🐱"')
            elif self.check_word("at"):
                self.advance()
                x = self.signed_number()
                self.expect_op(",", "Write the position like: at 100, -50")
                y = self.signed_number()
            else:
                break
        opening = self.expect_op("{", "I expected a '{' to start the sprite's code.")
        body = []
        self.skip_newlines()
        while not self.check_op("}"):
            if self.check("EOF"):
                raise EZError(f"The '{{' for sprite \"{name}\" is never closed. "
                              f"Add a '}}' where its code ends.", opening.line)
            body.append(self.parse_statement())
            self.skip_newlines()
        closing = self.advance()
        return Node("sprite", start.line, name=name, costume=costume, x=x, y=y, body=body,
                    start=start.start, end=closing.end,
                    body_start=opening.end, body_end=closing.start)

    def parse_picture(self):
        """picture "my cat" "data:image/png;base64,..."  - a costume drawn in EZ Studio"""
        start = self.advance()
        usage = 'Write it like: picture "name" "data:image/png;base64,..."'
        name = self.plain_text(self.advance(), usage)
        data_tok = self.advance()
        data = self.plain_text(data_tok, usage)
        return Node("picture", start.line, name=name, data=data, start=start.start, end=data_tok.end)

    def plain_text(self, tok, message):
        if tok.kind != "STRING" or not all(isinstance(p, str) for p in tok.value):
            raise EZError(message, tok.line)
        return "".join(tok.value)

    def signed_number(self):
        sign = 1
        if self.check_op("-"):
            self.advance()
            sign = -1
        tok = self.advance()
        if tok.kind != "NUMBER":
            raise EZError("Write the position like: at 100, -50", tok.line)
        return sign * tok.value

    def at_end_after(self, ahead):
        tok = self.peek(ahead)
        return tok.kind in ("NEWLINE", "EOF") or (tok.kind == "OP" and tok.value in ("}", ")", ","))

    # ---- expressions, from loosest to tightest ----

    def parse_expression(self):
        return self.spanned(self.parse_or)

    def parse_or(self):
        left = self.parse_and()
        while self.check("KEYWORD", "or"):
            line = self.advance().line
            left = Node("binary", line, op="or", left=left, right=self.parse_and())
        return left

    def parse_and(self):
        left = self.parse_not()
        while self.check("KEYWORD", "and"):
            line = self.advance().line
            left = Node("binary", line, op="and", left=left, right=self.parse_not())
        return left

    def parse_not(self):
        if self.check("KEYWORD", "not"):
            line = self.advance().line
            return Node("not", line, operand=self.parse_not())
        return self.parse_comparison()

    def parse_comparison(self):
        left = self.parse_additive()
        while True:
            tok = self.peek()
            if self.check_op("==", "!=", "<", ">", "<=", ">="):
                op = self.advance().value
            elif self.check("KEYWORD", "is"):
                self.advance()
                op = self.parse_is_words()
            elif self.check("KEYWORD", "contains"):
                self.advance()
                op = "contains"
            else:
                return left
            left = Node("binary", tok.line, op=op, left=left, right=self.parse_additive())

    def parse_is_words(self):
        """'is', 'is not', 'is more than', 'is less than', 'is at least', 'is at most'"""
        if self.check("KEYWORD", "not"):
            self.advance()
            return "!="
        if self.check_word("more", "greater", "bigger") and self.check_word("than", ahead=1):
            self.advance(); self.advance()
            return ">"
        if self.check_word("less", "smaller", "fewer") and self.check_word("than", ahead=1):
            self.advance(); self.advance()
            return "<"
        if self.check_word("at") and self.check_word("least", ahead=1):
            self.advance(); self.advance()
            return ">="
        if self.check_word("at") and self.check_word("most", ahead=1):
            self.advance(); self.advance()
            return "<="
        return "=="

    def parse_additive(self):
        left = self.parse_multiplicative()
        while self.check_op("+", "-"):
            tok = self.advance()
            left = Node("binary", tok.line, op=tok.value, left=left,
                        right=self.parse_multiplicative())
        return left

    def parse_multiplicative(self):
        left = self.parse_unary()
        while self.check_op("*", "/", "%"):
            if self.check_op("%") and self.at_end_after(1):  # "set size to 100%" - a percent sign
                self.advance()
                break
            tok = self.advance()
            left = Node("binary", tok.line, op=tok.value, left=left, right=self.parse_unary())
        return left

    def parse_unary(self):
        if self.check_op("-"):
            line = self.advance().line
            return Node("neg", line, operand=self.parse_unary())
        return self.parse_power()

    def parse_power(self):
        base = self.parse_postfix()
        if self.check_op("^"):
            line = self.advance().line
            return Node("binary", line, op="^", left=base, right=self.parse_unary())
        return base

    def parse_postfix(self):
        expr = self.parse_primary()
        while True:
            if self.check_op("("):
                line = self.advance().line
                args = []
                if not self.check_op(")"):
                    args.append(self.parse_expression())
                    while self.check_op(","):
                        self.advance()
                        args.append(self.parse_expression())
                self.expect_op(")", "I expected a ')' to close the ( ).")
                expr = Node("call", line, func=expr, args=args)
            elif self.check_op("["):
                line = self.advance().line
                index = self.parse_expression()
                self.expect_op("]", "I expected a ']' to close the [ ].")
                expr = Node("index", line, target=expr, index=index)
            else:
                return expr

    def parse_primary(self):
        tok = self.peek()
        line = tok.line
        if tok.kind == "NUMBER":
            self.advance()
            return Node("num", line, value=tok.value)
        if tok.kind == "STRING":
            self.advance()
            return self.make_string(tok)
        if tok.kind == "NAME":
            self.advance()
            return Node("name", line, name=tok.value)
        if tok.kind == "KEYWORD":
            constants = {"true": True, "false": False, "nothing": None}
            if tok.value in constants:
                self.advance()
                return Node("num", line, value=constants[tok.value])
            if tok.value == "ask":
                self.advance()
                prompt = None
                if not (self.at_statement_end() or self.check_op(")", ",", "]")):
                    prompt = self.spanned(self.parse_additive)
                return Node("ask", line, prompt=prompt)
            if tok.value == "random":
                self.advance()
                if self.check_word("from"):
                    self.advance()
                    return Node("random_pick", line, items=self.parse_unary())
                low = self.parse_unary()
                self.expect_word("to", "Write it like: random 1 to 10  or  random from my_list")
                high = self.parse_unary()
                return Node("random", line, low=low, high=high)
            raise EZError(f"'{tok.value}' is a special EZ word and can't go here.", line)
        if tok.kind == "OP" and tok.value == "(":
            self.advance()
            expr = self.parse_expression()
            self.expect_op(")", "I expected a ')' to match the '('.")
            return expr
        if tok.kind == "OP" and tok.value == "[":
            self.advance()
            items = []
            while not self.check_op("]"):
                items.append(self.parse_expression())
                if not self.check_op(","):
                    break
                self.advance()
            self.expect_op("]", "I expected a ']' to close the list.")
            return Node("list", line, items=items)
        if tok.kind in ("NEWLINE", "EOF"):
            raise EZError("This line ended too early - I expected a value at the end.", line)
        raise EZError(f"I didn't expect {describe(tok)} here.", line)

    def make_string(self, tok):
        if all(isinstance(p, str) for p in tok.value):
            return Node("str", tok.line, value="".join(tok.value))
        parts = []
        for p in tok.value:
            if isinstance(p, str):
                parts.append(p)
                continue
            sub = Parser(tokenize(p[1], tok.line))
            sub.skip_newlines()
            expr = sub.parse_expression()
            sub.skip_newlines()
            if not sub.check("EOF"):
                raise EZError(f"I couldn't understand {{{p[1]}}} inside the text.", tok.line)
            parts.append(expr)
        return Node("interp", tok.line, parts=parts)


# ======================================================================
#  Step 3: Interpreter - do what the tree says
# ======================================================================

class Env:
    """A set of variables. Functions get their own, linked to the outside one."""

    def __init__(self, parent=None, is_builtin=False):
        self.vars = {}
        self.parent = parent
        self.is_builtin = is_builtin

    def find(self, name):
        env = self
        while env is not None:
            if name in env.vars:
                return env
            env = env.parent
        return None


def need_number(x, what):
    if not is_number(x):
        raise EZError(f"{what} needs a number, but got {type_name(x)}.")


def make_builtins():
    def length(x):
        if isinstance(x, (str, list)):
            return len(x)
        raise EZError(f"length() needs a list or text, but got {type_name(x)}.")

    def ez_round(x, digits=0):
        need_number(x, "round()")
        need_number(digits, "round()")
        factor = 10 ** int(digits)
        return normalize(math.floor(x * factor + 0.5) / factor)

    def ez_abs(x):
        need_number(x, "abs()")
        return abs(x)

    def ez_sqrt(x):
        need_number(x, "sqrt()")
        if x < 0:
            raise EZError("I can't take the square root of a negative number.")
        return normalize(math.sqrt(x))

    def ez_number(x):
        if is_number(x):
            return x
        if isinstance(x, str) and is_number(auto_number(x)):
            return auto_number(x)
        raise EZError(f"I can't turn {to_text(x, True)} into a number.")

    def ez_is_number(x):
        return is_number(x)

    def pick(name, chooser, args):
        values = args[0] if len(args) == 1 and isinstance(args[0], list) else list(args)
        if not values:
            raise EZError(f"{name}() needs at least one value.")
        if not (all(is_number(v) for v in values) or all(isinstance(v, str) for v in values)):
            raise EZError(f"{name}() needs all numbers or all text.")
        return chooser(values)

    def join(*args):
        # join(my_list, ", ") puts a list together; join("apple", "banana") sticks text together
        if args and isinstance(args[0], list):
            between = to_text(args[1]) if len(args) > 1 else " "
            return between.join(to_text(i) for i in args[0])
        return "".join(to_text(a) for a in args)

    def math_fn(name, fn, positive=False):
        def run(x):
            need_number(x, f"{name}()")
            if positive and x <= 0:
                if x == 0:
                    return -math.inf
                raise EZError(f"{name}() needs a positive number.")
            try:
                return normalize(round(fn(x), 10))
            except (OverflowError, ValueError):
                raise EZError(f"{name}() can't handle {to_text(x)}.")
        return run

    def tan(x):
        need_number(x, "tan()")
        if x % 360 == 90:
            return math.inf
        if x % 360 == 270:
            return -math.inf
        return normalize(round(math.tan(math.radians(x)), 10))

    def inverse(name, fn):
        def run(x):
            need_number(x, f"{name}()")
            if name != "atan" and not -1 <= x <= 1:
                raise EZError(f"{name}() needs a number from -1 to 1.")
            return normalize(round(math.degrees(fn(x)), 10))
        return run

    def letter_of(n, text):
        text = to_text(text)
        need_number(n, "letter_of()")
        n = int(n)
        return text[n - 1] if 1 <= n <= len(text) else ""

    def position_of(item, items):
        if not isinstance(items, list):
            raise EZError(f"position_of() needs a list second, like: position_of(\"apple\", my_list)")
        for i, x in enumerate(items, 1):
            if values_equal(x, item):
                return i
        return 0

    def current(unit):
        now = time.localtime()
        unit = to_text(unit).strip().lower().replace("_", " ")
        values = {"year": now.tm_year, "month": now.tm_mon, "date": now.tm_mday,
                  "day of week": (now.tm_wday + 1) % 7 + 1, "hour": now.tm_hour,
                  "minute": now.tm_min, "second": now.tm_sec}
        if unit not in values:
            raise EZError('current() needs one of: "year", "month", "date", "day of week", '
                          '"hour", "minute", "second"')
        return values[unit]

    def days_since_2000():
        return normalize(round((time.time() - 946684800) / 86400, 6))

    def username():
        try:
            return getpass.getuser()
        except Exception:
            return ""

    def split(text, by=None):
        if not isinstance(text, str):
            raise EZError(f"split() needs text, but got {type_name(text)}.")
        if by is None:
            return text.split()
        if by == "":
            return list(text)
        return text.split(to_text(by))

    return [
        Builtin("length", length, 1, 1, "length(my_list)"),
        Builtin("round", ez_round, 1, 2, "round(3.7)  or  round(3.14159, 2)"),
        Builtin("abs", ez_abs, 1, 1, "abs(-5)"),
        Builtin("sqrt", ez_sqrt, 1, 1, "sqrt(16)"),
        Builtin("number", ez_number, 1, 1, "number(\"42\")"),
        Builtin("is_number", ez_is_number, 1, 1, "is_number(x)"),
        Builtin("text", lambda x: to_text(x), 1, 1, "text(42)"),
        Builtin("upper", lambda x: to_text(x).upper(), 1, 1, "upper(\"hi\")"),
        Builtin("lower", lambda x: to_text(x).lower(), 1, 1, "lower(\"HI\")"),
        Builtin("min", lambda *a: pick("min", min, a), 1, None, "min(3, 7)  or  min(my_list)"),
        Builtin("max", lambda *a: pick("max", max, a), 1, None, "max(3, 7)  or  max(my_list)"),
        Builtin("join", join, 1, None, "join(\"apple\", \"banana\")  or  join(my_list, \", \")"),
        Builtin("split", split, 1, 2, "split(\"a,b,c\", \",\")"),
        Builtin("floor", math_fn("floor", math.floor), 1, 1, "floor(2.7)"),
        Builtin("ceiling", math_fn("ceiling", math.ceil), 1, 1, "ceiling(2.1)"),
        Builtin("sin", math_fn("sin", lambda x: math.sin(math.radians(x))), 1, 1, "sin(30)"),
        Builtin("cos", math_fn("cos", lambda x: math.cos(math.radians(x))), 1, 1, "cos(60)"),
        Builtin("tan", tan, 1, 1, "tan(45)"),
        Builtin("asin", inverse("asin", math.asin), 1, 1, "asin(0.5)"),
        Builtin("acos", inverse("acos", math.acos), 1, 1, "acos(0.5)"),
        Builtin("atan", inverse("atan", math.atan), 1, 1, "atan(1)"),
        Builtin("ln", math_fn("ln", math.log, positive=True), 1, 1, "ln(10)"),
        Builtin("log", math_fn("log", math.log10, positive=True), 1, 1, "log(100)"),
        Builtin("exp", math_fn("exp", math.exp), 1, 1, "exp(1)"),
        Builtin("letter_of", letter_of, 2, 2, "letter_of(1, \"apple\")"),
        Builtin("position_of", position_of, 2, 2, "position_of(\"apple\", my_list)"),
        Builtin("current", current, 1, 1, "current(\"hour\")"),
        Builtin("days_since_2000", days_since_2000, 0, 0, "days_since_2000()"),
        Builtin("username", username, 0, 0, "username()"),
    ]


class ConsoleIO:
    """How a program talks to the world when it runs in a terminal.
    EZ Studio swaps in its own version that shows things on the stage."""

    stage = None  # no sprites in the terminal
    fast = 0

    def __init__(self):
        self.answer = ""
        self.timer_start = time.monotonic()

    def say(self, text):
        print(text, flush=True)

    def say_for(self, text, seconds):
        self.say(text)
        self.wait(seconds)

    think = say
    think_for = say_for

    def ask(self, prompt):
        if prompt and not prompt.endswith((" ", "\n")):
            prompt += " "
        sys.stdout.flush()
        try:
            self.answer = input(prompt)
        except EOFError:
            self.answer = ""
        return self.answer

    def value(self, name):
        """answer and timer work in the terminal; the rest need the stage."""
        if name == "answer":
            return auto_number(self.answer)
        if name == "timer":
            return normalize(round(time.monotonic() - self.timer_start, 3))
        raise EZError(f"'{name}' works with sprites on the stage, so it only works in "
                      f"EZ Studio. Start it with:  python studio.py")

    def reset_timer(self):
        self.timer_start = time.monotonic()

    def wait(self, seconds):
        sys.stdout.flush()
        if seconds > 0:
            time.sleep(seconds)

    def clear(self):
        if sys.stdout.isatty():
            os.system("cls" if os.name == "nt" else "clear")

    def tick(self):
        """Called after every round of a loop."""


SENSORS = [  # name, how many values it takes, example
    ("touching_color", 1, 'touching_color("#ff0000")'),
    ("color_touching", 2, 'color_touching("#ff0000", "#0000ff")'),
    ("mouse_down", 0, "mouse_down()"),
    ("x_of", 1, 'x_of("Cat")'), ("y_of", 1, 'y_of("Cat")'), ("direction_of", 1, 'direction_of("Cat")'),
    ("size_of", 1, 'size_of("Cat")'), ("volume_of", 1, 'volume_of("Cat")'),
    ("costume_number_of", 1, 'costume_number_of("Cat")'),
    ("costume_name_of", 1, 'costume_name_of("Cat")'),
    ("variable_of", 2, 'variable_of("score", "Cat")'),
]


class Interpreter:
    def __init__(self, io=None, shared_vars=None, globals_env=None):
        self.io = io or ConsoleIO()
        self.builtins = Env(is_builtin=True)
        for b in make_builtins():
            self.builtins.vars[b.name] = b
        for b in (Builtin("key_pressed", self.key_pressed, 1, 1, 'key_pressed("space")'),
                  Builtin("touching_edge", self.touching_edge, 0, 0, "touching_edge()"),
                  Builtin("touching", self.touching, 1, 1, 'touching("Cat")'),
                  Builtin("distance_to", self.distance_to, 1, 1, 'distance_to("Cat")')):
            self.builtins.vars[b.name] = b
        for name, count, usage in SENSORS:
            self.builtins.vars[name] = Builtin(name, self.sensor(name), count, count, usage)
        if globals_env is not None:
            self.globals = globals_env  # another script of the same sprite: share its variables
        elif shared_vars is None:
            self.globals = Env(self.builtins)
        else:
            # A sprite in EZ Studio: its own variables first, then the ones
            # the Stage made (shared by every sprite), then the built-ins.
            shared = Env(self.builtins)
            shared.vars = shared_vars
            self.globals = Env(shared)
        self.depth = 0
        self.exec_table = {name[5:]: getattr(self, name)
                           for name in dir(self) if name.startswith("exec_")}
        self.eval_table = {name[5:]: getattr(self, name)
                           for name in dir(self) if name.startswith("eval_")}

    # ---- variables ----

    def get_var(self, name, env, line):
        found = env.find(name)
        if found is None:
            if name in STAGE_VALUES:
                try:
                    return self.io.value(name)
                except EZError as e:
                    raise EZError(e.message, line)
            raise EZError(self.unknown_name(name, env), line)
        return found.vars[name]

    def set_var(self, name, value, env, line=None):
        # Change the variable where it already lives (so a function can
        # change "score"), otherwise create it right here.
        found = env.find(name)
        if found is None and name in SETTABLE_VALUES and self.io.stage is not None:
            # x_position += 10 moves the sprite
            if not is_number(value):
                raise EZError(f"'{name}' belongs to the sprite, so it needs a number.", line)
            self.io.stage.set_value(name, value)
            return
        if found is None or found.is_builtin:
            found = env
        found.vars[name] = value

    def unknown_name(self, name, env, calling=False):
        msg = f"I don't know what '{name}' is."
        if name in HINTS:
            return msg + " " + HINTS[name]
        known = set(KEYWORDS)
        e = env
        while e is not None:
            known.update(e.vars)
            e = e.parent
        close = difflib.get_close_matches(name, known, n=1, cutoff=0.75)
        if close:
            return (msg + f" Did you mean '{close[0]}'? Or if you meant the text {name}, "
                          f"put it in quotes: \"{name}\"")
        if calling:
            return msg + f" If it's your own function, make it first with: define {name}() {{ ... }}"
        return (msg + f" If it's a variable, give it a value first (like: {name} = 0)."
                      f" If you meant text, put it in quotes: \"{name}\"")

    # ---- running statements ----

    def run_block(self, statements, env):
        for stmt in statements:
            self.execute(stmt, env)

    def execute(self, node, env):
        try:
            return self.exec_table[node.kind](node, env)
        except EZError as e:
            if e.line is None:
                e.line = node.line
            raise

    def loop_round(self, body, env):
        """Run one round of a loop. Returns False when the loop should stop."""
        try:
            self.run_block(body, env)
        except SkipLoop:
            pass
        except StopLoop:
            return False
        self.io.tick()
        return True

    def number_for(self, node, env, what):
        value = self.evaluate(node, env)
        if not is_number(value):
            raise EZError(f"{what} needs a number, but got {type_name(value)}.", node.line)
        return value

    def exec_say(self, node, env):
        text = " ".join(to_text(self.evaluate(v, env)) for v in node.values)
        if node.seconds is None:
            self.io.say(text)
        else:
            self.io.say_for(text, self.number_for(node.seconds, env, "'say ... for'"))

    def exec_forever(self, node, env):
        while self.loop_round(node.body, env):
            pass

    def exec_repeat(self, node, env):
        count = self.number_for(node.count, env, "repeat")
        for _ in range(int(count)):
            if not self.loop_round(node.body, env):
                break

    def exec_while(self, node, env):
        while truthy(self.evaluate(node.cond, env)):
            if not self.loop_round(node.body, env):
                break

    def exec_until(self, node, env):
        while not truthy(self.evaluate(node.cond, env)):
            if not self.loop_round(node.body, env):
                break

    def exec_if(self, node, env):
        if truthy(self.evaluate(node.cond, env)):
            self.run_block(node.body, env)
        elif node.else_body is not None:
            self.run_block(node.else_body, env)

    def exec_for_each(self, node, env):
        items = self.evaluate(node.items, env)
        if not isinstance(items, (list, str)):
            raise EZError(f"'for each' needs a list or text to go through, "
                          f"but got {type_name(items)}.", node.line)
        for item in list(items):
            self.set_var(node.var, item, env, node.line)
            if not self.loop_round(node.body, env):
                break

    def exec_for_range(self, node, env):
        start = self.number_for(node.start, env, "'for ... from'")
        end = self.number_for(node.end, env, "'for ... to'")
        if node.step is None:
            step = 1 if start <= end else -1  # counts down by itself
        else:
            step = self.number_for(node.step, env, "'step'")
            if step == 0:
                raise EZError("step can't be 0 - the loop would never finish.", node.line)
        k = 0
        while True:
            i = start + k * step
            if isinstance(i, float):
                i = normalize(round(i, 12))
            if (step > 0 and i > end) or (step < 0 and i < end):
                break
            self.set_var(node.var, i, env, node.line)
            if not self.loop_round(node.body, env):
                break
            k += 1

    def exec_define(self, node, env):
        env.vars[node.name] = Function(node.name, node.params, node.body, env,
                                       getattr(node, "fast", False))

    def exec_return(self, node, env):
        raise ReturnValue(None if node.value is None else self.evaluate(node.value, env))

    def exec_stop(self, node, env):
        raise StopLoop(node.line)

    def exec_skip(self, node, env):
        raise SkipLoop(node.line)

    def exec_wait(self, node, env):
        self.io.wait(self.number_for(node.seconds, env, "wait"))

    def exec_add(self, node, env):
        value = self.evaluate(node.value, env)
        target = self.evaluate(node.target, env)
        if isinstance(target, list):
            target.append(value)
        elif is_number(target) and is_number(value):
            self.store(node.target, normalize(target + value), env, node.line)
        elif isinstance(target, str):
            self.store(node.target, target + to_text(value), env, node.line)
        else:
            raise EZError(f"I can't add {type_name(value)} to {type_name(target)}. "
                          f"(To make a list, write: my_list = [])", node.line)

    def exec_remove(self, node, env):
        value = self.evaluate(node.value, env)
        target = self.evaluate(node.target, env)
        if isinstance(target, list):
            for i, item in enumerate(target):
                if values_equal(item, value):
                    del target[i]
                    break
        elif is_number(target) and is_number(value):
            self.store(node.target, normalize(target - value), env, node.line)
        elif isinstance(target, str):
            self.store(node.target, target.replace(to_text(value), ""), env, node.line)
        else:
            raise EZError(f"I can't remove {type_name(value)} from {type_name(target)}.",
                          node.line)

    def exec_clear(self, node, env):
        self.io.clear()

    def exec_quit(self, node, env):
        raise QuitProgram()

    def exec_comment(self, node, env):
        pass

    def exec_picture(self, node, env):
        pass  # a drawing for EZ Studio; it only matters there

    def exec_wait_until(self, node, env):
        while not truthy(self.evaluate(node.cond, env)):
            self.io.wait(1 / 30)

    def exec_sprite(self, node, env):
        if self.io.stage is None:
            raise EZError("Sprites only work in EZ Studio. Open this file there:  python studio.py",
                          node.line)
        raise EZError("A sprite can't go inside other code. Use the + Sprite button under the "
                      "stage to add one.", node.line)

    # ---- sprites on the stage (EZ Studio) ----

    def stage(self, line, thing="That command"):
        if self.io.stage is None:
            raise EZError(f"{thing} works with sprites on the stage, so it only works in "
                          f"EZ Studio. Start it with:  python studio.py", line)
        return self.io.stage

    def key_pressed(self, key):
        return self.stage(None, "key_pressed()").key_pressed(to_text(key))

    def touching_edge(self):
        return self.stage(None, "touching_edge()").touching_edge()

    def touching(self, what):
        return self.stage(None, "touching()").touching(to_text(what))

    def distance_to(self, what):
        return self.stage(None, "distance_to()").distance_to(to_text(what))

    def sensor(self, name):
        def run(*args):
            return self.stage(None, f"{name}()").sense(name, args)
        return run

    def text_for(self, node, env):
        return to_text(self.evaluate(node, env))

    def place(self, place, env):
        """random / mouse / a sprite's name"""
        if isinstance(place, str):
            return place
        value = self.evaluate(place, env)
        if not isinstance(value, str):
            raise EZError('Use random, mouse, or a sprite\'s name in quotes like "Cat". '
                          'For a spot, give two numbers: go to 0, 0')
        return value

    def exec_erase(self, node, env):
        self.stage(node.line).erase_all()

    def exec_point_towards(self, node, env):
        stage = self.stage(node.line)
        stage.point_towards(self.place(node.place, env))

    def exec_goto_place(self, node, env):
        stage = self.stage(node.line)
        stage.go_to_place(self.place(node.place, env))

    def exec_glide_place(self, node, env):
        stage = self.stage(node.line)
        place = self.place(node.place, env)
        stage.glide_to_place(place, self.number_for(node.seconds, env, "glide"), self.io)

    def exec_rotation_style(self, node, env):
        stage = self.stage(node.line)
        stage.set_rotation_style(self.text_for(node.value, env))

    def exec_drag_mode(self, node, env):
        stage = self.stage(node.line)
        stage.set_drag_mode(self.text_for(node.value, env))

    def exec_think(self, node, env):
        text = self.text_for(node.value, env)
        if node.seconds is None:
            self.io.think(text)
        else:
            self.io.think_for(text, self.number_for(node.seconds, env, "'think ... for'"))

    def exec_next_costume(self, node, env):
        self.stage(node.line).next_costume()

    def exec_costumes(self, node, env):
        stage = self.stage(node.line)
        value = self.evaluate(node.value, env)
        if not isinstance(value, list) or not value:
            raise EZError('costumes needs a list, like: costumes ["🐱", "😺"]', node.line)
        stage.set_costumes([None if to_text(v) == "turtle" else to_text(v) for v in value])

    def exec_backdrop(self, node, env):
        stage = self.stage(node.line)
        self.needs_quotes(node.value, env, node.word + ' "{}"')
        value = self.evaluate(node.value, env)
        stage.switch_backdrop(value if is_number(value) else to_text(value), node.wait, self.io)

    def exec_next_backdrop(self, node, env):
        self.stage(node.line).next_backdrop(self.io)

    def exec_backdrops(self, node, env):
        stage = self.stage(node.line)
        value = self.evaluate(node.value, env)
        if not isinstance(value, list) or not value:
            raise EZError('backdrops needs a list, like: backdrops ["white", "black"]', node.line)
        stage.set_backdrops([to_text(v) for v in value])

    def exec_setting(self, node, env):  # set/change size, volume, tempo, instrument, voice, language
        stage = self.stage(node.line)
        if node.name in ("voice", "language"):
            stage.setting(node.name, node.op, self.text_for(node.value, env))
        else:
            stage.setting(node.name, node.op, self.number_for(node.value, env, f"{node.op} {node.name}"))

    def exec_effect(self, node, env):
        stage = self.stage(node.line)
        stage.effect(node.op, node.name, self.number_for(node.value, env, f"the {node.name} effect"))

    def exec_clear_effects(self, node, env):
        self.stage(node.line).clear_effects(node.which)

    def exec_layer(self, node, env):
        stage = self.stage(node.line)
        amount = None if node.amount is None else self.number_for(node.amount, env, "layers")
        stage.move_layer(node.way, amount)

    def exec_sound(self, node, env):
        stage = self.stage(node.line)
        self.needs_quotes(node.value, env, 'play sound "{}"')
        stage.play_sound(self.text_for(node.value, env), node.wait, self.io)

    def exec_stop_sounds(self, node, env):
        self.stage(node.line).stop_sounds()

    def exec_drum(self, node, env):
        stage = self.stage(node.line)
        stage.play_drum(self.number_for(node.value, env, "play drum"),
                        self.number_for(node.beats, env, "beats"), self.io)

    def exec_note(self, node, env):
        stage = self.stage(node.line)
        stage.play_note(self.number_for(node.value, env, "play note"),
                        self.number_for(node.beats, env, "beats"), self.io)

    def exec_rest(self, node, env):
        stage = self.stage(node.line)
        stage.rest(self.number_for(node.beats, env, "rest"), self.io)

    def exec_speak(self, node, env):
        stage = self.stage(node.line)
        stage.speak(self.text_for(node.value, env), self.io)

    def exec_stamp(self, node, env):
        self.stage(node.line).stamp()

    def exec_reset_timer(self, node, env):
        self.io.reset_timer()

    def exec_monitor(self, node, env):
        self.stage(node.line).monitor(node.show, node.what, node.name)

    def exec_broadcast(self, node, env):
        stage = self.stage(node.line)
        stage.broadcast(self.text_for(node.value, env), node.wait, self.io)

    def exec_when(self, node, env):
        if self.io.stage is None:
            raise EZError("'when' blocks only work in EZ Studio. Start it with:  python studio.py",
                          node.line)
        raise EZError("A 'when' block goes at the very top of a sprite's code, not inside other code.",
                      node.line)

    def exec_stop_script(self, node, env):
        raise StopScript()

    def exec_stop_others(self, node, env):
        self.stage(node.line).stop_other_scripts(self.io)

    def exec_clone(self, node, env):
        stage = self.stage(node.line)
        stage.create_clone(None if node.target is None else self.place(node.target, env))

    def exec_delete_clone(self, node, env):
        self.stage(node.line).delete_clone()

    def exec_pen_param(self, node, env):  # set pen color to 50 / change pen brightness by 10
        stage = self.stage(node.line)
        value = self.evaluate(node.value, env)
        if node.op == "set" and node.param == "color" and isinstance(value, str):
            stage.set_pen_color(value)
            return
        if not is_number(value):
            raise EZError(f"The pen's {node.param} needs a number.", node.line)
        stage.pen_param(node.op, node.param, value)

    def exec_list_delete(self, node, env):  # delete 1 of my_list / delete all of my_list
        items = self.evaluate(node.target, env)
        if not isinstance(items, list):
            raise EZError(f"I can only delete from a list, but that's {type_name(items)}.", node.line)
        if node.index is None:
            items.clear()
        else:
            del items[self.position(items, self.evaluate(node.index, env), node.line)]

    def exec_list_insert(self, node, env):  # insert "apple" at 1 of my_list
        items = self.evaluate(node.target, env)
        if not isinstance(items, list):
            raise EZError(f"I can only insert into a list, but that's {type_name(items)}.", node.line)
        value = self.evaluate(node.value, env)
        index = self.evaluate(node.index, env)
        if is_number(index) and int(index) == len(items) + 1:
            items.append(value)  # right after the last item
        else:
            items.insert(self.position(items, index, node.line), value)

    def exec_move(self, node, env):
        stage = self.stage(node.line)
        stage.move(self.number_for(node.amount, env, "move"), node.way)

    def exec_turn(self, node, env):
        stage = self.stage(node.line)
        degrees = self.number_for(node.amount, env, "turn")
        stage.turn(degrees if node.way == "right" else -degrees)

    def exec_point(self, node, env):
        stage = self.stage(node.line)
        stage.point(self.number_for(node.direction, env, "point in direction"))

    def exec_goto(self, node, env):
        stage = self.stage(node.line)
        stage.go_to(self.number_for(node.x, env, "go to"), self.number_for(node.y, env, "go to"))

    def exec_glide(self, node, env):
        stage = self.stage(node.line)
        x = self.number_for(node.x, env, "glide")
        y = self.number_for(node.y, env, "glide")
        stage.glide(x, y, self.number_for(node.seconds, env, "glide"), self.io)

    def exec_bounce(self, node, env):
        self.stage(node.line).bounce()

    def needs_quotes(self, node, env, example):
        """pen color white  ->  explain that colors and costumes go in quotes."""
        if node.kind == "name" and env.find(node.name) is None and node.name not in STAGE_VALUES:
            raise EZError(f"Put {node.name} in quotes, like: {example.format(node.name)}", node.line)

    def exec_pen(self, node, env):
        stage = self.stage(node.line)
        if node.action in ("down", "up"):
            stage.set_pen(node.action == "down")
        elif node.action == "color":
            self.needs_quotes(node.value, env, 'pen color "{}"')
            value = self.evaluate(node.value, env)
            stage.set_pen_color(value if is_number(value) else to_text(value))
        else:
            stage.set_pen_size(self.number_for(node.value, env, "pen size"))

    def exec_visible(self, node, env):
        self.stage(node.line).set_visible(node.visible)

    def exec_costume(self, node, env):  # costume "🐱" / costume 2
        stage = self.stage(node.line)
        self.needs_quotes(node.value, env, 'costume "{}"')
        value = self.evaluate(node.value, env)
        if is_number(value):
            stage.set_costume_number(value)
        else:
            stage.set_costume(None if value in (None, "", "turtle") else to_text(value))

    def exec_assign(self, node, env):
        target, op = node.target, node.op
        if op == "=":
            value = self.evaluate(node.value, env)
        else:
            if (target.kind == "name" and env.find(target.name) is None
                    and not (target.name in SETTABLE_VALUES and self.io.stage is not None)):
                raise EZError(f"'{target.name}' doesn't have a value yet, so I can't do "
                              f"'{op}' to it. Give it a starting value first, like: "
                              f"{target.name} = 0", node.line)
            current = self.evaluate(target, env)
            value = self.binary(op[0], current, self.evaluate(node.value, env), node.line)
        self.store(target, value, env, node.line)

    def store(self, target, value, env, line):
        if target.kind == "name":
            self.set_var(target.name, value, env, line)
        elif target.kind == "index":
            container = self.evaluate(target.target, env)
            index = self.evaluate(target.index, env)
            if isinstance(container, list):
                container[self.position(container, index, line)] = value
            elif isinstance(container, str):
                raise EZError("You can't change part of a text directly. "
                              "Make a new text instead.", line)
            else:
                raise EZError(f"I can only use [ ] on a list or text, "
                              f"but that's {type_name(container)}.", line)
        else:
            raise EZError("I can only change a variable here.", line)

    def exec_expr(self, node, env):
        value = self.evaluate(node.expr, env)
        # A function name on its own line runs it:  greet  is the same as  greet()
        if node.expr.kind == "name" and isinstance(value, (Function, Builtin)):
            return self.call(value, [], node.line)
        return value

    # ---- working out values ----

    def evaluate(self, node, env):
        return self.eval_table[node.kind](node, env)

    def eval_num(self, node, env):
        return node.value

    def eval_str(self, node, env):
        return node.value

    def eval_interp(self, node, env):
        return "".join(p if isinstance(p, str) else to_text(self.evaluate(p, env))
                       for p in node.parts)

    def eval_name(self, node, env):
        return self.get_var(node.name, env, node.line)

    def eval_list(self, node, env):
        return [self.evaluate(item, env) for item in node.items]

    def eval_index(self, node, env):
        container = self.evaluate(node.target, env)
        index = self.evaluate(node.index, env)
        if isinstance(container, (list, str)):
            return container[self.position(container, index, node.line)]
        raise EZError(f"I can only use [ ] on a list or text, "
                      f"but that's {type_name(container)}.", node.line)

    def position(self, container, index, line):
        """EZ counts from 1: my_list[1] is the first item, my_list[-1] the last."""
        if not is_number(index) or index != int(index):
            raise EZError("The position inside [ ] must be a whole number, like my_list[1]", line)
        index = int(index)
        size = len(container)
        thing = "item" if isinstance(container, list) else "letter"
        if index == 0:
            raise EZError(f"Positions start at 1 in EZ, so the first {thing} is [1].", line)
        pos = index - 1 if index > 0 else size + index
        if not 0 <= pos < size:
            kind = "list" if isinstance(container, list) else "text"
            raise EZError(f"There's no {thing} number {index} - the {kind} only has "
                          f"{size} {thing}{'' if size == 1 else 's'}.", line)
        return pos

    def eval_call(self, node, env):
        if node.func.kind == "name" and env.find(node.func.name) is None:
            raise EZError(self.unknown_name(node.func.name, env, calling=True), node.line)
        func = self.evaluate(node.func, env)
        if not isinstance(func, (Function, Builtin)):
            name = f"'{node.func.name}'" if node.func.kind == "name" else "That"
            raise EZError(f"{name} is {type_name(func)}, not a function, "
                          f"so it can't be used with ( ).", node.line)
        args = [self.evaluate(a, env) for a in node.args]
        return self.call(func, args, node.line)

    def call(self, func, args, line):
        if isinstance(func, Builtin):
            if len(args) < func.min_args or (func.max_args is not None
                                              and len(args) > func.max_args):
                raise EZError(f"Use {func.name} like this: {func.usage}", line)
            try:
                return func.fn(*args)
            except EZError as e:
                if e.line is None:
                    e.line = line
                raise
        need = len(func.params)
        if len(args) != need:
            raise EZError(f"'{func.name}' needs {need} value{'' if need == 1 else 's'} but got "
                          f"{len(args)}. Use it like: {func.name}({', '.join(func.params)})", line)
        if self.depth >= MAX_DEPTH:
            raise EZError(f"'{func.name}' kept calling itself over and over "
                          f"({MAX_DEPTH} times deep). Does it have a way to stop?", line)
        local = Env(func.closure)
        for param, arg in zip(func.params, args):
            local.vars[param] = arg
        self.depth += 1
        if func.fast:
            self.io.fast += 1
        try:
            self.run_block(func.body, local)
        except ReturnValue as r:
            return r.value
        except StopLoop as s:
            raise EZError("'stop' only works inside a loop (forever, repeat, while, for).", s.line)
        except SkipLoop as s:
            raise EZError("'skip' only works inside a loop (forever, repeat, while, for).", s.line)
        finally:
            self.depth -= 1
            if func.fast:
                self.io.fast -= 1
        return None

    def eval_not(self, node, env):
        return not truthy(self.evaluate(node.operand, env))

    def eval_neg(self, node, env):
        value = self.number_for(node.operand, env, "A minus sign")
        return normalize(-value)

    def eval_ask(self, node, env):
        prompt = "" if node.prompt is None else to_text(self.evaluate(node.prompt, env))
        return auto_number(self.io.ask(prompt))

    def eval_random(self, node, env):
        low = self.number_for(node.low, env, "random")
        high = self.number_for(node.high, env, "random")
        if low > high:
            low, high = high, low
        if isinstance(low, int) and isinstance(high, int):
            return random.randint(low, high)
        return random.uniform(low, high)

    def eval_random_pick(self, node, env):
        items = self.evaluate(node.items, env)
        if not isinstance(items, (list, str)) or len(items) == 0:
            raise EZError("'random from' needs a list (or text) with something in it.", node.line)
        return random.choice(items)

    def eval_binary(self, node, env):
        if node.op == "and":
            return truthy(self.evaluate(node.left, env)) and truthy(self.evaluate(node.right, env))
        if node.op == "or":
            return truthy(self.evaluate(node.left, env)) or truthy(self.evaluate(node.right, env))
        return self.binary(node.op, self.evaluate(node.left, env),
                           self.evaluate(node.right, env), node.line)

    def binary(self, op, a, b, line):
        if op == "+":
            if is_number(a) and is_number(b):
                return normalize(a + b)
            if isinstance(a, str) or isinstance(b, str):
                return to_text(a) + to_text(b)  # "Score: " + 5  ->  "Score: 5"
            if isinstance(a, list) and isinstance(b, list):
                return a + b
            raise self.cant(op, a, b, line)
        if op in ("-", "*", "/", "%", "^"):
            if op == "*":  # "ha" * 3  ->  "hahaha"
                if isinstance(a, (str, list)) and is_number(b):
                    return a * int(b)
                if is_number(a) and isinstance(b, (str, list)):
                    return b * int(a)
            if not (is_number(a) and is_number(b)):
                raise self.cant(op, a, b, line)
            if op in ("/", "%") and b == 0:
                raise EZError("You can't divide by zero.", line)
            try:
                if op == "-":
                    result = a - b
                elif op == "*":
                    result = a * b
                elif op == "/":
                    result = a / b
                elif op == "%":
                    result = a % b
                else:
                    if abs(b) > 10000 and abs(a) > 1:
                        raise OverflowError
                    result = a ** b
            except OverflowError:
                raise EZError("That number is too big for me!", line)
            if isinstance(result, complex):
                raise EZError("That math doesn't have a real-number answer.", line)
            return normalize(result)
        if op == "==":
            return values_equal(a, b)
        if op == "!=":
            return not values_equal(a, b)
        if op in ("<", ">", "<=", ">="):
            if not ((is_number(a) and is_number(b)) or (isinstance(a, str) and isinstance(b, str))):
                raise EZError(f"I can't compare {type_name(a)} with {type_name(b)} "
                              f"using '{op}'.", line)
            if op == "<":
                return a < b
            if op == ">":
                return a > b
            if op == "<=":
                return a <= b
            return a >= b
        if op == "contains":
            if isinstance(a, str):
                return to_text(b) in a
            if isinstance(a, list):
                return any(values_equal(item, b) for item in a)
            raise EZError(f"'contains' works on lists and text, not {type_name(a)}.", line)
        raise EZError(f"Unknown operation '{op}'.", line)

    def cant(self, op, a, b, line):
        return EZError(f"I can't use '{op}' with {type_name(a)} and {type_name(b)}.", line)


# ======================================================================
#  Running programs
# ======================================================================

def report_error(err, lines):
    sys.stdout.flush()
    out = sys.stderr
    print(file=out)
    if err.line is not None and lines and 1 <= err.line <= len(lines):
        print(f"Oops! Problem on line {err.line}:", file=out)
        print(f"    {lines[err.line - 1].strip()}", file=out)
        print(f"  {err.message}", file=out)
    else:
        print(f"Oops! {err.message}", file=out)


def run_file(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            source = f.read()
    except FileNotFoundError:
        print(f"I can't find a file called '{path}'.", file=sys.stderr)
        return 1
    lines = source.splitlines()
    interp = Interpreter()
    try:
        program = Parser(tokenize(source)).parse_program()
        interp.run_block(program, interp.globals)
    except (QuitProgram, StopLoop, ReturnValue, StopScript):
        pass  # quit, or stop/return outside of anything, ends the program
    except SkipLoop as s:
        report_error(EZError("'skip' only works inside a loop.", s.line), lines)
        return 1
    except EZError as e:
        report_error(e, lines)
        return 1
    except RecursionError:
        report_error(EZError("That went too deep - is a function calling itself forever?"), lines)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
        return 130
    return 0


def brace_balance(text):
    """How many { are still open (ignoring ones inside text and comments)."""
    balance, i, n = 0, 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] not in (c, "\n"):
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        if c == "#" or text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        if c == "{":
            balance += 1
        elif c == "}":
            balance -= 1
        i += 1
    return balance


def repl():
    print(f"EZ {VERSION} - type some code and press Enter. Type quit to leave.")
    interp = Interpreter()
    while True:
        try:
            code = input("ez> ")
            while brace_balance(code) > 0:
                code += "\n" + input("... ")
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not code.strip():
            continue
        try:
            program = Parser(tokenize(code), interactive=True).parse_program()
            for stmt in program:
                result = interp.execute(stmt, interp.globals)
                if stmt.kind == "expr" and result is not None:
                    print(to_text(result, quoted=True))
        except QuitProgram:
            return 0
        except (StopLoop, SkipLoop, ReturnValue):
            pass
        except EZError as e:
            sys.stdout.flush()
            print(f"Oops! {e.message}")
        except RecursionError:
            print("Oops! That went too deep - is a function calling itself forever?")
        except KeyboardInterrupt:
            print("\nStopped.")


USAGE = """EZ - a coding language that says what it does

  python ez.py my_program.ez    run a program
  python ez.py                  type code and watch it run right away
"""


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 20000))
    if len(argv) > 1:
        if argv[1] in ("-h", "--help", "help"):
            print(USAGE)
            return 0
        if argv[1] in ("-v", "--version"):
            print(f"EZ {VERSION}")
            return 0
        return run_file(argv[1])
    return repl()


if __name__ == "__main__":
    sys.exit(main(sys.argv))

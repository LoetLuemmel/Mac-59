#!/usr/bin/env python3
"""mkaete.py - writes Scripting.r: Mac-59's 'aete' 0, its Apple Event vocabulary.

    python3 mkaete.py            # -> Scripting.r, checked with AppleBridge's host/aete.py if APPLEBRIDGE_HOST names it
    Rez -a -ov Scripting.r -o "Project Resources.rsrc"     (on the Mac, in the project folder; then build)

Visual Architect's template 'aete' named four standard suites without events of their own - Required, Core,
Miscellaneous, Text. A suite listed that way means "all of it": the scripting component takes its terms from
AppleScript's 'aeut' (Inside Macintosh: Interapplication Communication, ch. 8), and TCL 2.0 handles them
(windows, documents, get/set/count). They stay. New is the Mac-59 suite: two events that type on the
calculator and its state as properties of the application, handled in CApp.cp (DoAppleEvent,
DoPropertyGetDataEvent). The resource is written as hex, not with Rez's 'aete' template, so the bytes are the
ones this script built and checked, not a reading of the template's flag fields.
"""
import os
import struct
import sys

OPTIONAL, LIST, ENUM = 0x8000, 0x4000, 0x2000      # parameter / reply flags
WRITABLE = 0x1000                                  # property flags

SUITE = "M59 "
EVENTS = [
    # name, description, class, id, (reply type, desc, flags), (direct type, desc, flags), named params
    ("enter", "Types on the calculator as Edit > Paste does: numbers the TI-59 way (\"-3,5E-2\"), "
              "every other character one key (\"2+3*4=\"). Only queues the keys: wait until busy is false "
              "and pending keys is 0, then read the display.",
     SUITE, "entr", ("null", "", OPTIONAL), ("TEXT", "the keys as text", 0), []),
    ("press", "Presses keys by their TI key code, row * 10 + column as in the manual and every program "
              "listing: 21 = 2nd, 42 = STO, 91 = R/S. Codes outside rows 1-9, columns 1-5 are refused "
              "(-1703) before any key is pressed.",
     SUITE, "pres", ("null", "", OPTIONAL), ("long", "a key code or a list of key codes", LIST), []),
]
APP_PROPERTIES = [
    # name, code, type, description, flags
    ("display", "M59d", "TEXT", "what the display shows, decimal comma included", 0),
    ("pending keys", "M59q", "long", "keys queued or still held down", 0),
    ("busy", "M59b", "bool", "the TI-59 is not waiting for a key: a program runs or a listing prints", 0),
    ("full speed", "M59f", "bool", "run as fast as the Mac can instead of at 455 kHz", WRITABLE),
    ("printer connected", "M59p", "bool", "the PC-100C printer is connected", WRITABLE),
    ("paper", "M59t", "TEXT", "the printer strip", 0),
]
# Visual Architect's four suites, word for word (dev2019, Mac-59 1.1's 'aete' 0).
STANDARD = [
    ("Required Suite", "Same as supported by TCL 1.1", "reqd"),
    ("Core Suite", "Applications, documents, windows and basic events", "core"),
    ("Miscellaneous Suite", "Grab bag of events like Cut, Paste", "misc"),
    ("Text Suite", "Words, paragraphs, lines, etc.", "TEXT"),
]


class W:
    def __init__(self):
        self.b = bytearray()

    def even(self):
        if len(self.b) % 2:
            self.b.append(0)

    def u16(self, v):
        self.even()
        self.b += struct.pack(">H", v)

    def code(self, s):
        self.even()
        b = s.encode("mac_roman")
        assert len(b) == 4, s
        self.b += b

    def pstr(self, s):
        b = s.encode("mac_roman")
        assert len(b) < 256, s
        self.b += bytes([len(b)]) + b


def build():
    w = W()
    w.b += b"\x01\x00"                       # version 1.0
    w.u16(0); w.u16(0)                       # language English, script Roman
    w.u16(len(STANDARD) + 1)
    for name, desc, code in STANDARD:        # the whole suite: no events, classes, ... of its own
        w.pstr(name); w.pstr(desc); w.code(code); w.u16(1); w.u16(1)
        for _ in range(4):
            w.u16(0)
    w.pstr("Mac-59 Suite"); w.pstr("The TI-59 calculator: type on it and read it")
    w.code(SUITE); w.u16(1); w.u16(1)
    w.u16(len(EVENTS))
    for name, desc, cls, eid, reply, direct, named in EVENTS:
        w.pstr(name); w.pstr(desc); w.code(cls); w.code(eid)
        w.code(reply[0]); w.pstr(reply[1]); w.u16(reply[2])
        w.code(direct[0]); w.pstr(direct[1]); w.u16(direct[2])
        w.u16(len(named))
        for pn, kw, pt, pd, pf in named:
            w.pstr(pn); w.code(kw); w.code(pt); w.pstr(pd); w.u16(pf)
    w.u16(1)                                 # classes: the application, extended
    w.pstr("application"); w.code("capp"); w.pstr("Mac-59 itself; the calculator's state")
    w.u16(len(APP_PROPERTIES))
    for pn, pc, pt, pd, pf in APP_PROPERTIES:
        w.pstr(pn); w.code(pc); w.code(pt); w.pstr(pd); w.u16(pf)
    w.u16(0)                                 # elements
    w.u16(0); w.u16(0)                       # comparisons, enumerations
    w.even()
    return bytes(w.b)


def check(buf):
    """Read the bytes back with AppleBridge's parser: set APPLEBRIDGE_HOST to its host/ folder."""
    host = os.environ.get("APPLEBRIDGE_HOST")
    if not host:
        print("(APPLEBRIDGE_HOST not set: not checked)")
        return
    sys.path.insert(0, host)
    try:
        import aete
    except ImportError:
        print("(AppleBridge's host/aete.py not found: not checked)")
        return
    m = aete.model(buf)
    assert m and m["complete"], "the aete does not read back"
    s = {x["code"]: x for x in m["suites"]}
    assert [e["name"] for e in s[SUITE]["events"]] == [e[0] for e in EVENTS]
    props = s[SUITE]["classes"][0]["properties"]
    assert [p["code"] for p in props] == [p[1] for p in APP_PROPERTIES]
    assert [p["writable"] for p in props] == [bool(p[4] & WRITABLE) for p in APP_PROPERTIES]
    print("checked:", ", ".join(f"{x['code']} {len(x['events'])} ev" for x in m["suites"]))


def rez(buf):
    lines = []
    for i in range(0, len(buf), 16):
        lines.append('\t$"' + buf[i:i + 16].hex().upper() + '"')
    return ("/* Scripting.r - Mac-59's 'aete' 0, written by mkaete.py (edit that, not this).\n"
            "   Rez -a -ov Scripting.r -o \"Project Resources.rsrc\" (replaces the template aete 0) */\n\n"
            "data 'aete' (0, \"Mac-59\") {\n" + "\n".join(lines) + "\n};\n")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    b = build()
    check(b)
    open("Scripting.r", "w", encoding="ascii").write(rez(b))
    print("Scripting.r:", len(b), "bytes")

"""The repeat filter after a reset (1.0.014). Built in, no song files.

With two or more units Duality keeps a controller back when a unit already has that value. After a reset the unit no
longer has it: a song whose volumes, pans, expression or sends equal the last song's (the same song again, a cue
from the same template) used to play at the units' defaults. For each kind of reset, Anima off and on:
  1. a song's settings reach every unit again when they repeat after it, and are still kept back without one
  2. Reset All Controllers (CC121) frees expression, wheel, pedal and bend of its channel, and no other channel
  3. a GS or XG part parameter sets a part's level behind CC7's back: the next CC7 goes out
"""
import os
import sys
import time as _time
import common  # noqa: F401
import mido

CLOCK = [1000.0]
_time.monotonic = lambda: CLOCK[0]
_time.time = lambda: CLOCK[0]
REC = []


class FakeOut:
    def __init__(self, i): self.idx = i; self.name = f"P{i+1}"; self.closed = False
    def send(self, m): REC.append((CLOCK[0] - 1000.0, self.idx, m))
    def close(self): pass
    reset = panic = close


class FakeIn:
    name = "in"; closed = False
    def poll(self): return None
    def iter_pending(self): return iter(())
    def close(self): pass


import duality as D
from rich.console import Console
D.console = Console(file=open(os.devnull, "w"))
D.mido.open_output = lambda n, *a, **k: FakeOut(int(n[1:]) - 1)
D.mido.open_input = lambda *a, **k: FakeIn()
fails = []
SET = {7: 90, 10: 30, 11: 70, 91: 80, 93: 10}
RESETS = {
    "GS Reset": ([0x41, 0x10, 0x42, 0x12, 0x40, 0x00, 0x7F, 0x00, 0x41], "gs8850"),
    "GS mode set": ([0x41, 0x10, 0x42, 0x12, 0x00, 0x00, 0x7F, 0x00, 0x01], "gs8850"),
    "GM System On": ([0x7E, 0x7F, 0x09, 0x01], "gs8850"),
    "GM2 System On": ([0x7E, 0x7F, 0x09, 0x03], "gm2"),
    "XG System On": ([0x43, 0x10, 0x4C, 0x00, 0x00, 0x7E, 0x00], "xg"),
    "XG all parameters": ([0x43, 0x10, 0x4C, 0x00, 0x00, 0x7F, 0x00], "xg"),
    "MT-32 reset": ([0x41, 0x10, 0x16, 0x12, 0x7F, 0x00, 0x00, 0x01, 0x00, 0x00], "mt32"),
}


def check(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        fails.append(what)


def router(tag="gs8850", anima=False):
    REC.clear(); CLOCK[0] = 1000.0
    return D.Duality("in", ["P1", "P2"], show_status=False, out_formats=[frozenset({tag})] * 2, poly_limits=[64],
                     anima=anima, anima_seed=1 if anima else None)


def wait(d, sec):
    end = CLOCK[0] + sec
    while CLOCK[0] < end:
        d._service(); CLOCK[0] += 0.01


def cc(d, c, v, ch=0): d.process(mido.Message("control_change", channel=ch, control=c, value=v))


def song(d, reset):
    if reset:
        d.process(mido.Message("sysex", data=reset)); wait(d, 0.1)
    for c, v in SET.items():
        cc(d, c, v)
    d.process(mido.Message("pitchwheel", channel=0, pitch=-2000))
    d.process(mido.Message("note_on", channel=0, note=60, velocity=90)); wait(d, 0.2)
    d.process(mido.Message("note_off", channel=0, note=60)); wait(d, 0.5)


def got(unit, t0):
    out = {m.control: m.value for t, i, m in REC if i == unit and t >= t0 and m.type == "control_change" and m.channel == 0}
    if any(m.type == "pitchwheel" and m.pitch == -2000 for t, i, m in REC if i == unit and t >= t0):
        out["bend"] = -2000
    return out


print("1. the same settings after a reset")
for name, (data, tag) in RESETS.items():
    for anima in (False, True):
        d = router(tag, anima)
        song(d, data)
        t0 = CLOCK[0] - 1000
        song(d, data)
        want = dict(SET, bend=-2000)
        ok = all(all(got(u, t0).get(k) is not None for k in want) for u in (0, 1))
        check(ok, f"{name}, Anima {'on' if anima else 'off'}: both units get them again")
d = router()
song(d, RESETS["GS Reset"][0])
t0 = CLOCK[0] - 1000
song(d, None)
check(not set(got(0, t0)) & set(SET) and not set(got(1, t0)) & set(SET), "without a reset the repeats are kept back")

print("2. Reset All Controllers")
d = router()
for ch in (0, 1):
    cc(d, 11, 70, ch); cc(d, 7, 90, ch)
cc(d, 121, 0, 0)
REC.clear()
for ch in (0, 1):
    cc(d, 11, 70, ch)
check([(i, m.channel, m.control, m.value) for _t, i, m in REC] == [(0, 0, 11, 70), (1, 0, 11, 70)],
      "its channel's expression goes out again, the other channel's is still a repeat")

print("3. a part's own level")
for name, data, tag in (("GS", [0x41, 0x10, 0x42, 0x12, 0x40, 0x11, 0x19, 0x20, 0x76], "gs8850"),
                        ("XG", [0x43, 0x10, 0x4C, 0x08, 0x00, 0x0B, 0x20], "xg")):
    d = router(tag)
    cc(d, 7, 90); cc(d, 7, 90, 1)
    d.process(mido.Message("sysex", data=data))
    REC.clear()
    cc(d, 7, 90); cc(d, 7, 90, 1)
    check([(i, m.channel) for _t, i, m in REC] == [(0, 0), (1, 0)], f"{name}: CC7 after it goes out, on that part only")

print(f"\n{'PASS' if not fails else 'FAIL: ' + '; '.join(fails)}")
sys.exit(1 if fails else 0)

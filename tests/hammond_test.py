"""The Hammond GM-1000 output (1.0.013): --outs tags hammond / gm1000. Built in, no song files.

What the unit gets is checked against its manual all through (rules()): SysEx under its own ID with a right
checksum, 40 ms apart; nothing within 50 ms after a reset; no wheel, clock or foreign SysEx; sustain 0 or 127.
  1. start-up: a reset, then the Leslie (macro slow, level 127, speed 3)
  2. routing without Anima: GM 17-19 play there and nothing else does; a drum part, an XG effect bank or an MT-32
     program of the same number does not count; the file's tones, 8 = detuned
  3. what is translated: chorus send, half pedal, key shift, master volume, part level, reverb type
  4. the wheel is the lever: 3 to 37 in about 1.4 s, back in about 2 s; without Anima nothing else moves it
  5. voices: a rock organ takes two of the 32
  6. two resets in a row are one, and what follows them waits in order
  7. Anima live: drawbars from the band's pool, the same again with the same seed; a held chord spins the Leslie up;
     the GS unit spends no insert on the organ and doubles nothing
  8. the player: a line, a rest, long chords: the drawbars change in the rest; the long chord flips the lever early
  9. a multi-port song: the unit joins the port with the organ and comes back; "duality: hammond" asks for it
 10. a song in the unit's own SysEx plays there whole, its settings untranslated, until the next reset
 11. gm1000: shares the other parts, with the tones and kits it has; the Leslie starts with the first organ part
 12. alone, a keyboard that sends no program plays the organ; offline, the organ plays on the other unit
"""
import os
import sys
import tempfile
import time as _time
import common  # noqa: F401
import mido

CLOCK = [1000.0]
_time.monotonic = lambda: CLOCK[0]
_time.time = lambda: CLOCK[0]
REC = []
DEAD = set()


class FakeOut:
    def __init__(self, i): self.idx = i; self.name = f"P{i+1}"; self.closed = False

    def send(self, m):
        if self.idx in DEAD:
            raise OSError("unplugged")
        REC.append((CLOCK[0] - 1000.0, self.idx, m))

    def close(self): pass
    reset = panic = close


class FakeIn:
    name = "in"; closed = False
    def poll(self): return None
    def iter_pending(self): return iter(())
    def close(self): pass


import duality as D
import tables_hammond as H
from rich.console import Console
D.console = Console(file=open(os.devnull, "w"))


def open_out(name, *a, **k):
    if int(name[1:]) - 1 in DEAD:
        raise OSError("unplugged")
    return FakeOut(int(name[1:]) - 1)


D.mido.open_output = open_out
D.mido.open_input = lambda *a, **k: FakeIn()
fails = []
GS = frozenset({"gs8850", "gm2"})


def check(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what)
    if not ok:
        fails.append(what)


def router(tags=("hammond",), units=1, live=True, **kw):
    """Duality with `units` SC-8850s and then the tagged outs."""
    REC.clear(); DEAD.clear(); CLOCK[0] = 1000.0
    fmts = [GS] * units + [D.parse_out_spec("X:" + t)[1] for t in tags]
    return D.Duality("in" if live else None, [f"P{i+1}" for i in range(len(fmts))], show_status=False,
                     out_formats=fmts, poly_limits=[64], **kw)


def wait(d, sec):
    end = CLOCK[0] + sec
    while CLOCK[0] < end - 1e-9:
        d._service()
        CLOCK[0] = min(end, CLOCK[0] + 0.005)
    d._service()


def pc(d, ch, prog, bank=None):
    if bank is not None:
        d.process(mido.Message("control_change", channel=ch, control=0, value=bank))
        d.process(mido.Message("control_change", channel=ch, control=32, value=0))
    d.process(mido.Message("program_change", channel=ch, program=prog))


def cc(d, ch, control, value): d.process(mido.Message("control_change", channel=ch, control=control, value=value))
def on(d, ch, *keys, vel=90):
    for k in keys: d.process(mido.Message("note_on", channel=ch, note=k, velocity=vel))
def off(d, ch, *keys):
    for k in keys: d.process(mido.Message("note_off", channel=ch, note=k))
def play(d, ch, keys, sec): on(d, ch, *keys); wait(d, sec); off(d, ch, *keys)
def syx(d, *data): d.process(mido.Message("sysex", data=list(data)))
def gs(d, *body): syx(d, 0x41, 0x10, 0x42, 0x12, *body, (128 - sum(body) % 128) % 128)
def gs_reset(d): gs(d, 0x40, 0x00, 0x7F, 0x00)
def got(unit, t0=0.0): return [(t, m) for t, i, m in REC if i == unit and t >= t0]
def notes(unit, t0=0.0): return [(m.channel, m.note) for t, m in got(unit, t0) if m.type == "note_on" and m.velocity]


def params(unit, t0=0.0):
    """The unit's own SysEx: [(t, address, value)]."""
    return [(t, tuple(m.data[5:7]), m.data[7]) for t, m in got(unit, t0)
            if m.type == "sysex" and m.data[0] == 0x55]


def tones(unit, t0=0.0):
    """[(t, channel, (program, variation))] as sent: CC0, CC32 0, program."""
    out, bank = [], {}
    for t, m in got(unit, t0):
        if m.type == "control_change" and m.control in (0, 32):
            bank.setdefault(m.channel, {})[m.control] = m.value
        elif m.type == "program_change":
            b = bank.pop(m.channel, {})
            out.append((t, m.channel, (m.program, b.get(0) if b.get(32) == 0 else None)))
    return out


def rules(unit, what):
    """The manual's rules, over everything the unit was sent."""
    bad, last, reset = [], None, None
    for t, m in got(unit):
        if m.type == "sysex":
            if m.data[0] != 0x55 or tuple(m.data[1:5]) != (0x10, 0x42, 0x12, 0x40) or sum(m.data[4:]) % 128:
                bad.append(f"foreign or broken SysEx at {t:.2f}")
            if last is not None and t - last < 0.040:
                bad.append(f"SysEx {1000 * (t - last):.0f} ms after another at {t:.2f}")
            last = t
            if tuple(m.data[5:7]) == (0x00, 0x7F):
                reset = t
        elif reset is not None and t - reset < 0.050:
            bad.append(f"{m.type} {1000 * (t - reset):.0f} ms after a reset at {t:.2f}")
        if m.type == "clock":
            bad.append("clock")
        if m.type == "control_change" and m.control == 64 and m.value not in (0, 127):
            bad.append(f"sustain {m.value}")
    check(not bad, f"{what}: the unit's rules hold {bad[:3] or ''}")


# ---------------------------------------------------------------------------------------------------
print("1. start-up")
d = router()
wait(d, 0.6)
check([(a, v) for _t, a, v in params(1)] == [((0, 0x7F), 0), ((1, 0x38), 2), ((1, 0x3A), 127), ((1, 0x3D), 3)],
      "reset, Leslie slow, level 127, speed 3")
check(d.poly_limits == [64, 32], "the unit counts 32 voices beside --poly 64")
rules(1, "start-up")

print("2. routing without Anima")
d = router()
wait(d, 0.5)
gs_reset(d); wait(d, 0.2)
for ch, p in ((0, 16), (1, 0), (2, 48), (3, 18), (9, 0)):
    pc(d, ch, p, 0)
wait(d, 0.3)
t0 = CLOCK[0] - 1000
for ch, k in ((0, 60), (1, 64), (2, 67), (3, 48), (9, 38)):
    on(d, ch, k)
wait(d, 0.2)
for ch, k in ((0, 60), (1, 64), (2, 67), (3, 48), (9, 38)):
    off(d, ch, k)
check(sorted(notes(1, t0)) == [(0, 60), (3, 48)], "the organs play on the Hammond")
check(sorted(notes(0, t0)) == [(1, 64), (2, 67), (9, 38)], "everything else on the SC-8850")
offs = [m for t, m in got(1, t0) if m.type == "note_off" or m.type == "note_on" and not m.velocity]
check(len(offs) == 2, "their note-offs too")
check([x[1:] for x in tones(1, 0.4)] == [(0, (16, 0)), (3, (18, 0))], "with the tones the file names")
pc(d, 0, 16, 8); wait(d, 0.1); play(d, 0, (60,), 0.1)
check(tones(1)[-1][2] == (16, 8), "GS variation 8 is the unit's detuned organ")
pc(d, 0, 16, 32); wait(d, 0.1); play(d, 0, (60,), 0.1)
check(tones(1)[-1][2] == (16, 0), "another GS variation is not taken for a drawbar setting")
t0 = CLOCK[0] - 1000
gs(d, 0x40, 0x14, 0x15, 0x01)          # part 4 becomes a drum part
pc(d, 3, 16, 0); play(d, 3, (48,), 0.1)
check(notes(1, t0) == [] and notes(0, t0) == [(3, 48)], "a GS drum part with program 17 is no organ")
syx(d, 0x43, 0x10, 0x4C, 0x00, 0x00, 0x7E, 0x00); wait(d, 0.2)
t0 = CLOCK[0] - 1000
pc(d, 4, 16, 64); play(d, 4, (50,), 0.1)
pc(d, 5, 16, 0); play(d, 5, (52,), 0.1)
check(notes(1, t0) == [(5, 52)], "XG: an effect bank is no organ, bank 0 is")
syx(d, 0x41, 0x10, 0x16, 0x12, 0x7F, 0x00, 0x00, 0x01, 0x00, 0x00); wait(d, 0.2)
t0 = CLOCK[0] - 1000
pc(d, 1, 16); play(d, 1, (50,), 0.1)
check(notes(1, t0) == [], "MT-32: program 17 is not an organ")
rules(1, "routing")

print("3. what is translated")
d = router()
wait(d, 0.5); gs_reset(d); wait(d, 0.2)
pc(d, 0, 16, 0); cc(d, 0, 93, 20); cc(d, 0, 7, 90); cc(d, 0, 11, 100); cc(d, 0, 91, 50); cc(d, 0, 1, 30)
cc(d, 0, 16, 99); cc(d, 0, 64, 40)
d.process(mido.Message("clock"))
wait(d, 0.2); play(d, 0, (60,), 0.1)
cc(d, 0, 64, 64); cc(d, 0, 64, 0)
ctl = [(m.control, m.value) for t, m in got(1) if m.type == "control_change" and m.channel == 0]
check([v for c, v in ctl if c == 93] == [127], "the organ's Leslie send is open whatever the file's chorus")
check([v for c, v in ctl if c == 64] == [0, 127, 0], "a half pedal is up, not down")
check({(7, 90), (11, 100), (91, 50)} <= set(ctl), "volume, expression and reverb pass")
check(not [c for c, _v in ctl if c in (1, 16)], "the wheel and Anima's CC16 do not")
gs(d, 0x40, 0x11, 0x16, 0x34)          # part 1 an octave down
wait(d, 0.01)
t0 = CLOCK[0] - 1000
on(d, 0, 60); gs(d, 0x40, 0x11, 0x16, 0x40); off(d, 0, 60); play(d, 0, (62,), 0.1)
seq = [(m.type, m.note) for t, m in got(1, t0) if m.type.startswith("note")]
check(seq == [("note_on", 48), ("note_off", 48), ("note_on", 62), ("note_off", 62)], "a GS key shift transposes, and lets go")
gs(d, 0x40, 0x00, 0x04, 100); gs(d, 0x40, 0x01, 0x30, 7); gs(d, 0x40, 0x11, 0x19, 77)
syx(d, 0x7F, 0x7F, 0x04, 0x01, 0x00, 0x50)
wait(d, 0.3)
check([(a, v) for t, a, v in params(1, t0)] == [((0, 4), 0x50), ((1, 0x30), 6)],
      "master volume (the newest) and the reverb type reach it in its own SysEx")
check(any(m.type == "control_change" and (m.control, m.value) == (7, 77) for t, m in got(1, t0)), "a part level as volume")
rules(1, "translated")

print("4. the lever")
d = router()
wait(d, 0.5); pc(d, 0, 16); play(d, 0, (48, 55, 60), 3.0)
check(all(v == 3 for t, a, v in params(1) if a == (1, 0x3D)), "no Anima, no wheel: it stays slow")
t0 = CLOCK[0] - 1000
cc(d, 0, 1, 127); wait(d, 2.5)
up = [(t, v) for t, a, v in params(1, t0) if a == (1, 0x3D)]
check(up[-1][1] == 37 and 1.2 <= up[-1][0] - t0 <= 1.7, f"wheel up: fast in {up[-1][0] - t0:.1f} s")
check(all(b[1] > a[1] and b[1] - a[1] <= 3 for a, b in zip(up, up[1:])), "in small steps")
t0 = CLOCK[0] - 1000
cc(d, 0, 1, 0); wait(d, 3.0)
down = [(t, v) for t, a, v in params(1, t0) if a == (1, 0x3D)]
check(down[-1][1] == 3 and 1.8 <= down[-1][0] - t0 <= 2.3, f"wheel down: slow in {down[-1][0] - t0:.1f} s")
rules(1, "lever")

print("5. voices")
d = router()
wait(d, 0.5); pc(d, 0, 18); wait(d, 0.1)
on(d, 0, *range(40, 56))
check(d.voice_counts[1] == 32 and d.steal_count == 0, "16 rock organ notes fill 32 voices")
on(d, 0, 56)
check(d.voice_counts[1] == 32 and d.steal_count == 1, "the 17th takes one note's place")
off(d, 0, *range(40, 57))
pc(d, 0, 16); wait(d, 0.1); on(d, 0, *range(40, 72))
check(d.voice_counts[1] == 32 and d.steal_count == 1, "32 drawbar notes fit")
off(d, 0, *range(40, 72))
check(d.voice_counts == [0, 0], "and all are counted off")

print("6. resets")
d = router()
wait(d, 0.5); pc(d, 0, 16); play(d, 0, (60,), 0.2)
t0 = CLOCK[0] - 1000
syx(d, 0x7E, 0x7F, 0x09, 0x01); CLOCK[0] += 0.004
gs_reset(d); CLOCK[0] += 0.004
pc(d, 0, 17, 0); cc(d, 0, 7, 80); on(d, 0, 64); wait(d, 0.4); off(d, 0, 64)
resets = [t for t, a, v in params(1, t0) if a == (0, 0x7F)]
check(len(resets) == 1, "GM On and GS Reset are one reset")
after = [(m.type, getattr(m, "control", None)) for t, m in got(1, t0) if m.type != "sysex" and t < t0 + 0.3]
check(after.index(("control_change", 7)) < after.index(("program_change", None)) < after.index(("note_on", None)),
      "volume, drawbars, note: in order, after it")
rules(1, "resets")

print("7. Anima live")


def band(style, seed, held=0.0):
    d = router(anima=True, anima_seed=seed, anima_foley=0.0)
    wait(d, 0.5); gs_reset(d); wait(d, 0.1)
    parts, kit = {"rock": (((1, 30), (2, 33)), 16), "jazz": (((1, 65), (2, 32)), 40),
                  "orchestra": (((1, 48), (2, 60), (3, 68)), 48)}[style]
    for ch, p in parts:
        pc(d, ch, p, 0)
    pc(d, 9, kit); pc(d, 0, 16, 0); wait(d, 0.3)
    for beat in range(12):
        for i, (ch, _p) in enumerate(parts):
            on(d, ch, 40 + 7 * i)
        on(d, 9, 36); on(d, 0, 60 + (beat % 5)); wait(d, 0.24)
        off(d, 0, 60 + (beat % 5)); off(d, 9, 36)
        for i, (ch, _p) in enumerate(parts):
            off(d, ch, 40 + 7 * i)
        wait(d, 0.01)
    wait(d, 7.0)
    if held:
        on(d, 0, 48, 55, 60, 64); wait(d, held); off(d, 0, 48, 55, 60, 64); d.let_go = CLOCK[0] - 1000; wait(d, 2.0)
    return d


for style in ("rock", "jazz", "orchestra"):
    d = band(style, 0x5150)
    unit = d._ham[1]
    pool = {n for role in H.HAMMOND_POOLS[style].values() for n, _w in role}
    check(unit.style == style and unit.name[0] in pool, f"{style}: {H.hammond_label(unit.name[0])} ({unit.why[0][1]})")
rules(1, "Anima")
a, b = band("rock", 0x5150)._ham[1].name[0], band("rock", 0x5150)._ham[1].name[0]
check(a == b, "the same seed, the same drawbars")
picks = {band("rock", s)._ham[1].name[0] for s in range(6)}
check(len(picks) >= 2, f"other seeds, other drawbars ({len(picks)} of 6)")
seed = next(s for s in range(50) if H.hammond_rest("jazz", True, s) == "slow" and H.hammond_rest("jazz", False, s) == "slow")
d = band("jazz", seed, held=2.6)
unit = [(t, v) for t, a, v in params(1) if a == (1, 0x3D)]
check(max(v for t, v in unit) == 37, "a held chord spins the Leslie up")
fall = [t for t, v in unit if t > d.let_go]
check(fall and 0.95 <= fall[0] - d.let_go <= 1.2, "it stays up for a second after the chord, then comes down")
organ_fx = [m for t, i, m in REC if i == 0 and m.type == "sysex" and list(m.data[4:7]) == [0x40, 0x41, 0x22] and m.data[7]]
check(not organ_fx, "the SC-8850 spends no insert on the organ")
check(not [n for n in notes(0) if n[0] == 0], "and doubles none of its notes")
rules(1, "held chord")

print("8. the player")
folder = tempfile.mkdtemp()


def song(tracks, name="song.mid"):
    """tracks: [(port, [(beat, message)], text or None)] at 120 BPM."""
    mf = mido.MidiFile(ticks_per_beat=480)
    for port, evs, text in tracks:
        tr = mido.MidiTrack(); mf.tracks.append(tr)
        tr.append(mido.MetaMessage("midi_port", port=port))
        if text:
            tr.append(mido.MetaMessage("text", text=text))
        at = 0
        for beat, m in sorted(evs, key=lambda e: e[0]):
            tick = int(round(beat * 480)); tr.append(m.copy(time=tick - at)); at = tick
    path = os.path.join(folder, name); mf.save(path)
    return path


def nt(ch, key, at, length): return [(at, mido.Message("note_on", channel=ch, note=key, velocity=90)),
                                     (at + length, mido.Message("note_off", channel=ch, note=key))]
def prog(ch, p, at=0.0): return [(at, mido.Message("program_change", channel=ch, program=p))]
def gsr(at=0.0): return [(at, mido.Message("sysex", data=[0x41, 0x10, 0x42, 0x12, 0x40, 0x00, 0x7F, 0x00, 0x41]))]


def run(path, tags=("hammond",), units=1, seed=0x5150, **kw):
    d = router(tags, units, live=False, anima=True, anima_seed=seed, play=[path], **kw)
    d.player.threaded = False
    n = 0
    while d.player.state != "done" and n < 40000:
        d._service(); CLOCK[0] += 0.005; n += 1
    return d


evs = gsr() + prog(0, 16, 0.4) + prog(1, 30, 0.4) + prog(2, 33, 0.4) + prog(9, 16, 0.4)
for b in range(2, 74):
    evs += nt(1, 45, b, 0.9) + nt(2, 33, b, 0.9) + nt(9, 36, b, 0.2)
for b in range(2, 26):                  # a line, eighths, to beat 26
    evs += nt(0, 60 + b % 7, b, 0.4) + nt(0, 62 + b % 5, b + 0.5, 0.4)
for i in range(7):                      # after a beat's rest: chords of four beats (2 s), the last one of eight (4 s)
    for k in (48, 55, 60, 64):
        evs += nt(0, k + i % 3, 27 + 4 * i, 3.9 if i < 6 else 7.8)
seed = next(s for s in range(99) if H.hammond_rest("rock", True, s) == "slow" and H.hammond_rest("rock", False, s) == "slow"
            and H.hammond_pick("rock", "solo", 16, s, 0) != H.hammond_pick("rock", "pad", 16, s, 0))
d = run(song([(0, evs, None)]), seed=seed)
t1 = 0.5                                # the player's lead-in
beat = lambda b: t1 + b * 0.5           # noqa: E731
regs = [(t, x) for t, ch, x in tones(1)]
check(len(regs) == 2, f"two registrations: {[(round(t, 2), x) for t, x in regs]}")
check(regs[0][1] == H.HAMMOND_TONES[H.hammond_pick("rock", "solo", 16, seed, 0)]
      and regs[1][1] == H.HAMMOND_TONES[H.hammond_pick("rock", "pad", 16, seed, 0)], "a line's, then sustained chords'")
check(beat(25.9) <= regs[1][0] <= beat(27) - 0.05, "changed in the rest between them, ahead of the chord")
rate = [(t, v) for t, a, v in params(1) if a == (1, 0x3D)]
moved = [t for t, v in rate if v > 3]
check(moved and beat(51) + 1.0 <= moved[0] <= beat(51) + 2.2, "the two-second chords leave the Leslie slow, the long last one spins it up")
rules(1, "player")

print("9. a multi-port song")
a = gsr() + prog(0, 48, 0.4) + prog(1, 60, 0.4)
b = prog(0, 17, 0.4) + prog(1, 0, 0.4)
for i in range(2, 20):
    a += nt(0, 60, i, 0.9) + nt(1, 55, i, 0.9)
    b += nt(0, 64 + i % 3, i, 0.4) + nt(1, 72, i, 0.4)
d = run(song([(0, a, None), (1, b, None)]), units=2)
heard = notes(2)
check(len(heard) == 18 and {c for c, _k in heard} == {0}, "port B's organ plays on the Hammond, port B's piano does not")
check(len(notes(0)) + len(notes(1)) >= 54, "the rest on the SC-8850s")
check(d._ham[2].r is d and not d._lanes, "after the song the router has the unit back")
rules(2, "multi-port")
d = run(song([(0, a, None), (1, prog(0, 16, 0.4) + [e for i in range(2, 10) for e in nt(0, 60, i, 0.4)], "duality: hammond")]), units=1)
check(len(notes(1)) == 8, "\"duality: hammond\" asks for it")
check(D.parse_port_request("duality: C gm1000", 0) == (2, ("gm1000",), None)
      and D.out_matches({"gm", "gm1000"}, "hammond") and D.out_matches({"hammond"}, "gm1000")
      and not D.out_matches({"hammond"}, None) and not D.out_matches({"hammond"}, "gm"), "requests match the unit, plain ones never take it")

d = router(units=2, live=False, anima=True, anima_seed=3, play=[song([(0, a, None), (1, b, None)])])
d.player.threaded = False
while CLOCK[0] < 1003.05:
    d._service(); CLOCK[0] += 0.005
t0 = CLOCK[0] - 1000
check(bool(d._lanes) and d._ham[2].r is not d, "while it plays the port's router has it")
d.panic("Ctrl+C")
check(sum(1 for t, m in got(2, t0) if m.type == "control_change" and m.control == 123) == 16, "a panic there silences it")
wait(d, 0.1); d._handle_hotkey("x"); wait(d, 0.5)
check(len([1 for t, a_, v in params(2, t0) if a_ == (0, 0x7F)]) == 1, "X resets it once")
rules(2, "multi-port, panic and X")

print("10. the unit's own songs")
d = router(anima=True, anima_seed=1)
wait(d, 0.5)
t0 = CLOCK[0] - 1000
own = [0x55, 0x10, 0x42, 0x12, 0x40, 0x00, 0x7F, 0x00, 0x41]
syx(d, *own); wait(d, 0.1)
pc(d, 0, 16, 21); cc(d, 0, 1, 64); pc(d, 1, 40, 0); wait(d, 0.1)
for ch in (0, 1, 9):
    play(d, ch, (60,), 0.1)
check(sorted(notes(1, t0)) == [(0, 60), (1, 60), (9, 60)] and not notes(0, t0), "every part plays there, drums too")
check((0, (16, 21)) in [x[1:] for x in tones(1, t0)] and any(m.type == "control_change" and m.control == 1 and m.value == 64
      for t, m in got(1, t0)), "its variations and the wheel untouched")
gs_reset(d); wait(d, 0.3)
t0 = CLOCK[0] - 1000
pc(d, 1, 40, 0); wait(d, 0.2); play(d, 1, (60,), 0.1)
check(not notes(1, t0) and notes(0, t0), "the next song's reset ends that")

print("11. gm1000")
d = router(("gm1000",), units=0)
wait(d, 0.4)
check([a for t, a, v in params(0)] == [(0, 0x7F)], "no Leslie before an organ needs it")
syx(d, 0x7E, 0x7F, 0x09, 0x01); wait(d, 0.2)
pc(d, 0, 4, 8); pc(d, 1, 4, 5); pc(d, 9, 26); cc(d, 0, 93, 30); wait(d, 0.1)
play(d, 0, (60,), 0.1)
check(d._ham[0].voices(0) == 2 and d._ham[0].voices(1) == 1, "a detuned piano takes two voices, a plain one one")
pc(d, 2, 16); wait(d, 0.2); play(d, 2, (60,), 0.1); wait(d, 0.3)
got_tones = {ch: x for t, ch, x in tones(0)}
check(got_tones[0] == (4, 8) and got_tones[1] == (4, 0), "a variation it has, or the capital tone")
check([m.program for t, m in got(0) if m.type == "program_change" and m.channel == 9] == [24], "the nearest drum set")
sends = [(m.channel, m.value) for t, m in got(0) if m.type == "control_change" and m.control == 93]
check(sends == [(0, 30), (0, 0), (2, 127)], "the organ comes: its send opens, the others' close")
check(((1, 0x38), 2) in [(a, v) for t, a, v in params(0)], "and the chorus becomes the Leslie")
rules(0, "gm1000")

d = router(("gm1000",), units=0, anima=True, anima_seed=seed, anima_foley=0.0)      # seed: a slow rest (7.)
wait(d, 0.4); pc(d, 0, 48); pc(d, 2, 16); wait(d, 0.3); play(d, 2, (60, 64, 67), 0.3); wait(d, 0.1)
t0 = CLOCK[0] - 1000
play(d, 0, (48, 55, 60), 3.0)
check(not [v for t, a_, v in params(0, t0) if a_ == (1, 0x3D) and v > 3], "held strings beside it do not work the organ's lever")
t0 = CLOCK[0] - 1000
gs_reset(d); wait(d, 0.3); gs(d, 0x40, 0x1A, 0x15, 0x02); wait(d, 0.1); pc(d, 10, 25); wait(d, 0.1)
check(((0x1A, 0x15), 2) in [(a_, v) for t, a_, v in params(0, t0)]
      and [m.program for t, m in got(0, t0) if m.type == "program_change" and m.channel == 10] == [25],
      "a GS song's second drum part is one here too")
rules(0, "gm1000, a second drum part")

print("12. alone, and offline")
d = router(units=0)
wait(d, 0.5); play(d, 0, (60, 64), 0.2)
check(sorted(notes(0)) == [(0, 60), (0, 64)] and tones(0)[-1][2] == (16, 0), "a keyboard without a program plays the organ")
pc(d, 0, 0); t0 = CLOCK[0] - 1000; play(d, 0, (60,), 0.1)
check(not notes(0, t0) and d.drop_count == 1, "a piano does not")
styles = set()
for seed in range(12):
    d = router(units=0, anima=True, anima_seed=seed)
    wait(d, 0.5); play(d, 0, (60, 64, 67), 0.4)
    styles.add(d._ham[0].style)
check(len(styles) >= 3 and "orchestra" not in styles, f"with Anima an organist alone plays in the seed's style {sorted(styles)}")
d = router()
wait(d, 0.5); pc(d, 0, 16); wait(d, 0.1); play(d, 0, (60,), 0.1)
DEAD.add(1); play(d, 0, (62,), 0.1)
t0 = CLOCK[0] - 1000
play(d, 0, (64,), 0.1)
check(notes(0, t0) == [(0, 64)], "unplugged: the organ plays on the SC-8850")
DEAD.clear(); wait(d, 2.5)
t0 = CLOCK[0] - 1000
play(d, 0, (65,), 0.1)
check(notes(1, t0) == [(0, 65)] and params(1)[-1][1] == (1, 0x3D), "plugged in again: set up and playing")

print(f"\n{'PASS' if not fails else 'FAIL: ' + '; '.join(fails)}")
sys.exit(1 if fails else 0)

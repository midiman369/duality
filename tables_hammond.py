"""Hammond GM-1000 (Hammond Suzuki, 1994) tables for Duality's organ output (--outs tags hammond / gm1000, 1.0.013).

Tones, voices, drawbars, Leslie and SysEx come from the unit's manual (tone list p.40-43, drawbars p.43, Leslie
p.33-34, MIDI p.47-53). The registrations per band style and the Leslie habits are judgement, meant to be tuned by
ear. Programs are 0-based here (GM 17 Drawbar Organ = 16).
"""
import random

HAMMOND_TAGS = frozenset({"hammond", "gm1000"})   # hammond: organs only; gm1000: a GM unit that takes the organs too
HAMMOND_PROGS = frozenset({16, 17, 18})           # Drawbar / Percussive / Rock Organ
GM1000_POLY = 32

# --- SysEx: the GS DT1 layout under Hammond's own ID (F0 55 10 42 12 aa bb cc vv ck F7), one parameter a message ---
HAMMOND_ID = 0x55
HAMMOND_GAP = 0.045          # the manual: more than 40 ms between SysEx packets
HAMMOND_RESET_WAIT = 0.060   # the manual: about 50 ms until a reset is done
HAMMOND_RESET = (0x00, 0x7F, 0x00)       # Full Parameter Reset: bank select and NRPN on (GM System On turns them off)
HAMMOND_MACRO = (0x01, 0x38)             # chorus macro: 2 = Leslie slow, 3 = Leslie fast (it glides there in 5-6 s)
HAMMOND_LEVEL = (0x01, 0x3A)             # chorus level: 127 for the full Leslie, with each part's CC93 at 127
HAMMOND_RATE = (0x01, 0x3D)              # the rotor's speed, 0-37; written straight it changes at once (by ear)
# GS system / reverb parameters that sit at the same address on the unit: master volume, key shift, pan and
# reverb macro, character, pre-LPF, level, time. A song's Roland messages reach it through these.
HAMMOND_GS_SAME = frozenset({(0x00, 0x04), (0x00, 0x05), (0x00, 0x06),
                             (0x01, 0x30), (0x01, 0x31), (0x01, 0x32), (0x01, 0x33), (0x01, 0x34)})
# Controllers the unit knows (p.47-49). 0 / 32 (bank), 1 (the lever), 64 and 93 (the Leslie send) are handled apart.
HAMMOND_CCS = frozenset({6, 7, 10, 11, 38, 91, 98, 99, 100, 101, 120, 121, 123})

# --- The Leslie -----------------------------------------------------------------------------------------------
LESLIE_SPEED = {"stop": 0, "slow": 3, "fast": 37}
LESLIE_UP_SEC = 1.4          # slow to fast on Duality's own ramp (the treble horn's pace, not the bass drum's)
LESLIE_DOWN_SEC = 2.0        # fast to slow
LESLIE_ON, LESLIE_OFF = 64, 40     # the mod wheel as its lever: fast from ON up, slow from OFF down
LESLIE_HANDS_SEC = 20.0      # live: the wheel back at slow this long, and Anima works the lever again
# A chord to lean on flips the lever: one that is long for this part, not every chord of a sustained one.
LESLIE_HOLD_OVER = 1.6       # ... this many times the usual length of the chords around it
LESLIE_HOLD_SEC = 0.6        # live: held at least this long (and at most ..._MAX, whatever the part's habit)
LESLIE_HOLD_MAX = 4.0
LESLIE_HOLD_PLAN = 1.2       # the file player, which knows how long it will last: at least this
LESLIE_LAST_REST = 2.0       # ... and the last chord before a rest this long needs only its usual length
LESLIE_HOLD_WHEN = (0.35, 0.25, 1.0)   # it flips after a quarter of the chord, 0.35 s at least and 1 s at most
LESLIE_AROUND = 12.0         # seconds before and after that count as around it ...
LESLIE_NEAREST = 6           # ... and of those the nearest chords or notes
LESLIE_LINGER = 1.0          # after such a chord the lever stays until the next note, or this long
LESLIE_AGAIN = 6.0           # seconds between one flip's end and the next chord that may cause one

# --- When the drawbars may change ---------------------------------------------------------------------------------
HAMMOND_SETTLE = 0.15        # after a program change: let the rest of the setup burst arrive first
HAMMOND_KEEP = 6.0           # seconds a registration stays at least
HAMMOND_REST_LIVE = 0.6      # live: a rest this long is a phrase's end
HAMMOND_REST_PLAN = 0.10     # the player: a rest, seen this long ...
HAMMOND_NEXT_PLAN = (0.06, 2.0)    # ... whose next note comes within these seconds
HAMMOND_AHEAD = 10.0         # seconds of the part read ahead for how it is played
HAMMOND_BAND_SEC = (15.0, 30.0)    # the band around now: this far back and ahead
HAMMOND_STYLE_LEAD = 1.35    # a new style must beat the one in use by this factor
HAMMOND_TWO_VOICE_MAX = 10   # a part this thick never takes a two-voice tone (32 voices in all)

# --- Tones: variation = CC0 with CC32 0, then the program ---------------------------------------------------------
# Drawbars 16' 5 1/3' 8' 4' 2 2/3' 2' 1 3/5' 1 1/3' 1'; "p" = with the 3rd-harmonic percussion.
HAMMOND_TONES = {
    "888000006": (16, 1), "888800000": (16, 2), "846310000": (16, 3), "880080000": (16, 4), "808800000": (16, 5),
    "805300000": (16, 6), "808000000": (16, 7), "805000000": (16, 9), "800800000": (16, 10), "800080000": (16, 11),
    "800008000": (16, 12), "800000008": (16, 13), "800000888": (16, 14), "808000888": (16, 15), "806804003": (16, 16),
    "808080806": (16, 17), "323473244": (16, 18), "324836056": (16, 19), "888000444": (16, 20), "888884444": (16, 21),
    "864212356": (16, 22), "867856566": (16, 23), "088060000": (16, 24), "088800000": (16, 25), "028000060": (16, 26),
    "888000006p": (17, 1), "888800000p": (17, 2),
    "Drawbar Organ": (16, 0), "Percussive Organ": (17, 0), "Rock Organ": (18, 0),
    "Detuned Organ 1": (16, 8), "Detuned Organ 2": (17, 8),
}
HAMMOND_GM = {16: "Drawbar Organ", 17: "Percussive Organ", 18: "Rock Organ"}      # as the file asks, without Anima
HAMMOND_DETUNED = {16: "Detuned Organ 1", 17: "Detuned Organ 2"}                  # GS variation 8 is the same here
HAMMOND_PERC = (("888000006p", 3), ("888800000p", 3), ("Percussive Organ", 1))

# Tones that take two of the 32 voices per note (a star in the tone list), as (program, variation).
GM1000_TWO_VOICES = frozenset(
    (pc - 1, var) for pc, vs in {
        2: (0,), 4: (0,), 5: (1, 8, 16), 6: (8, 16), 7: (8,), 17: (8,), 18: (1, 2, 8), 19: (0,), 20: (8, 16),
        22: (0, 8), 24: (0,), 26: (8,), 28: (8,), 31: (8,), 40: (0, 8, 16), 49: (2, 8), 51: (8,), 52: (0,), 58: (8,),
        61: (0,), 62: (8,), 63: (0, 8, 16), 64: (0, 16), 67: (2,), 74: (1,), 75: (1,), 77: (0,), 78: (0,), 81: (0,),
        82: (0, 8), 83: (0,), 84: (0,), 85: (0,), 86: (0,), 87: (0,), 88: (0,), 89: (0,), 90: (0,), 91: (0,),
        92: (0,), 93: (0,), 94: (0,), 95: (0,), 96: (0,), 97: (0,), 98: (0,), 99: (0,), 100: (0,), 101: (0,),
        102: (0,), 103: (2,), 104: (0,), 105: (1,), 108: (8,), 113: (0,), 120: (0, 1), 123: (0, 1, 4, 5), 124: (0,),
        125: (5,), 126: (7, 8, 9), 127: (0,), 128: (3,),
    }.items() for var in vs)
# Every variation the unit has besides 0, by GM number (138 in all); one it lacks falls back to its capital tone.
GM1000_VARIATIONS = {
    1: (16,), 5: (1, 8, 16, 24), 6: (8, 16), 7: (8,), 15: (8, 16), 17: tuple(range(1, 27)), 18: (1, 2, 8),
    20: (1, 2, 8, 16), 22: (8,), 23: (1,), 25: (8, 32), 26: (8, 16), 27: (8,), 28: (8,), 29: (8,), 31: (8,), 32: (8,),
    39: (1, 8), 40: (8, 16), 41: (1, 8), 49: (1, 2, 8), 51: (8,), 53: (*range(1, 13), 32), 58: (8,), 61: (1,),
    62: (1, 8), 63: (8, 16), 64: (8, 16), 67: (1, 2), 74: (1,), 75: (1,), 81: (1, 2, 8), 82: (1, 8), 99: (1,),
    103: (2,), 105: (1,), 108: (8,), 116: (8,), 117: (1, 2, 8), 118: (8,), 119: (8,), 120: (1,), 121: (1, 2),
    122: (1,), 123: tuple(range(1, 6)), 124: (1, 2, 3), 125: tuple(range(1, 6)), 126: tuple(range(1, 10)),
    127: tuple(range(1, 6)), 128: (1, 2, 3),
}
GM1000_KITS = frozenset({0, 8, 16, 24, 25, 32, 40, 48, 56})


def gm1000_tone(program: int, bank: int) -> tuple:
    """(program, variation) the unit has for a file's bank: that variation, or the capital tone. GM 17's variations
    are Hammond drawbars, not GS organs, so only 8 (detuned, the same on both) is taken from a file there."""
    vs = GM1000_VARIATIONS.get(program + 1, ())
    if program == 16:
        vs = (8,)
    elif program == 17:
        vs = (8,)
    return program, (bank if bank in vs else 0)


def gm1000_kit(program: int) -> int:
    """The unit's drum set for a kit number: that set, its group's first, or Standard."""
    if program in GM1000_KITS:
        return program
    return program & 0x78 if (program & 0x78) in GM1000_KITS else 0


def hammond_label(name: str) -> str:
    """A registration as organists write it: 888800000p -> 88 8800 000 perc."""
    if name[:9].isdigit():
        return f"{name[:2]} {name[2:6]} {name[6:9]}" + (" perc" if name.endswith("p") else "")
    return name


# --- What kind of band is it --------------------------------------------------------------------------------------
HAMMOND_STYLES = ("rock", "jazz", "soul", "pop", "orchestra")
_BAND = (   # programs (0-based) -> what hearing one of them says about the band
    ((0, 1, 2), {"pop": 0.5, "jazz": 0.5}), ((3,), {"rock": 0.5, "jazz": 0.5}),
    ((4,), {"soul": 1.5, "jazz": 1.0}), ((5,), {"pop": 1.0, "soul": 1.0}), ((6,), {"orchestra": 1.5}),
    ((7,), {"soul": 2.5}), ((8, 9, 10, 14), {"orchestra": 1.0}), ((11,), {"jazz": 2.0}), ((12, 13), {"orchestra": 0.5}),
    ((19,), {"orchestra": 2.0}), ((20, 21, 22, 23), {"pop": 0.5}),
    ((24, 25), {"pop": 1.5}), ((26,), {"jazz": 2.0}), ((27, 28), {"rock": 0.7, "soul": 1.0, "pop": 0.7}),
    ((29, 30, 31), {"rock": 3.0}),
    ((32,), {"jazz": 2.5}), ((33, 34), {"rock": 1.0, "soul": 0.8, "pop": 0.7}), ((35,), {"jazz": 1.0, "pop": 0.7}),
    ((36, 37), {"soul": 2.0}), ((38, 39), {"pop": 1.5, "soul": 0.5}),
    ((40, 41, 42, 43), {"orchestra": 1.5}), ((44, 45), {"orchestra": 1.5}), ((46, 47), {"orchestra": 2.0}),
    ((48, 49), {"orchestra": 1.0, "pop": 0.7, "soul": 0.3}), ((50, 51), {"pop": 1.0}),
    ((52, 53, 54), {"soul": 0.8, "orchestra": 0.8, "pop": 0.3}), ((55,), {"orchestra": 1.0}),
    ((56, 57), {"jazz": 1.0, "soul": 1.0, "orchestra": 0.4}), ((58, 60), {"orchestra": 2.0}), ((59,), {"jazz": 2.0}),
    ((61,), {"soul": 2.0, "jazz": 0.5}), ((62, 63), {"pop": 1.0, "soul": 1.0}),
    ((64, 65, 66, 67), {"jazz": 1.5, "soul": 1.5}), ((68, 69, 70), {"orchestra": 2.0}),
    ((71,), {"jazz": 1.0, "orchestra": 1.0}), ((72, 73, 74), {"orchestra": 1.0, "jazz": 0.3}),
    ((75, 76, 77, 78, 79), {"pop": 0.5}), (tuple(range(80, 104)), {"pop": 0.8}),
    ((104, 105, 106, 107, 108, 109, 110, 111), {"pop": 0.5}),
)
HAMMOND_BAND = {p: votes for progs, votes in _BAND for p in progs}
HAMMOND_BAND_KITS = {
    0: {"rock": 0.5, "pop": 0.5, "soul": 0.5}, 8: {"rock": 1.0, "pop": 0.5, "soul": 0.5}, 16: {"rock": 2.0},
    24: {"pop": 1.5, "soul": 0.5}, 25: {"pop": 1.5, "soul": 1.0}, 32: {"jazz": 2.5}, 40: {"jazz": 2.5, "pop": 0.5},
    48: {"orchestra": 3.0},
}
HAMMOND_NO_KIT = {"orchestra": 1.0, "pop": 0.5}
HAMMOND_SWING = {"jazz": 2.0, "soul": 0.5}      # the off-beats sit on the triplet (the player, from the file's ticks)
HAMMOND_ASKED = {18: {"rock": 1.5}}             # the file's own word: a Rock Organ
HAMMOND_ALONE = (("jazz", 2), ("soul", 2), ("rock", 1), ("pop", 1))     # an organist with no band: the seed's style


def hammond_style(band, program=None, swing=0.0):
    """Points per style, best first, for a band: [(program, is_drum, weight 0..1)] of the other parts."""
    pts = dict.fromkeys(HAMMOND_STYLES, 0.0)

    def add(votes, w=1.0):
        for style, v in votes.items():
            pts[style] += v * w

    kit = False
    seen = {}
    for prog, drum, w in band:
        if drum:
            kit = kit or w > 0
            add(HAMMOND_BAND_KITS.get(prog, HAMMOND_BAND_KITS.get(prog & 0x78, HAMMOND_BAND_KITS[0])), w)
            continue
        # a section of six string parts is one string section: each further part of a kind counts half the last
        votes = HAMMOND_BAND.get(prog)
        if votes:
            fam = prog >> 3
            seen[fam] = seen.get(fam, 0) + 1
            add(votes, w * 0.5 ** (seen[fam] - 1))
    if not any(pts.values()):
        add(HAMMOND_ASKED.get(program, {}))     # nobody else plays: only the file's own word, if it says one
        return sorted(pts.items(), key=lambda kv: (-kv[1], HAMMOND_STYLES.index(kv[0])))
    if not kit:
        add(HAMMOND_NO_KIT)
    if swing:
        add(HAMMOND_SWING, swing)
    add(HAMMOND_ASKED.get(program, {}))
    return sorted(pts.items(), key=lambda kv: (-kv[1], HAMMOND_STYLES.index(kv[0])))


# --- How is the organ played --------------------------------------------------------------------------------------
def _strikes(notes) -> list:
    """Notes [(on, off, key)] struck together, as [(on, [(length, key)])]."""
    strikes = []
    for on, off, key in sorted(notes):
        if strikes and on - strikes[-1][0] <= 0.05:
            strikes[-1][1].append((off - on, key))
        else:
            strikes.append((on, [(off - on, key)]))
    return strikes


def hammond_usual(notes, nearest: int = 0) -> float:
    """The usual (median) length of a part's chords and single notes, of the first `nearest` of them (the last,
    if negative; all with 0); 0 with none."""
    strikes = _strikes(notes)
    strikes = strikes[:nearest] if nearest > 0 else strikes[nearest:]
    holds = sorted(max(d for d, _k in keys) for _on, keys in strikes)
    return holds[len(holds) // 2] if holds else 0.0


def hammond_role(notes):
    """solo / comp / pad / bass from a part's notes [(on, off, key)]; None with fewer than three."""
    notes = sorted(n for n in notes if n[1] > n[0])
    if len(notes) < 3:
        return None
    strikes = _strikes(notes)
    size = len(notes) / len(strikes)
    span, end = 0.0, None
    for on, off, _key in notes:                 # the time anything sounds
        start = on if end is None or on > end else end
        if off > start:
            span += off - start
            end = off
    thick = sum(off - on for on, off, _k in notes) / max(span, 1e-6)
    hold = hammond_usual(notes)
    low = sum(min(k for _d, k in s) for _on, s in strikes) / len(strikes)
    if low < 48 and size < 1.4 and thick < 1.6:
        return "bass"
    if size < 1.5 and thick < 1.7:
        return "solo" if hold < 2.5 else "pad"
    return "pad" if hold >= 1.1 else "comp"


def hammond_thick(notes) -> int:
    """The most keys down at once in [(on, off, key)]."""
    evs = sorted([(on, 1) for on, _o, _k in notes] + [(off, -1) for _on, off, _k in notes], key=lambda e: (e[0], e[1]))
    n = top = 0
    for _t, d in evs:
        n += d
        top = max(top, n)
    return top


# --- Registrations: (tone, weight) for each band style and way of playing ----------------------------------------------
HAMMOND_POOLS = {
    "rock": {
        "solo": (("888800000", 2), ("888800000p", 2), ("888884444", 2), ("Rock Organ", 1), ("867856566", 1)),
        "comp": (("888800000", 3), ("888000006", 1), ("888000444", 1), ("888884444", 1), ("Rock Organ", 1)),
        "pad": (("888800000", 2), ("888000006", 1), ("846310000", 1), ("867856566", 1)),
        "bass": (("808000000", 2), ("808800000", 1)),
    },
    "jazz": {
        "solo": (("888000006p", 4), ("888800000p", 2), ("888000006", 1), ("800000008", 1)),
        "comp": (("846310000", 2), ("805300000", 2), ("888000006", 2), ("808000000", 1)),
        "pad": (("800000888", 2), ("808000888", 1), ("846310000", 1), ("800000008", 1)),
        "bass": (("808000000", 2), ("805000000", 1)),
    },
    "soul": {
        "solo": (("888800000", 2), ("888000444", 2), ("888800000p", 2), ("888000006", 1)),
        "comp": (("888800000", 2), ("888000006", 2), ("808800000", 1), ("888000444", 1), ("888800000p", 1)),
        "pad": (("808000888", 2), ("846310000", 2), ("867856566", 1), ("888000444", 1)),
        "bass": (("808000000", 2), ("808800000", 1)),
    },
    "pop": {
        "solo": (("888000006", 2), ("808800000", 2), ("888800000", 1), ("888800000p", 1)),
        "comp": (("808800000", 2), ("805300000", 2), ("888000006", 1), ("088800000", 1)),
        "pad": (("805300000", 2), ("846310000", 2), ("088060000", 2), ("808000000", 1), ("800800000", 1)),
        "bass": (("808000000", 2), ("805000000", 1)),
    },
    "orchestra": {
        "solo": (("088060000", 2), ("028000060", 2), ("808080806", 1), ("880080000", 1)),
        "comp": (("806804003", 2), ("323473244", 2), ("808800000", 1)),
        "pad": (("323473244", 2), ("846310000", 2), ("324836056", 1), ("088800000", 1), ("864212356", 1)),
        "bass": (("808000000", 2), ("805000000", 1)),
    },
}
# Where the lever rests while the part moves; a chord to lean on flips it (from slow to fast, from fast to slow).
# "stop" works here too: the rotor stands, the cabinet's colour stays (by ear); no style asks for it yet.
HAMMOND_LESLIE = {
    "rock": {"solo": (("fast", 2), ("slow", 1)), "": (("slow", 3), ("fast", 1))},
    "jazz": {"solo": (("slow", 1),), "": (("slow", 1),)},
    "soul": {"solo": (("slow", 2), ("fast", 1)), "": (("slow", 4), ("fast", 1))},
    "pop": {"solo": (("slow", 2), ("fast", 1)), "": (("slow", 4), ("fast", 1))},
    "orchestra": {"solo": (("slow", 1),), "": (("slow", 1),)},
}


def _draw(pool, *key):
    """A weighted pick that the same key always repeats."""
    rng = random.Random(" ".join(str(k) for k in ("hammond", *key)))
    return rng.choices([t for t, _w in pool], [w for _t, w in pool])[0]


def hammond_pick(style: str, role: str, program: int, seed: int, ch: int, thick: int = 0, taken=()) -> str:
    """The registration (a HAMMOND_TONES name) for an organ part: by the band, the way it is played and the seed.
    A Percussive Organ part keeps its percussion while it plays lines or short chords; a thick part takes no
    two-voice tone; two organ parts get different drawbars where there is a choice (taken)."""
    pool = HAMMOND_POOLS[style][role]
    if program == 17 and role in ("solo", "comp"):
        pool = HAMMOND_PERC
    if thick > HAMMOND_TWO_VOICE_MAX:
        lean = tuple(e for e in pool if HAMMOND_TONES[e[0]] not in GM1000_TWO_VOICES)
        pool = lean or HAMMOND_POOLS[style]["pad"]
    free = tuple(e for e in pool if e[0] not in taken)
    return _draw(free or pool, f"{seed:04X}", style, role, program, ch)


def hammond_alone(seed: int) -> str:
    """The style of an organist playing alone."""
    return _draw(HAMMOND_ALONE, f"{seed:04X}", "alone")


def hammond_rest(style: str, solo: bool, seed: int) -> str:
    """Where the Leslie's lever rests: stop / slow / fast."""
    return _draw(HAMMOND_LESLIE[style]["solo" if solo else ""], f"{seed:04X}", "leslie", style, solo)

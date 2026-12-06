"""What the tools know about filaments: nothing about any printer, a little about materials.

A filament is an entry in the manifest's "filaments" table. Every field is optional and anything extra is
kept and shown in the plan:

    "tpu_black": {"label": "Black TPU 95A", "material": "TPU", "color": "#202020", "slot": 4,
                  "flexible": true, "shore": "95A", "density": 1.21, "notes": "print slowly"}

`material` is free text ("PLA", "PETG-CF", "TPU 95A", "PA12", anything). The first letters pick a family for
the few things that are computed: weight (density), whether the part is flexible (so squeezing it is not a
collision), and advice when two materials are printed as one object. Unknown materials work; they just get no
advice. Set "density" or "flexible" on the filament to override.
"""

# family: (density g/cm^3, flexible, hint for the plan)
FAMILIES = {
    "PLA":  (1.24, False, ""),
    "PETG": (1.27, False, ""),
    "PCTG": (1.23, False, ""),
    "ABS":  (1.04, False, "warps: wants an enclosure"),
    "ASA":  (1.07, False, "warps: wants an enclosure"),
    "TPU":  (1.21, True,  "flexible: print slowly; soft grades don't feed through every multi-filament feeder, check yours"),
    "TPE":  (1.20, True,  "flexible: print slowly; soft grades don't feed through every multi-filament feeder, check yours"),
    "PA":   (1.14, False, "absorbs moisture: dry before printing"),
    "NYLON": (1.14, False, "absorbs moisture: dry before printing"),
    "PC":   (1.20, False, "high temperature: wants an enclosure; dry before printing"),
    "PVA":  (1.23, False, "dissolves in water: a support material, keep it dry"),
    "BVOH": (1.14, False, "dissolves in water: a support material, keep it dry"),
    "HIPS": (1.04, False, "usually a support material for ABS"),
    "PP":   (0.90, False, "sticks to little but itself"),
}

# How well two families bond when printed as one object. Not listed = unknown (say so, don't guess).
_GOOD, _FAIR, _POOR = "good", "fair", "poor"
_BOND = {
    frozenset(("PLA", "TPU")): _FAIR, frozenset(("PETG", "TPU")): _FAIR, frozenset(("ABS", "TPU")): _FAIR,
    frozenset(("ASA", "TPU")): _FAIR, frozenset(("PCTG", "TPU")): _FAIR,
    frozenset(("PLA", "PETG")): _POOR, frozenset(("PLA", "ABS")): _POOR, frozenset(("PLA", "ASA")): _POOR,
    frozenset(("PLA", "PA")): _POOR, frozenset(("PLA", "PC")): _POOR, frozenset(("PETG", "ABS")): _POOR,
    frozenset(("PETG", "ASA")): _POOR, frozenset(("PLA", "PP")): _POOR, frozenset(("PETG", "PP")): _POOR,
    frozenset(("ABS", "ASA")): _GOOD, frozenset(("PETG", "PCTG")): _GOOD, frozenset(("ABS", "HIPS")): _GOOD,
}
ADVICE = {
    _FAIR: "bond is fair: give the joint a mechanical lock too (holes the second material flows through, a dovetail, a wrap-around lip)",
    _POOR: "these barely stick to each other: they will peel apart unless one mechanically locks into the other "
           "(which is also why this pair works as easy-release support)",
}


def family(material):
    m = (material or "").upper().replace("-", " ").replace("_", " ").strip()
    if m.startswith("NYLON"):
        return "PA"
    for name in sorted(FAMILIES, key=len, reverse=True):          # PETG before PE..., PCTG before PC
        if m.startswith(name):
            return name
    return None


def material(fil):
    return (fil or {}).get("material") or "PLA"


def density(fil):
    if isinstance((fil or {}).get("density"), (int, float)):
        return float(fil["density"])
    fam = family(material(fil))
    return FAMILIES[fam][0] if fam else 1.24


def flexible(fil):
    if isinstance((fil or {}).get("flexible"), bool):
        return fil["flexible"]
    fam = family((fil or {}).get("material"))
    return bool(fam and FAMILIES[fam][1])


def hint(fil):
    fam = family((fil or {}).get("material"))
    return FAMILIES[fam][2] if fam else ""


def bond(fil_a, fil_b):
    """(rating, advice) for two filaments printed fused together; rating is good / fair / poor / unknown."""
    a, b = family(material(fil_a)), family(material(fil_b))
    if a is None or b is None:
        return "unknown", "no data on how these two bond: print a small test piece first"
    if a == b:
        return _GOOD, ""
    r = _BOND.get(frozenset((a, b)))
    if r is None:
        return "unknown", "no data on how these two bond: print a small test piece first"
    return r, ADVICE.get(r, "")

"""Trimiteri la capitole ramase in text dupa curatare (datasheet 4.1 si 6).

02_clean.py scoate trimiterile de tipul "( 2.1 )" cu regula XREF_RE. Au ramas:
1. liste care incep cu un capitol intreg, ex. "( 4, 8.7 )": regula cere ca
   primul numar sa aiba punct;
2. greseli de spatiere in textul FDA, ex. "( 2 .6, 4 , 5.1 )": spatiile sunt
   reparate DUPA cautarea trimiterilor, nu inainte.

Ramase intentionat (nu sunt scapari): frazele "[see Warnings and Precautions]"
si numerele de sub-capitol ("2.1 Recommended Dosage").

Ruleaza: python analize/09_trimiteri_ramase.py
"""
import re

import pandas as pd

from common import CLEAN, TEXT_FIELDS, drugs, pct, show

STARTS_WITH_INT = re.compile(r"\(\s*\d+\s*,\s*\d+(?:\.\d+)?(?:\s*,\s*\d+(?:\.\d+)?)*\s*\)")
SEE = re.compile(r"\[\s*see [^\]]*\]", re.I)
SUBSECTION = re.compile(r"(?:^|\n|\. )\d{1,2}\.\d{1,2} [A-Z][a-z]")


def count(d, pattern):
    hit = pd.Series(False, index=d.index)
    occ = 0
    for f in TEXT_FIELDS:
        s = d[f].fillna("")
        hit |= s.str.contains(pattern)
        occ += int(s.str.count(pattern).sum())
    return hit, occ


def run():
    d = drugs(TEXT_FIELDS)
    n = len(d)
    spacing, occ1 = count(d, CLEAN.XREF_RE)
    ints, occ2 = count(d, STARTS_WITH_INT)
    see, _ = count(d, SEE)
    sub, _ = count(d, SUBSECTION)
    either = spacing | ints
    return {
        "scapare 1: liste care incep cu capitol intreg, ex. ( 4, 8.7 )":
            f"{int(ints.sum())} prospecte ({pct(ints.sum(), n)}%), {occ2} aparitii",
        "scapare 2: greseli de spatiere, ex. ( 2 .6, 4 , 5.1 )":
            f"{int(spacing.sum())} prospecte ({pct(spacing.sum(), n)}%), {occ1} aparitii",
        "oricare dintre ele": f"{int(either.sum())} prospecte ({pct(either.sum(), n)}%)",
        "intentionat: fraze [see ...]": f"{int(see.sum())} ({pct(see.sum(), n)}%)",
        "intentionat: numere de sub-capitol (2.1 Recommended ...)": f"{int(sub.sum())} ({pct(sub.sum(), n)}%)",
    }


if __name__ == "__main__":
    show("Trimiteri ramase in text", run())

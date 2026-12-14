"""Aproape-duplicate ramase dupa deduplicare (datasheet 6; slide 12, "Limitari").

Definitie: doua prospecte cu aceeasi substanta (drug) si acelasi text in
indicatii, doza si avertismente, dar care difera in alte sectiuni (ex. ambalaj,
reactii adverse). Textul e comparat doar pe litere si cifre.

Doua variante:
- "vechi": compara doar `warnings` -> ~9.700 (cifra din datasheet / prezentare).
  Problema: prospectele Rx au avertismentele in `warnings_and_cautions`, deci la
  ele avertismentele nu erau comparate deloc.
- "corecta": compara `warnings` + `warnings_and_cautions` -> ~9.100.

Ruleaza: python analize/04_aproape_duplicate.py
"""
import re

from common import drugs, show


def norm(v):
    return re.sub(r"[^a-z0-9]", "", v.lower()) if isinstance(v, str) else ""


def extra_copies(key):
    counts = key.map(key.value_counts())
    in_groups = int((counts > 1).sum())
    groups = int(key[counts > 1].nunique())
    return {"prospecte in grupuri": in_groups, "grupuri": groups, "copii in plus": in_groups - groups}


def run():
    d = drugs(["drug", "indications_and_usage", "dosage_and_administration", "warnings", "warnings_and_cautions"])
    base = d.drug + "|" + d.indications_and_usage.map(norm) + "|" + d.dosage_and_administration.map(norm)
    old = base + "|" + d.warnings.map(norm)
    new = old + "|" + d.warnings_and_cautions.map(norm)
    return {
        "varianta veche (doar warnings)": extra_copies(old),
        "varianta corecta (warnings + warnings_and_cautions)": extra_copies(new),
    }


if __name__ == "__main__":
    show("Aproape-duplicate", run())

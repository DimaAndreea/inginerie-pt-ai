"""Aproape-duplicate ramase dupa deduplicare (datasheet 6).

Definitie: doua prospecte cu aceeasi substanta (drug) si acelasi text in indicatii,
doza si avertismente (`warnings` si `warnings_and_cautions`), dar care difera in alte
sectiuni (ex. ingrediente inactive, ambalaj, reactii adverse). Textul e comparat doar
pe litere si cifre.

Ambele coloane de avertismente sunt necesare: prospectele OTC le au in `warnings`,
iar cele Rx in `warnings_and_cautions`.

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
    key = base + "|" + d.warnings.map(norm) + "|" + d.warnings_and_cautions.map(norm)
    return {"aproape-duplicate": extra_copies(key)}


if __name__ == "__main__":
    show("Aproape-duplicate", run())

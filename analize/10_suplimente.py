"""Suplimente: interactiuni, sodiu, calorii, cai de administrare (datasheet 2.6, 3.2, 6; slide 8).

Ruleaza: python analize/10_suplimente.py
"""
import collections
import re

import numpy as np
import pandas as pd

from common import as_list, flag, pct, show, supplements

SKIN_OR_AROMA = (r"(?i)apply (?:to|on|topically|directly to (?:the )?skin)|topical|massage into|aromatherap|"
                 r"diffuser|inhale|for external use")


def sodium_mg(text):
    m = re.search(r"(?im)^\s*sodium\s+([\d.,]+)\s*(mg|mcg|g)\b", text or "")
    if not m:
        return np.nan
    v = float(m.group(1).replace(",", ""))
    return v * 1000 if m.group(2).lower() == "g" else v / 1000 if m.group(2).lower() == "mcg" else v


def run():
    s = supplements()
    n = len(s)
    mentions = flag(s.mentions_medication)
    named = flag(s.names_specific_drug)
    classes = collections.Counter(c for v in s.interaction_named_drugs for c in as_list(v))
    anticoag = s[s.interaction_named_drugs.map(lambda v: "warfarin / anticoagulants" in as_list(v))]
    di = anticoag.drug_interactions.fillna("").str.lower()

    active = s.active_ingredients.map(lambda v: [x.lower() for x in as_list(v)])
    facts = s.active_ingredient.fillna("")
    has_cal = facts.str.contains(r"(?i)\bcalories\b")
    sodium = active.map(lambda v: "sodium" in v)
    mg = s.loc[sodium, "active_ingredient"].map(sodium_mg).dropna()
    skin = s.dosage_and_administration.fillna("").str.contains(SKIN_OR_AROMA)
    vit_a = active.map(lambda v: "vitamin a" in v)
    accutane = s.drug_interactions.fillna("").str.contains(r"(?i)isotretinoin|accutane")

    return {
        "etichete": n,
        "mentioneaza medicamente (generic)": f"{int(mentions.sum())} ({pct(mentions.sum(), n)}%)",
        "numesc un medicament sau o clasa": f"{int(named.sum())} ({pct(named.sum(), n, 2)}%)",
        "clasele cele mai numite": {k: f"{v} ({pct(v, n)}%)" for k, v in classes.most_common(8)},
        "anticoagulante: spun 'consult/ask doctor' / spun 'do not take/use'":
            f"{int(di.str.contains('consult|ask|physician|doctor|health ?care').sum())} / "
            f"{int(di.str.contains(r'do not (?:use|take)').sum())} (din {len(anticoag)})",
        "pomenesc isotretinoin / Accutane": int(accutane.sum()),
        "boxed_warning (doar avertismentul de fier)":
            f"{int(s.boxed_warning.notna().sum())} ({pct(s.boxed_warning.notna().sum(), n)}%)",
        "fara substanta activa (flag_no_active_ingredient)": int(flag(s.flag_no_active_ingredient).sum()),
        "calorii in tabelul Supplement Facts / in lista de substante active":
            f"{int(has_cal.sum())} / {int((has_cal & active.map(lambda v: any('calorie' in x for x in v))).sum())}",
        "sodiu in lista de substante active": int(sodium.sum()),
        "  sodiu: cantitate mediana (mg) / sub 20 mg":
            f"{mg.median():.0f} / {pct((mg <= 20).sum(), len(mg))}%",
        "cale de administrare in date": s.route.value_counts(dropna=False).to_dict(),
        "instructiuni pentru piele / aromaterapie (nu sunt orale)": int(skin.sum()),
        "contin vitamina A (substanta activa)": int(vit_a.sum()),
        "indications_and_usage completat": int(s.indications_and_usage.notna().sum()),
    }


if __name__ == "__main__":
    show("Suplimente", run())

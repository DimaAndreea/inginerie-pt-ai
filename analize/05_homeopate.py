"""Produse homeopate: cate sunt marcate si cate scapa nemarcate (datasheet 6).

Marcarea (is_homeopathic) e facuta de 02_clean.py: textul contine "homeopathic",
"HPUS" sau o dilutie scrisa cu litera mare (6X, 30C).

Prospectele homeopate nemarcate au doua cauze:
A. dilutia e scrisa cu litera mica (6x, 30c), pe care regula din 02_clean.py nu o
   recunoaste. Le numaram direct in lista de ingrediente active.
B. granule ("pellets") fara niciun alt semn de homeopat. Printre prospectele cu
   "pellets" sunt si medicamente reale (omeprazol, venlafaxina), deci dam doua limite:
   - de sus: scriu si "dissolve" / "under the tongue" / "sublingual";
   - de jos: substanta lor nu apare la niciun prospect nehomeopat fara "pellets".
Totalul A + B se calculeaza fara a numara de doua ori prospectele din ambele grupe.

Ruleaza: python analize/05_homeopate.py
"""
import re

import pandas as pd

from common import PROCESSED, drugs, flag, pct, show

PELLETS = r"(?i)\bpellets?\b"
UNDER_TONGUE = r"(?i)dissolv|under the tongue|sublingual"
LOWER_POTENCY = r"\b\d+\s?(?:x|c|ch|ck|lm)\b"   # aceeasi regula ca in 02_clean.py, dar cu litere mici


def run():
    d = drugs(["drug", "product_type", "is_homeopathic", "dosage_and_administration", "active_ingredient",
               "purpose", "indications_and_usage", "spl_product_data_elements", "warnings"])
    homeo = flag(d.is_homeopathic)
    words = (d[["active_ingredient", "purpose", "indications_and_usage", "dosage_and_administration",
                "spl_product_data_elements", "warnings"]].fillna("").agg(" ".join, axis=1)
             .str.contains(r"(?i)homeopathic|\bHPUS\b"))
    dosage = d.dosage_and_administration.fillna("")
    pellets = dosage.str.contains(PELLETS)
    cand = d[~homeo & pellets]
    upper = cand[cand.dosage_and_administration.str.contains(UNDER_TONGUE)]
    # "medicament obisnuit" = prospect nehomeopat, fara "pellets"
    usual_drugs = set(d.loc[~pellets & ~homeo, "drug"])
    lower = cand[~cand.drug.isin(usual_drugs)]
    low_potency = ~homeo & d.active_ingredient.fillna("").str.contains(LOWER_POTENCY)
    in_upper = d.index.isin(upper.index)
    in_lower = d.index.isin(lower.index)

    removed = pd.read_csv(PROCESSED / "removed_empty.csv")
    removed_homeo = removed.manufacturer_name.fillna("").str.contains("Hahnemann|Boiron|Washington Homeopathic",
                                                                       case=False)
    return {
        "marcate homeopate": f"{int(homeo.sum())} ({pct(homeo.sum(), len(d))}% din medicamente)",
        "marcate, pe tip": d[homeo].product_type.value_counts().to_dict(),
        "marcate doar prin dilutie (fara cuvantul homeopathic/HPUS)": int((homeo & ~words).sum()),
        "A. NEmarcate cu dilutie scrisa cu litera mica (6x, 30c)": int(low_potency.sum()),
        "B. NEmarcate cu 'pellets' (candidati, prea larg)": len(cand),
        "  limita de sus: + 'dissolve' / 'under the tongue'": len(upper),
        "  limita de jos: substanta nu apare la prospecte obisnuite": len(lower),
        "  exemple de medicamente reale printre candidati": cand.drug.value_counts().head(5).to_dict(),
        "total nemarcate A + B (fara dubluri)": f"{int((low_potency | in_lower).sum())}-{int((low_potency | in_upper).sum())}",
        "cele 941 de prospecte goale eliminate: de la Hahnemann": int(
            removed.manufacturer_name.fillna("").str.contains("Hahnemann").sum()),
        "cele 941: producatori homeopati cunoscuti (Hahnemann, Boiron, Washington)": int(removed_homeo.sum()),
    }


if __name__ == "__main__":
    show("Homeopate", run())

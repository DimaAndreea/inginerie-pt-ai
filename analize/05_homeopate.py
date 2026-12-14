"""Produse homeopate: cate sunt marcate si cate scapa nemarcate (datasheet 6; slide 12).

Marcarea (is_homeopathic) e facuta de 02_clean.py: textul contine "homeopathic",
"HPUS" sau o dilutie ca 6X / 30C.

Estimarea celor nemarcate (~150-280):
- candidati: prospecte NEmarcate care scriu "pellet(s)" in modul de administrare
  (granulele sunt forma tipica a homeopatelor). Printre ei sunt si medicamente
  reale cu granule in capsula (omeprazol, doxiciclina...), deci e prea mult;
- limita de sus: candidatii care scriu si "dissolve" / "under the tongue";
- limita de jos: candidatii a caror substanta (drug) nu apare deloc la
  prospectele nehomeopate fara "pellets" (deci nu e un medicament obisnuit).

Ruleaza: python analize/05_homeopate.py
"""
import re

import pandas as pd

from common import PROCESSED, drugs, flag, pct, show

PELLETS = r"(?i)\bpellets?\b"
UNDER_TONGUE = r"(?i)dissolv|under the tongue|sublingual"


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

    removed = pd.read_csv(PROCESSED / "removed_empty.csv")
    removed_homeo = removed.manufacturer_name.fillna("").str.contains("Hahnemann|Boiron|Washington Homeopathic",
                                                                       case=False)
    return {
        "marcate homeopate": f"{int(homeo.sum())} ({pct(homeo.sum(), len(d))}% din medicamente)",
        "marcate, pe tip": d[homeo].product_type.value_counts().to_dict(),
        "marcate doar prin dilutie (fara cuvantul homeopathic/HPUS)": int((homeo & ~words).sum()),
        "NEmarcate cu 'pellets' (candidati, prea larg)": len(cand),
        "  limita de sus: + 'dissolve' / 'under the tongue'": len(upper),
        "  limita de jos: substanta nu apare la prospecte obisnuite": len(lower),
        "  exemple de medicamente reale printre candidati": cand.drug.value_counts().head(5).to_dict(),
        "cele 941 de prospecte goale eliminate: de la Hahnemann": int(
            removed.manufacturer_name.fillna("").str.contains("Hahnemann").sum()),
        "cele 941: producatori homeopati cunoscuti (Hahnemann, Boiron, Washington)": int(removed_homeo.sum()),
    }


if __name__ == "__main__":
    show("Homeopate", run())

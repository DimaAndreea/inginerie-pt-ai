"""Esantion de prospecte marcate homeopate, de verificat DE MANA (datasheet 4.2).

Scrie rezultate/verificare_homeopate_45.csv cu exact aceleasi 45 de prospecte
care au fost citite pe 12 dec. (30 alese aleator dintre cele marcate +
15 alese aleator dintre cele marcate doar prin dilutie, fara cuvantul
"homeopathic"), cu link DailyMed si coloane goale pentru verdict.

ATENTIE: pe 12 dec. aceste 45 au fost citite de asistentul AI (Claude), doar
dupa primele ~70 de caractere din lista de ingrediente, nu de un om si nu pe
DailyMed. Ca sa fie o verificare manuala reala, un membru al echipei
completeaza coloanele `e_homeopat` (da/nu) si `verificat_de`.

Ruleaza: python analize/06_esantion_homeopate.py
"""
import pandas as pd

from common import RESULTS, drugs, flag, show

FIELDS = ["active_ingredient", "purpose", "indications_and_usage", "dosage_and_administration",
          "spl_product_data_elements", "warnings"]


def run():
    d = drugs()
    homeo = d[flag(d.is_homeopathic)]
    random30 = homeo.sample(30, random_state=3)
    text = homeo[FIELDS].fillna("").agg(" ".join, axis=1)
    only_potency = homeo[~text.str.contains(r"(?i)homeopathic|\bHPUS\b")]
    random15 = only_potency.sample(min(15, len(only_potency)), random_state=1)
    s = pd.concat([random30.assign(cum_a_fost_ales="aleator dintre marcate"),
                   random15.assign(cum_a_fost_ales="aleator dintre cele marcate doar prin dilutie")])
    out = pd.DataFrame({
        "nr": range(1, len(s) + 1),
        "cum_a_fost_ales": s.cum_a_fost_ales.values,
        "set_id": s.set_id.values,
        "brand_name": s.brand_name.values,
        "manufacturer_name": s.manufacturer_name.values,
        "product_type": s.product_type.values,
        "drug": s.drug.values,
        "active_ingredient": s.active_ingredient.fillna("").str[:300].values,
        "dailymed_url": s.dailymed_url.values,
        "e_homeopat": "",       # da / nu  (pe DailyMed: "UNAPPROVED HOMEOPATHIC" sau "homeopathic" pe eticheta)
        "verificat_de": "",
        "observatii": "",
    })
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "verificare_homeopate_45.csv"
    out.to_csv(path, index=False, encoding="utf-8-sig")
    return {
        "esantion": len(out),
        "din care aleator dintre marcate": len(random30),
        "din care marcate doar prin dilutie": len(random15),
        "fisier de completat": str(path.relative_to(RESULTS.parent.parent)),
    }


if __name__ == "__main__":
    show("Esantion homeopate pentru verificare manuala", run())

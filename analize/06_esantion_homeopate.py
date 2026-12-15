"""Esantionul de 45 de prospecte marcate homeopate, verificat pe DailyMed (datasheet 4.2).

Esantion: 30 alese aleator dintre toate cele marcate + 15 alese aleator dintre cele
marcate doar prin dilutie (fara cuvantul "homeopathic" sau "HPUS"), care sunt cazul
cel mai incert.

Verificare: pentru fiecare prospect descarcam documentul oficial (SPL) de pe DailyMed
si citim categoria de marketing data de FDA. Prospectul e homeopat daca aceasta este
"unapproved homeopathic". Documentele descarcate se pastreaza in data/interim/dailymed_45/.

Scrie rezultate/verificare_homeopate_45.csv.
Ruleaza: python analize/06_esantion_homeopate.py
"""
import time
import urllib.request
import xml.etree.ElementTree as ET

import pandas as pd

from common import INTERIM, RESULTS, drugs, flag, show

FIELDS = ["active_ingredient", "purpose", "indications_and_usage", "dosage_and_administration",
          "spl_product_data_elements", "warnings"]
URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{}.xml"
NS = {"v3": "urn:hl7-org:v3"}
CACHE = INTERIM / "dailymed_45"


def sample():
    d = drugs()
    homeo = d[flag(d.is_homeopathic)]
    random30 = homeo.sample(30, random_state=3)
    text = homeo[FIELDS].fillna("").agg(" ".join, axis=1)
    only_potency = homeo[~text.str.contains(r"(?i)homeopathic|\bHPUS\b")]
    random15 = only_potency.sample(min(15, len(only_potency)), random_state=1)
    return pd.concat([random30.assign(cum_a_fost_ales="aleator dintre marcate"),
                      random15.assign(cum_a_fost_ales="aleator dintre cele marcate doar prin dilutie")])


def dailymed_category(set_id):
    """Categoria de marketing din SPL-ul de pe DailyMed (ex. 'unapproved homeopathic')."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{set_id}.xml"
    if not path.exists():
        req = urllib.request.Request(URL.format(set_id), headers={"User-Agent": "dataset-check/1.0"})
        try:
            path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:  # prospect retras de pe DailyMed sau fara retea
            return f"nedisponibil ({type(e).__name__})"
        time.sleep(0.5)
    root = ET.parse(path).getroot()
    cats = sorted({c.get("displayName", "").lower() for c in root.iterfind(".//v3:approval/v3:code", NS)})
    return "; ".join(c for c in cats if c) or "necunoscuta"


def run():
    s = sample()
    categories = [dailymed_category(x) for x in s.set_id]
    out = pd.DataFrame({
        "nr": range(1, len(s) + 1),
        "cum_a_fost_ales": s.cum_a_fost_ales.values,
        "set_id": s.set_id.values,
        "brand_name": s.brand_name.values,
        "manufacturer_name": s.manufacturer_name.values,
        "drug": s.drug.values,
        "active_ingredient": s.active_ingredient.fillna("").str[:300].values,
        "categorie_DailyMed": categories,
        "homeopat_pe_DailyMed": ["da" if "homeopathic" in c else "nu" for c in categories],
        "dailymed_url": s.dailymed_url.values,
    })
    RESULTS.mkdir(exist_ok=True)
    out.to_csv(RESULTS / "verificare_homeopate_45.csv", index=False, encoding="utf-8-sig")
    confirmed = int((out.homeopat_pe_DailyMed == "da").sum())
    return {
        "esantion": len(out),
        "din care aleator dintre marcate": int((out.cum_a_fost_ales == "aleator dintre marcate").sum()),
        "din care marcate doar prin dilutie": int((out.cum_a_fost_ales != "aleator dintre marcate").sum()),
        "homeopate confirmate pe DailyMed": f"{confirmed}/{len(out)}",
        "categorii DailyMed": out.categorie_DailyMed.value_counts().to_dict(),
    }


if __name__ == "__main__":
    show("Esantion de 45 de homeopate, verificat pe DailyMed", run())

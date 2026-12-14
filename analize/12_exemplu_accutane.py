"""Demo pentru scenariul de test: "Iau Accutane. Pot lua multivitaminele Flintstones Complete?"

Nu foloseste niciun model AI: arata doar ca raspunsul EXISTA in dataset, in doua
surse diferite, si cum ar fi gasit de pasul de cautare (retrieval) dintr-un RAG.
1. prospectul Accutane (isotretinoin): fraza despre suplimentele cu vitamina A;
2. eticheta Flintstones Complete (DSLD 239522): randul cu vitamina A din Supplement Facts.

Nota: exista 5 etichete "Flintstones Complete". Folosim 239522 pentru ca are cantitatile
in text. La 256986 cantitatile lipsesc: 03_download_supplements.py citeste doar
cantitatile pentru prima marime de portie (servingSizeOrder 1), iar DSLD le are acolo
doar pentru a doua. Se intampla la foarte putine etichete (~28 fara nicio cantitate).

Ruleaza: python analize/12_exemplu_accutane.py
"""
import re

from common import as_list, drugs, show, supplements

ACCUTANE_SET_ID = "5b524a51-a16b-496e-b764-11c98c479c36"
FLINTSTONES_DSLD_ID = "239522"


def sentence_with(text, pattern):
    for sent in re.split(r"(?<=[.!?])\s+", text or ""):
        if re.search(pattern, sent, re.I):
            return sent.strip()
    return None


def run():
    d = drugs(["set_id", "drug", "brand_name", "manufacturer_name", "product_type", "effective_time",
               "drug_interactions", "dailymed_url"])
    iso = d[d.drug == "isotretinoin"]
    acc = d[d.set_id == ACCUTANE_SET_ID].iloc[0]
    s = supplements(["set_id", "brand_name", "manufacturer_name", "active_ingredient", "drug_interactions",
                     "target_groups", "dsld_url", "active_ingredients"])
    fl = s[s.set_id.astype(str) == FLINTSTONES_DSLD_ID].iloc[0]
    with_vit_a = s.active_ingredients.map(lambda v: "vitamin a" in [str(x).lower() for x in as_list(v)])
    return {
        "prospecte isotretinoin in dataset": len(iso),
        "1. MEDICAMENT": {
            "produs": f"{acc.brand_name} ({acc.manufacturer_name}), {acc.product_type}, versiune {acc.effective_time}",
            "drug_interactions, fraza despre vitamina A": sentence_with(acc.drug_interactions, r"vitamin A"),
            "sursa": acc.dailymed_url,
        },
        "2. SUPLIMENT": {
            "produs": f"{fl.brand_name} ({fl.manufacturer_name}), DSLD {fl.set_id}",
            "Supplement Facts, randul cu vitamina A": next(
                (l.strip() for l in (fl.active_ingredient or "").splitlines() if "vitamin a" in l.lower()), None),
            "grupuri tinta": fl.target_groups,
            "ce spune eticheta despre medicamente": fl.drug_interactions,
            "sursa": fl.dsld_url,
        },
        "3. CONCLUZIE": "prospectul da regula (fara suplimente cu vitamina A), eticheta da faptul "
                        "(contine vitamina A); avertismentul concret apare doar combinand cele doua surse",
        "alte suplimente cu vitamina A in dataset": int(with_vit_a.sum()),
    }


if __name__ == "__main__":
    show("Exemplu: Accutane + Flintstones Complete", run())

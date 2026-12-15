"""Titluri de sectiune ramase in textul prospectelor OTC (datasheet 6).

02_clean.py scoate titlul de la inceputul fiecarei sectiuni doar cand repeta numele
coloanei. La multe prospecte OTC, sectiunea incepe totusi cu un titlu scris cu
majuscule, de ex. purpose = "USES For the temporary relief of ..." sau
"INDICATIONS: For temporary relief of ...".

Numaram prospectele OTC la care macar o sectiune INCEPE cu un astfel de titlu.
E o limita de jos: titlurile ramase in mijlocul textului nu sunt numarate.
Nu numaram "KEEP OUT OF REACH OF CHILDREN", "ASK A DOCTOR ...", "STOP USE ...":
la acestea titlul este chiar fraza de avertizare, nu un titlu ramas.

Ruleaza: python analize/12_titluri_otc.py
"""
import re

from common import drugs, pct, show

TITLE = re.compile(r"^\s*(USE\(S\)|USES?|WARNINGS?|DIRECTIONS|OTHER INFORMATION|INACTIVE INGREDIENTS?"
                   r"|ACTIVE INGREDIENTS?|PURPOSES?|INDICATIONS)\b")
FIELDS = ["indications_and_usage", "purpose", "dosage_and_administration", "warnings",
          "storage_and_handling", "inactive_ingredient", "active_ingredient"]


def run():
    d = drugs(["product_type"] + FIELDS)
    otc = d[d.product_type == "HUMAN OTC DRUG"]
    hit = None
    per_field = {}
    for f in FIELDS:
        h = otc[f].fillna("").str.match(TITLE)
        per_field[f] = int(h.sum())
        hit = h if hit is None else hit | h
    examples = []
    for f in ["purpose", "indications_and_usage", "storage_and_handling"]:
        s = otc.loc[otc[f].fillna("").str.match(TITLE), f]
        if len(s):
            examples.append(f"{f}: {s.iloc[0][:70]}")
    return {
        "prospecte OTC": len(otc),
        "OTC cu macar o sectiune care incepe cu un titlu (limita de jos)":
            f"{int(hit.sum())} ({pct(hit.sum(), len(otc))}%)",
        "pe sectiune": per_field,
        "exemple": examples,
    }


if __name__ == "__main__":
    show("Titluri ramase in prospectele OTC", run())

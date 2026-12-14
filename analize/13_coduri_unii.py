"""Pot fi legate medicamentele de suplimente prin codul UNII? (datasheet 6: "We will match by UNII")

Aceeasi substanta are nume diferite in cele doua surse (vitamin K vs phytonadione).
Codul UNII al FDA e acelasi indiferent de nume. Scriptul masoara, pe esantioane din
arhivele brute, cat de des apare UNII in fiecare sursa si arata cateva potriviri.

Citeste data/raw (arhivele brute); dureaza ~1-2 minute.
Ruleaza: python analize/13_coduri_unii.py
"""
import collections
import json
import random
import zipfile

from common import RAW, show

FDA_ZIP = RAW / "openfda_label" / "drug-label-0014-of-0014.json.zip"
DSLD_ZIP = RAW / "dsld" / "DSLD-full-database-JSON.zip"
EXAMPLES = ["vitamin k", "vitamin a", "st. john", "fish oil"]


def run(n_dsld=4000):
    import ijson
    # openFDA: proportia prospectelor orale cu UNII
    oral = with_unii = 0
    with zipfile.ZipFile(FDA_ZIP) as z, z.open(z.namelist()[0]) as fh:
        for r in ijson.items(fh, "results.item"):
            o = r.get("openfda") or {}
            if "ORAL" in (o.get("route") or []):
                oral += 1
                with_unii += bool(o.get("unii"))

    # DSLD: proportia ingredientelor (si a formelor lor) cu UNII
    z = zipfile.ZipFile(DSLD_ZIP)
    names = [n for n in z.namelist() if n.endswith(".json")]
    random.seed(1)
    rows = rows_u = forms = forms_u = 0
    ex = collections.defaultdict(collections.Counter)

    def walk(items):
        nonlocal rows, rows_u, forms, forms_u
        for r in items or []:
            rows += 1
            rows_u += bool(r.get("uniiCode"))
            name = (r.get("name") or "").lower()
            for k in EXAMPLES:
                if name.startswith(k):
                    ex[k][f"{r.get('name')} -> {r.get('uniiCode')}"] += 1
            for f in r.get("forms") or []:
                forms += 1
                forms_u += bool(f.get("uniiCode"))
                if name.startswith("vitamin k"):
                    ex["vitamin k (forma)"][f"{f.get('name')} -> {f.get('uniiCode')}"] += 1
            walk(r.get("nestedRows"))

    for n in random.sample(names, n_dsld):
        walk(json.loads(z.read(n)).get("ingredientRows"))
    return {
        "openFDA (o arhiva): prospecte orale cu UNII": f"{with_unii}/{oral} ({round(100 * with_unii / oral, 1)}%)",
        f"DSLD ({n_dsld} etichete aleator): ingrediente cu UNII": f"{rows_u}/{rows} ({round(100 * rows_u / rows, 1)}%)",
        "DSLD: forme ('as Phytonadione') cu UNII": f"{forms_u}/{forms} ({round(100 * forms_u / forms, 1)}%)",
        "exemple (nume -> UNII)": {k: dict(v.most_common(3)) for k, v in ex.items()},
        "de retinut": "phytonadione are UNII A034SE7857 la FDA; in DSLD, Vitamin K are acelasi cod",
    }


if __name__ == "__main__":
    show("Coduri UNII", run())

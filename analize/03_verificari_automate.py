"""Verificarile automate din scripturile de curatare (datasheet 4.2; anexa, slide-urile 16-17).

1. Afiseaza rezultatul celor 6 (medicamente) si 7 (suplimente) verificari, asa cum
   le-au salvat 02_clean.py si 04_clean_supplements.py.
2. Le reface independent pe cele care se pot reface din fisierele finale:
   fiecare prospect de dinainte de comasare apare exact o data dupa.

Ruleaza: python analize/03_verificari_automate.py
"""
from common import PROCESSED, as_list, drugs, read_json, show, supplements


def recount(df, before):
    ids = list(df.set_id)
    for dup in df.duplicate_set_ids:
        ids.extend(as_list(dup))
    return {
        "randuri pastrate": len(df),
        "coduri in listele de copii": len(ids) - len(df),
        "total coduri dupa comasare": len(ids),
        "prospecte inainte de comasare": before,
        "fiecare apare exact o data": len(ids) == len(set(ids)) == before,
        "suma n_copies == inainte": int(df.n_copies.sum()) == before,
    }


def run():
    cl = read_json(PROCESSED / "cleaning_stats.json")
    scl = read_json(PROCESSED / "supplements_cleaning_stats.json")
    d = drugs(["set_id", "duplicate_set_ids", "n_copies"])
    s = supplements(["set_id", "duplicate_set_ids", "n_copies"])
    s_in_groups = int(s.loc[s.n_copies > 1, "n_copies"].sum())
    return {
        "medicamente: verificari salvate de 02_clean.py": cl["F_checks"],
        "suplimente: verificari salvate de 04_clean_supplements.py": scl["F_checks"],
        "refacut independent: medicamente": recount(d, cl["B_rows_after"]),
        "refacut independent: suplimente": recount(s, scl["B_rows_after"]),
        "suplimente: etichete in grupuri de copii (verificarea 7 le ia pe toate, nu 2.000)": s_in_groups,
    }


if __name__ == "__main__":
    show("Verificari automate", run())

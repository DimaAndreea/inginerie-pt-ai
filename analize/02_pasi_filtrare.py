"""Pasii de filtrare si curatare (graficele de pe slide-urile 9-10, datasheet 2.6).

Citeste statisticile salvate de scripturile 01-04 si verifica daca cifrele se
leaga intre ele (ce intra = ce iese + ce s-a scos).

Ruleaza: python analize/02_pasi_filtrare.py
"""
from common import INTERIM, PROCESSED, read_json, show


def run():
    dl = read_json(INTERIM / "download_stats.json")["counts"]
    cl = read_json(PROCESSED / "cleaning_stats.json")
    sdl = read_json(INTERIM / "supplements_download_stats.json")["counts"]
    scl = read_json(PROCESSED / "supplements_cleaning_stats.json")

    drug_steps = {
        "toata baza openFDA": dl["0_total_in_openfda"],
        "- fara metadate openFDA": -dl["1_removed_no_product_type"],
        "- neumane": -dl["2_removed_not_human_drug"],
        "= cu metadate, uz uman": dl["0_total_in_openfda"] - dl["1_removed_no_product_type"]
                                  - dl["2_removed_not_human_drug"],
        "- neorale": -dl["3_removed_not_oral"],
        "= administrare orala": dl["5_kept"],
        "- fara text pentru pacient": -cl["B_removed_empty"],
        "= cu informatii pt. pacient": cl["B_rows_after"],
        "- copii identice comasate": -cl["D_rows_merged_away"],
        "= final": cl["D_rows_after"],
    }
    supp_steps = {
        "toata baza DSLD": sdl["0_total_in_dsld"],
        "- retrase de pe piata": -sdl["1_removed_off_market"],
        "- fara Supplement Facts": -sdl["2_removed_no_supplement_facts"],
        "= pe piata, cu Supplement Facts": sdl["4_kept"],
        "- fara text": -scl["B_removed_empty"],
        "= cu informatii utile": scl["B_rows_after"],
        "- copii identice comasate": -scl["D_rows_merged_away"],
        "= final": scl["D_rows_after"],
    }
    checks = {
        "medicamente: 262.909 - scoase = 43.311":
            dl["0_total_in_openfda"] - dl["1_removed_no_product_type"] - dl["2_removed_not_human_drug"]
            - dl["3_removed_not_oral"] == dl["5_kept"],
        "medicamente: 43.311 - goale = 42.370": dl["5_kept"] - cl["B_removed_empty"] == cl["B_rows_after"],
        "medicamente: 42.370 - copii = 30.653": cl["B_rows_after"] - cl["D_rows_merged_away"] == cl["D_rows_after"],
        "suplimente: 214.780 - scoase = 121.949":
            sdl["0_total_in_dsld"] - sdl["1_removed_off_market"] - sdl["2_removed_no_supplement_facts"]
            == sdl["4_kept"],
        "suplimente: 121.949 - copii = 121.307": scl["B_rows_after"] - scl["D_rows_merged_away"] == scl["D_rows_after"],
    }
    return {
        "medicamente": drug_steps,
        "suplimente": supp_steps,
        "grupuri de copii: medicamente / suplimente": f"{cl['D_duplicate_groups']} / {scl['D_duplicate_groups']}",
        "cifrele se leaga": {k: "OK" if v else "DIFERIT" for k, v in checks.items()},
    }


if __name__ == "__main__":
    show("Pasi de filtrare", run())

"""Ce procent din prospecte / etichete are fiecare sectiune (anexa, slide-urile 14-15).

Rx si OTC sunt aratate separat: au formate diferite (ex. contraindicatiile sunt
in `contraindications` la Rx si in `do_not_use` la OTC).
Scrie tabelul complet (32 de sectiuni) in rezultate/acoperire_sectiuni.csv.

Ruleaza: python analize/11_acoperire_sectiuni.py
"""
import pandas as pd

from common import RESULTS, TEXT_FIELDS, drugs, show, supplements


def run():
    d = drugs(TEXT_FIELDS + ["product_type"])
    s = supplements(TEXT_FIELDS)
    rx = d[d.product_type.str.contains("PRESCRIPTION")]
    otc = d[d.product_type.str.contains("OTC")]
    table = pd.DataFrame({
        "Rx %": [round(100 * rx[f].notna().mean(), 1) for f in TEXT_FIELDS],
        "OTC %": [round(100 * otc[f].notna().mean(), 1) for f in TEXT_FIELDS],
        "suplimente %": [round(100 * s[f].notna().mean(), 1) for f in TEXT_FIELDS],
    }, index=TEXT_FIELDS).sort_values("Rx %", ascending=False)
    RESULTS.mkdir(exist_ok=True)
    table.to_csv(RESULTS / "acoperire_sectiuni.csv", encoding="utf-8-sig")
    pairs = ["contraindications", "do_not_use", "drug_interactions", "ask_doctor_or_pharmacist",
             "warnings_and_cautions", "warnings", "indications_and_usage"]
    return {
        "perechi Rx / OTC (%)": {f: f"Rx {table.loc[f, 'Rx %']} / OTC {table.loc[f, 'OTC %']} / "
                                    f"supl. {table.loc[f, 'suplimente %']}" for f in pairs},
        "sectiuni completate la suplimente (din 32)": int((table["suplimente %"] > 0).sum()),
        "tabel complet": "rezultate/acoperire_sectiuni.csv",
    }


if __name__ == "__main__":
    show("Acoperirea sectiunilor", run())

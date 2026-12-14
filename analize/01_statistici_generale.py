"""Statistici generale ale setului final (datasheet 2.2, 2.3, 3.4; slide-urile 9-10).

Ruleaza: python analize/01_statistici_generale.py
"""
import pandas as pd

from common import ALL_FILE, flag, pct, show


def run():
    a = pd.read_parquet(ALL_FILE)
    dr = a[a.source == "openfda_drug_label"]
    sp = a[a.source == "nih_dsld"]
    homeo = flag(dr.is_homeopathic)
    rx = dr.product_type.str.contains("PRESCRIPTION")
    otc = dr.product_type.str.contains("OTC")
    n = len(a)

    by_type = {
        "Rx (fara homeopate)": int((rx & ~homeo).sum()),
        "Rx homeopate": int((rx & homeo).sum()),
        "OTC (fara homeopate)": int((otc & ~homeo).sum()),
        "OTC homeopate": int((otc & homeo).sum()),
        "suplimente": len(sp),
        "total": n,
    }
    yd = dr.effective_time.astype(str).str[:4]
    ys = sp.effective_time.astype(str).str[:4]
    non_homeo = dr[~homeo]
    return {
        "randuri": n,
        "coloane": a.shape[1],
        "set_id unic": bool(a.set_id.is_unique),
        "pe tip (2.2)": {k: f"{v} ({pct(v, n, 2)}%)" for k, v in by_type.items()},
        "medicamente": len(dr),
        "Rx total / OTC total": f"{int(rx.sum())} / {int(otc.sum())}",
        "homeopate (medicamente)": f"{int(homeo.sum())} ({pct(homeo.sum(), len(dr))}%)",
        "medicamente fara homeopate": len(non_homeo),
        "valori drug distincte (cu / fara homeopate)": f"{dr.drug.nunique()} / {non_homeo.drug.nunique()}",
        "combinatii: medicamente / suplimente": f"{pct(flag(dr.is_combination).sum(), len(dr))}% / "
                                                f"{pct(flag(sp.is_combination).sum(), len(sp))}%",
        "lungime mediana (caractere): medicamente / suplimente":
            f"{int(dr.total_chars.median())} / {int(sp.total_chars.median())}",
        "flag_very_long: medicamente / suplimente":
            f"{int(flag(dr.flag_very_long).sum())} / {int(flag(sp.flag_very_long).sum())}",
        "flag_few_sections: medicamente / suplimente":
            f"{int(flag(dr.flag_few_sections).sum())} / {int(flag(sp.flag_few_sections).sum())}",
        "ani medicamente": f"{yd.min()}-{yd.max()}, {pct((yd >= '2024').sum(), len(yd))}% din 2024 incoace",
        "ani suplimente": f"{ys.min()}-{ys.max()}, {pct((ys >= '2020').sum(), len(ys))}% din 2020 incoace",
        "suplimente % din total": f"{pct(len(sp), n)}%",
    }


if __name__ == "__main__":
    show("Statistici generale", run())

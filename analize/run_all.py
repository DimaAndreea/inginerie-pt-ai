"""Ruleaza toate analizele si compara cifrele cu cele din datasheet si prezentare.

Scrie:
- rezultate/cifre.json   toate rezultatele, pe script
- rezultate/raport.md    tabel: cifra din datasheet vs cifra calculata acum (OK / DIFERIT)

Ruleaza: python analize/run_all.py          (fara scripturile care citesc arhivele brute)
         python analize/run_all.py --full   (include 13_coduri_unii.py)
"""
import importlib.util
import json
import sys
import time
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import RESULTS  # noqa: E402

SCRIPTS = ["01_statistici_generale", "02_pasi_filtrare", "03_verificari_automate", "04_aproape_duplicate",
           "05_homeopate", "06_esantion_homeopate", "07_prospecte_fara_metadate", "08_rx_fara_interactiuni",
           "09_trimiteri_ramase", "10_suplimente", "11_acoperire_sectiuni", "12_exemplu_accutane"]
SLOW = ["13_coduri_unii"]

# Cifrele scrise in datasheet (v10) si in prezentarea de 16 dec.: (unde, ce, script, cheie, valoare asteptata).
# Comparatia se face pe textul rezultatului: valoarea asteptata trebuie sa apara in el.
EXPECTED = [
    ("2.2", "total randuri", "01_statistici_generale", "randuri", "151960"),
    ("2.2", "Rx fara homeopate", "01_statistici_generale", "pe tip (2.2)", "15581"),
    ("2.2", "Rx homeopate", "01_statistici_generale", "pe tip (2.2)", "130 "),
    ("2.2", "OTC fara homeopate", "01_statistici_generale", "pe tip (2.2)", "9045"),
    ("2.2", "OTC homeopate", "01_statistici_generale", "pe tip (2.2)", "5897"),
    ("2.2", "suplimente", "01_statistici_generale", "pe tip (2.2)", "121307"),
    ("2.3", "84 de coloane", "01_statistici_generale", "coloane", "84"),
    ("slide 9", "24.626 fara homeopate", "01_statistici_generale", "medicamente fara homeopate", "24626"),
    ("3.4", "71% suplimente din 2020", "01_statistici_generale", "ani suplimente", "70.5%"),
    ("2.6 / slide 9", "181.836 fara metadate", "02_pasi_filtrare", "medicamente", "-181836"),
    ("2.6 / slide 7", "941 goale", "02_pasi_filtrare", "medicamente", "-941"),
    ("2.5 / slide 7", "11.717 copii medicamente", "02_pasi_filtrare", "medicamente", "-11717"),
    ("2.6", "92.821 retrase", "02_pasi_filtrare", "suplimente", "-92821"),
    ("2.5 / slide 8", "642 copii suplimente", "02_pasi_filtrare", "suplimente", "-642"),
    ("slide 8", "502 grupuri", "02_pasi_filtrare", "grupuri de copii: medicamente / suplimente", "/ 502"),
    ("4.2 / slide 17", "1.144 etichete in grupuri", "03_verificari_automate",
     "suplimente: etichete in grupuri de copii (verificarea 7 le ia pe toate, nu 2.000)", "1144"),
    ("6 / slide 12", "~9.700 aproape-duplicate", "04_aproape_duplicate",
     "varianta corecta (warnings + warnings_and_cautions)", "97xx (~9.700)"),
    ("6 / slide 9", "6.027 homeopate", "05_homeopate", "marcate homeopate", "6027"),
    ("6", "limita de sus homeopate nemarcate ~280", "05_homeopate",
     "  limita de sus: + 'dissolve' / 'under the tongue'", "28"),
    ("6", "limita de jos homeopate nemarcate ~150", "05_homeopate",
     "  limita de jos: substanta nu apare la prospecte obisnuite", "15"),
    ("6 / slide 12", "~30.800 prospecte orale fara metadate", "07_prospecte_fara_metadate",
     "unice (fara copii identice)", "308"),
    ("6 / slide 12", "2.196 Rx fara drug_interactions", "08_rx_fara_interactiuni", "Rx fara drug_interactions", "2196"),
    ("6", "1.223 au interactiunile in precautions", "08_rx_fara_interactiuni",
     "  in precautions scrie despre interactiuni ('interact')", "1223"),
    ("6", "3.873 prospecte cu trimiteri ramase", "09_trimiteri_ramase", "oricare dintre ele", "3873"),
    ("6 / slide 8", "7,8% numesc un medicament", "10_suplimente", "numesc un medicament sau o clasa", "7.75%"),
    ("slide 8", "47% mentioneaza medicamente", "10_suplimente", "mentioneaza medicamente (generic)", "57373"),
    ("slide 8", "3.911 anticoagulante", "10_suplimente", "clasele cele mai numite", "3911"),
    ("6 / slide 12", "sodiu 15.524", "10_suplimente", "sodiu in lista de substante active", "15524"),
    ("6", "~200-300 suplimente pentru piele / aromaterapie", "10_suplimente",
     "instructiuni pentru piele / aromaterapie (nu sunt orale)", "2"),
]


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    names = SCRIPTS + (SLOW if "--full" in sys.argv else [])
    results = {}
    for name in names:
        t = time.time()
        print(f"... {name}", flush=True)
        results[name] = load(name).run()
        print(f"    gata in {time.time() - t:.0f} s", flush=True)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "cifre.json").write_text(json.dumps(results, ensure_ascii=False, indent=1, default=str),
                                        encoding="utf-8")

    lines = [f"# Cifre verificate ({date.today()})", "",
             "Generat de `analize/run_all.py`. Fiecare rand: cifra din datasheet / prezentare si ce "
             "calculeaza acum scriptul indicat.", "",
             "| Unde | Ce | Asteptat | Calculat acum | Script | |", "|---|---|---|---|---|---|"]
    bad = 0
    for where, what, script, key, expected in EXPECTED:
        if script not in results:
            continue
        got = results[script].get(key)
        text = json.dumps(got, ensure_ascii=False, default=str).replace(",", "")
        ok = expected.replace(",", "") in text
        bad += not ok
        shown = text if len(text) < 90 else text[:87] + "..."
        lines.append(f"| {where} | {what} | `{expected.strip()}` | {shown} | `{script}.py` | "
                     f"{'OK' if ok else '**DIFERIT**'} |")
    lines += ["", f"**{len(EXPECTED) - bad} OK, {bad} diferite.**", ""]
    (RESULTS / "raport.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

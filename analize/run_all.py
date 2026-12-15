"""Ruleaza toate analizele si compara cifrele cu cele din datasheet.

Scrie:
- rezultate/cifre.json   toate rezultatele, pe script
- rezultate/raport.md    tabel: cifra din datasheet vs cifra calculata acum (OK / DIFERIT)

Ruleaza: python analize/run_all.py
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
           "09_trimiteri_ramase", "10_suplimente", "11_acoperire_sectiuni", "12_titluri_otc"]

# Cifrele din datasheet: (sectiune, ce, script, cheie din rezultat, valoare asteptata).
# Comparatia se face pe textul rezultatului: valoarea asteptata trebuie sa apara in el.
EXPECTED = [
    ("2.2", "total randuri", "01_statistici_generale", "randuri", "151960"),
    ("2.2", "Rx fara homeopate", "01_statistici_generale", "pe tip (2.2)", "15581"),
    ("2.2", "Rx homeopate", "01_statistici_generale", "pe tip (2.2)", "130 "),
    ("2.2", "OTC fara homeopate", "01_statistici_generale", "pe tip (2.2)", "9045"),
    ("2.2", "OTC homeopate", "01_statistici_generale", "pe tip (2.2)", "5897"),
    ("2.2", "suplimente", "01_statistici_generale", "pe tip (2.2)", "121307"),
    ("2.3", "84 de coloane", "01_statistici_generale", "coloane", "84"),
    ("3.4", "~70% din suplimente din 2020 incoace", "01_statistici_generale", "ani suplimente", "70.5%"),
    ("2.6", "181.836 fara metadate openFDA", "02_pasi_filtrare", "medicamente", "-181836"),
    ("2.6", "941 fara informatii pentru pacient", "02_pasi_filtrare", "medicamente", "-941"),
    ("2.5", "11.717 copii comasate (medicamente)", "02_pasi_filtrare", "medicamente", "-11717"),
    ("2.6", "92.821 suplimente retrase", "02_pasi_filtrare", "suplimente", "-92821"),
    ("2.5", "642 copii comasate (suplimente)", "02_pasi_filtrare", "suplimente", "-642"),
    ("4.2", "1.144 etichete in grupuri de copii", "03_verificari_automate",
     "suplimente: etichete in grupuri de copii (verificarea 7 le ia pe toate, nu 2.000)", "1144"),
    ("4.2", "45 de homeopate marcate, toate confirmate pe DailyMed", "06_esantion_homeopate",
     "homeopate confirmate pe DailyMed", "45/45"),
    ("6", "~9.100 aproape-duplicate", "04_aproape_duplicate", "aproape-duplicate", "9073"),
    ("6", "6.027 homeopate marcate", "05_homeopate", "marcate homeopate", "6027"),
    ("4.2 / 6", "~315 homeopate cu dilutie scrisa cu litera mica", "05_homeopate",
     "A. NEmarcate cu dilutie scrisa cu litera mica (6x, 30c)", "316"),
    ("6", "~450-540 homeopate nemarcate", "05_homeopate", "total nemarcate A + B (fara dubluri)", "455-536"),
    ("6", "~30.800 prospecte orale fara metadate", "07_prospecte_fara_metadate",
     "unice (fara copii identice)", "308"),
    ("6", "2.196 Rx fara drug_interactions", "08_rx_fara_interactiuni", "Rx fara drug_interactions", "2196"),
    ("6", "1.223 au interactiunile in precautions", "08_rx_fara_interactiuni",
     "  in precautions scrie despre interactiuni ('interact')", "1223"),
    ("6", "3.873 prospecte cu trimiteri ramase", "09_trimiteri_ramase", "oricare dintre ele", "3873"),
    ("6", "7,8% numesc un medicament sau o clasa", "10_suplimente", "numesc un medicament sau o clasa", "7.75%"),
    ("6", "sodiu in lista de substante active: 15.524", "10_suplimente",
     "sodiu in lista de substante active", "15524"),
    ("6", "282 de suplimente pentru piele / aromaterapie", "10_suplimente",
     "instructiuni pentru piele / aromaterapie (nu sunt orale)", "282"),
    ("6", "cel putin ~1.300 OTC cu titluri ramase (8,6%)", "12_titluri_otc",
     "OTC cu macar o sectiune care incepe cu un titlu (limita de jos)", "1289"),
]


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    names = SCRIPTS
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
             "Generat de `analize/run_all.py`. Fiecare rand: cifra din datasheet si ce "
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

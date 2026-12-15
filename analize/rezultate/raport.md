# Cifre verificate (2026-12-15)

Generat de `analize/run_all.py`. Fiecare rand: cifra din datasheet si ce calculeaza acum scriptul indicat.

| Unde | Ce | Asteptat | Calculat acum | Script | |
|---|---|---|---|---|---|
| 2.2 | total randuri | `151960` | 151960 | `01_statistici_generale.py` | OK |
| 2.2 | Rx fara homeopate | `15581` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | Rx homeopate | `130` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | OTC fara homeopate | `9045` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | OTC homeopate | `5897` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | suplimente | `121307` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.3 | 84 de coloane | `84` | 84 | `01_statistici_generale.py` | OK |
| 3.4 | ~70% din suplimente din 2020 incoace | `70.5%` | "2011-2025 70.5% din 2020 incoace" | `01_statistici_generale.py` | OK |
| 2.6 | 181.836 fara metadate openFDA | `-181836` | {"toata baza openFDA": 262909 "- fara metadate openFDA": -181836 "- neumane": -18 "= cu... | `02_pasi_filtrare.py` | OK |
| 2.6 | 941 fara informatii pentru pacient | `-941` | {"toata baza openFDA": 262909 "- fara metadate openFDA": -181836 "- neumane": -18 "= cu... | `02_pasi_filtrare.py` | OK |
| 2.5 | 11.717 copii comasate (medicamente) | `-11717` | {"toata baza openFDA": 262909 "- fara metadate openFDA": -181836 "- neumane": -18 "= cu... | `02_pasi_filtrare.py` | OK |
| 2.6 | 92.821 suplimente retrase | `-92821` | {"toata baza DSLD": 214780 "- retrase de pe piata": -92821 "- fara Supplement Facts": -... | `02_pasi_filtrare.py` | OK |
| 2.5 | 642 copii comasate (suplimente) | `-642` | {"toata baza DSLD": 214780 "- retrase de pe piata": -92821 "- fara Supplement Facts": -... | `02_pasi_filtrare.py` | OK |
| 4.2 | 1.144 etichete in grupuri de copii | `1144` | 1144 | `03_verificari_automate.py` | OK |
| 4.2 | 45 de homeopate marcate, toate confirmate pe DailyMed | `45/45` | "45/45" | `06_esantion_homeopate.py` | OK |
| 6 | ~9.100 aproape-duplicate | `9073` | {"prospecte in grupuri": 13141 "grupuri": 4068 "copii in plus": 9073} | `04_aproape_duplicate.py` | OK |
| 6 | 6.027 homeopate marcate | `6027` | "6027 (19.7% din medicamente)" | `05_homeopate.py` | OK |
| 4.2 / 6 | ~315 homeopate cu dilutie scrisa cu litera mica | `316` | 316 | `05_homeopate.py` | OK |
| 6 | ~450-540 homeopate nemarcate | `455-536` | "455-536" | `05_homeopate.py` | OK |
| 6 | ~30.800 prospecte orale fara metadate | `308` | 30819 | `07_prospecte_fara_metadate.py` | OK |
| 6 | 2.196 Rx fara drug_interactions | `2196` | 2196 | `08_rx_fara_interactiuni.py` | OK |
| 6 | 1.223 au interactiunile in precautions | `1223` | 1223 | `08_rx_fara_interactiuni.py` | OK |
| 6 | 3.873 prospecte cu trimiteri ramase | `3873` | "3873 prospecte (12.6%)" | `09_trimiteri_ramase.py` | OK |
| 6 | 7,8% numesc un medicament sau o clasa | `7.75%` | "9403 (7.75%)" | `10_suplimente.py` | OK |
| 6 | sodiu in lista de substante active: 15.524 | `15524` | 15524 | `10_suplimente.py` | OK |
| 6 | 282 de suplimente pentru piele / aromaterapie | `282` | 282 | `10_suplimente.py` | OK |
| 6 | cel putin ~1.300 OTC cu titluri ramase (8,6%) | `1289` | "1289 (8.6%)" | `12_titluri_otc.py` | OK |

**27 OK, 0 diferite.**

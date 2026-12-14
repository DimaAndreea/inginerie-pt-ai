# Cifre verificate (2026-12-14)

Generat de `analize/run_all.py`. Fiecare rand: cifra din datasheet / prezentare si ce calculeaza acum scriptul indicat.

| Unde | Ce | Asteptat | Calculat acum | Script | |
|---|---|---|---|---|---|
| 2.2 | total randuri | `151960` | 151960 | `01_statistici_generale.py` | OK |
| 2.2 | Rx fara homeopate | `15581` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | Rx homeopate | `130` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | OTC fara homeopate | `9045` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | OTC homeopate | `5897` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.2 | suplimente | `121307` | {"Rx (fara homeopate)": "15581 (10.25%)" "Rx homeopate": "130 (0.09%)" "OTC (fara homeo... | `01_statistici_generale.py` | OK |
| 2.3 | 84 de coloane | `84` | 84 | `01_statistici_generale.py` | OK |
| slide 9 | 24.626 fara homeopate | `24626` | 24626 | `01_statistici_generale.py` | OK |
| 3.4 | 71% suplimente din 2020 | `70.5%` | "2011-2025 70.5% din 2020 incoace" | `01_statistici_generale.py` | OK |
| 2.6 / slide 9 | 181.836 fara metadate | `-181836` | {"toata baza openFDA": 262909 "- fara metadate openFDA": -181836 "- neumane": -18 "= cu... | `02_pasi_filtrare.py` | OK |
| 2.6 / slide 7 | 941 goale | `-941` | {"toata baza openFDA": 262909 "- fara metadate openFDA": -181836 "- neumane": -18 "= cu... | `02_pasi_filtrare.py` | OK |
| 2.5 / slide 7 | 11.717 copii medicamente | `-11717` | {"toata baza openFDA": 262909 "- fara metadate openFDA": -181836 "- neumane": -18 "= cu... | `02_pasi_filtrare.py` | OK |
| 2.6 | 92.821 retrase | `-92821` | {"toata baza DSLD": 214780 "- retrase de pe piata": -92821 "- fara Supplement Facts": -... | `02_pasi_filtrare.py` | OK |
| 2.5 / slide 8 | 642 copii suplimente | `-642` | {"toata baza DSLD": 214780 "- retrase de pe piata": -92821 "- fara Supplement Facts": -... | `02_pasi_filtrare.py` | OK |
| slide 8 | 502 grupuri | `/ 502` | "4441 / 502" | `02_pasi_filtrare.py` | OK |
| 4.2 / slide 17 | 1.144 etichete in grupuri | `1144` | 1144 | `03_verificari_automate.py` | OK |
| 6 / slide 12 | ~9.700 aproape-duplicate | `97xx (~9.700)` | {"prospecte in grupuri": 13141 "grupuri": 4068 "copii in plus": 9073} | `04_aproape_duplicate.py` | **DIFERIT** |
| 6 / slide 9 | 6.027 homeopate | `6027` | "6027 (19.7% din medicamente)" | `05_homeopate.py` | OK |
| 6 | limita de sus homeopate nemarcate ~280 | `28` | 281 | `05_homeopate.py` | OK |
| 6 | limita de jos homeopate nemarcate ~150 | `15` | 155 | `05_homeopate.py` | OK |
| 6 / slide 12 | ~30.800 prospecte orale fara metadate | `308` | 30819 | `07_prospecte_fara_metadate.py` | OK |
| 6 / slide 12 | 2.196 Rx fara drug_interactions | `2196` | 2196 | `08_rx_fara_interactiuni.py` | OK |
| 6 | 1.223 au interactiunile in precautions | `1223` | 1223 | `08_rx_fara_interactiuni.py` | OK |
| 6 | 3.873 prospecte cu trimiteri ramase | `3873` | "3873 prospecte (12.6%)" | `09_trimiteri_ramase.py` | OK |
| 6 / slide 8 | 7,8% numesc un medicament | `7.75%` | "9403 (7.75%)" | `10_suplimente.py` | OK |
| slide 8 | 47% mentioneaza medicamente | `57373` | "57373 (47.3%)" | `10_suplimente.py` | OK |
| slide 8 | 3.911 anticoagulante | `3911` | {"warfarin / anticoagulants": "3911 (3.2%)" "MAO inhibitors": "2202 (1.8%)" "stimulants... | `10_suplimente.py` | OK |
| 6 / slide 12 | sodiu 15.524 | `15524` | 15524 | `10_suplimente.py` | OK |
| 6 | ~200-300 suplimente pentru piele / aromaterapie | `2` | 282 | `10_suplimente.py` | OK |

**28 OK, 1 diferite.**

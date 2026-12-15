# Analize și verificări

Scripturi care **calculează din nou cifrele din datasheet** pornind de la datele curățate.
Doar citesc datele din `data/`; nu modifică nimic și nu ating scripturile din `scripts/`.

```bash
python analize/run_all.py          # toate analizele (~2 min) + raportul de comparație
python analize/05_homeopate.py     # oricare script se poate rula și singur
```

Scripturile au nevoie de fișierele din `data/processed/` (create de `scripts/01`–`04` sau descărcate
de pe Hugging Face). `06` are nevoie și de internet (DailyMed).

Rezultatele ajung în `analize/rezultate/`:

| Fișier | Ce conține |
|---|---|
| `raport.md` | fiecare cifră din datasheet, comparată cu ce calculează scriptul acum (OK / DIFERIT) |
| `cifre.json` | toate rezultatele, pe script |
| `acoperire_sectiuni.csv` | procentul de prospecte / etichete care au fiecare dintre cele 32 de secțiuni (Rx, OTC, suplimente) |
| `verificare_homeopate_45.csv` | cele 45 de prospecte marcate homeopate din 4.2, cu categoria lor oficială de pe DailyMed |

## Ce script susține ce cifră

| Script | Ce calculează | Datasheet |
|---|---|---|
| `01_statistici_generale.py` | numărul de rânduri pe tip, coloane, ani, combinații, lungimi | 2.2, 2.3, 3.4 |
| `02_pasi_filtrare.py` | pașii de filtrare și curățare; verifică dacă cifrele se leagă (262.909 → 30.653; 214.780 → 121.307) | 2.5, 2.6 |
| `03_verificari_automate.py` | rezultatul celor 6 + 7 verificări automate și refacerea independentă a primei verificări | 4.2 |
| `04_aproape_duplicate.py` | aproape-duplicate rămase: 9.073 | 6 |
| `05_homeopate.py` | homeopate marcate (6.027) și nemarcate: 316 cu diluția scrisă cu literă mică, 455–536 în total | 4.2, 6 |
| `06_esantion_homeopate.py` | 45 de prospecte marcate homeopate, verificate pe DailyMed: 45/45 | 4.2 |
| `07_prospecte_fara_metadate.py` | prospecte orale pierdute fiindcă nu au metadate openFDA (~30.800) | 6 |
| `08_rx_fara_interactiuni.py` | Rx fără `drug_interactions` (2.196) și unde sunt totuși interacțiunile (1.223 în `precautions`) | 6 |
| `09_trimiteri_ramase.py` | trimiteri la capitole rămase în text, ex. „( 4, 8.7 )” (3.873) | 4.1, 6 |
| `10_suplimente.py` | mențiuni de medicamente (47%, 7,8%), clase numite, sodiu, suplimente care nu sunt orale | 6 |
| `11_acoperire_sectiuni.py` | ce secțiuni au Rx, OTC și suplimentele | 2.1, 6 |
| `12_titluri_otc.py` | prospecte OTC la care o secțiune începe cu un titlu rămas („USES”, „DIRECTIONS”): cel puțin 1.289 (8,6%) | 6 |

Verificarea celor 50 de prospecte comparate cu DailyMed (4.2) este în
`verificare_manuala/compare_dailymed.py`.

## Note despre metodă

**Estimări.** ~30.800 (prospecte fără metadate) și intervalul 455–536 (homeopate nemarcate) vin din
reguli pe text. Fiecare script descrie exact regulile folosite; rezultatele lor nu au fost verificate
una câte una.

**Cantități lipsă la câteva suplimente.** La ~28 de etichete, textul Supplement Facts nu are nicio
cantitate (ex. DSLD 256986). `03_download_supplements.py` citește doar cantitățile pentru prima mărime
de porție (`servingSizeOrder` 1), iar DSLD le are, la aceste etichete, doar pentru a doua.

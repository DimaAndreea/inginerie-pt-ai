# Analize și verificări

Scripturi care **refac și verifică** cifrele din datasheet și din prezentarea de 16 decembrie.
Doar citesc datele din `data/`; nu modifică nimic și nu ating scripturile din `scripts/`.

```bash
python analize/run_all.py          # toate analizele (~2 min) + raportul de comparație
python analize/run_all.py --full   # + 13_coduri_unii.py (citește arhivele brute)
python analize/05_homeopate.py     # oricare script se poate rula și singur
```

Rezultatele ajung în `analize/rezultate/`:

| Fișier | Ce conține |
|---|---|
| `raport.md` | fiecare cifră din datasheet / prezentare, comparată cu ce calculează scriptul acum (OK / DIFERIT) |
| `cifre.json` | toate rezultatele, pe script |
| `acoperire_sectiuni.csv` | procentul de prospecte / etichete care au fiecare dintre cele 32 de secțiuni (Rx, OTC, suplimente) |
| `verificare_homeopate_45.csv` | 45 de prospecte marcate homeopate, de verificat de mână (vezi mai jos) |

## Ce script susține ce cifră

| Script | Ce calculează | Unde apare |
|---|---|---|
| `01_statistici_generale.py` | numărul de rânduri pe tip, coloane, ani, combinații, lungimi | datasheet 2.2, 2.3, 3.4; slide-urile 9–10 |
| `02_pasi_filtrare.py` | pașii de filtrare și curățare, verifică dacă cifrele se leagă (262.909 → 30.653; 214.780 → 121.307) | datasheet 2.6; graficele de pe slide-urile 9–10 |
| `03_verificari_automate.py` | rezultatul celor 6 + 7 verificări automate și refacerea independentă a primei verificări | datasheet 4.2; slide-urile 16–17 |
| `04_aproape_duplicate.py` | aproape-duplicate rămase (două variante, vezi mai jos) | datasheet 6; slide 12 |
| `05_homeopate.py` | homeopate marcate (6.027) și estimarea celor nemarcate (155–281) | datasheet 6; slide 12 |
| `06_esantion_homeopate.py` | eșantionul de 45 de homeopate, pentru verificare manuală | datasheet 4.2 |
| `07_prospecte_fara_metadate.py` | prospecte orale pierdute fiindcă nu au metadate openFDA (~30.800) | datasheet 6; slide 12 |
| `08_rx_fara_interactiuni.py` | Rx fără `drug_interactions` (2.196) și unde sunt totuși interacțiunile (1.223 în `precautions`) | datasheet 6; slide 12 |
| `09_trimiteri_ramase.py` | trimiteri la capitole rămase în text, ex. „( 4, 8.7 )” (3.873) | datasheet 4.1, 6 |
| `10_suplimente.py` | mențiuni de medicamente (47%, 7,8%), clase numite, sodiu, calorii, suplimente care nu sunt orale | datasheet 6; slide 8 |
| `11_acoperire_sectiuni.py` | ce secțiuni au Rx, OTC și suplimentele | anexa, slide-urile 14–15 |
| `12_exemplu_accutane.py` | demo fără AI pentru scenariul de test: prospectul Accutane + eticheta Flintstones Complete | slide 11 (scenariul de test) |
| `13_coduri_unii.py` | cât de des au medicamentele și suplimentele codul UNII (pentru potrivirea între surse) | datasheet 6 („We will match by UNII”) |

## De știut

**Aproape-duplicate: ~9.700 sau ~9.100?** Cifra din datasheet și prezentare (~9.700) compară doar
coloana `warnings`. Prospectele Rx au însă avertismentele în `warnings_and_cautions`, așa că la ele
avertismentele nu erau comparate deloc. Cu ambele coloane rezultă **9.073**. `04_aproape_duplicate.py`
le calculează pe amândouă (9.739 și 9.073). E singura cifră marcată DIFERIT în raport.

**Cele 45 de homeopate „verificate de mână”.** Pe 12 decembrie aceste 45 de prospecte (30 alese
aleator dintre cele marcate + 15 dintre cele marcate doar prin diluție) au fost citite de asistentul
AI (Claude), după numele substanțelor și începutul listei de ingrediente. **Nu au fost verificate de
un om și nici comparate cu DailyMed.** `06_esantion_homeopate.py` scoate exact aceleași 45, cu link
DailyMed. Ca verificarea să fie reală, un membru al echipei completează coloanele `e_homeopat` și
`verificat_de` din `rezultate/verificare_homeopate_45.csv`.

**Estimări, nu cifre verificate.** ~30.800 (prospecte fără metadate) și 155–281 (homeopate nemarcate)
vin din reguli pe text. Scripturile arată exact regulile; nimeni nu a verificat rezultatele de mână.

**Cantități lipsă la câteva suplimente.** La ~28 de etichete, textul Supplement Facts nu are nicio
cantitate (ex. DSLD 256986, una dintre etichetele Flintstones Complete).
`03_download_supplements.py` citește doar cantitățile pentru prima mărime de porție
(`servingSizeOrder` 1), iar DSLD le are doar pentru a doua. De aceea exemplul folosește eticheta
239522, care are cantitățile.

# Raport de colectare și curățare a datelor

**Versiunea 1.1** (decembrie 2026). Diferențele față de v1.0 (prezentată pe 11 noiembrie) sunt marcate cu *v1.1*.

Snapshot openFDA din **2026-11-06**, descărcat pe **2026-11-08**.
Toate cifrele de mai jos sunt generate automat de scripturi (`data/processed/cleaning_stats.json`).

| | Prospecte |
|---|---|
| Toată baza openFDA Drug Label | 262.909 |
| Medicamente umane (Rx + OTC) | 81.055 |
| … cu administrare orală | 43.311 |
| … cu cel puțin o secțiune utilă pentru pacient | 42.370 |
| **Set final, fără duplicate** | **30.653** (15.711 Rx + 14.942 OTC) |
| … din care produse homeopate (marcate, nu șterse) | 6.027 |
| **… fără homeopate** | **24.626** (15.581 Rx + 9.045 OTC) |
| Substanțe / combinații distincte | 5.002 cu homeopate; **1.753 fără** (24% din prospecte sunt combinații) |

![Pâlnia de filtrare](figures/01_funnel.png)

---

## 1. Colectare: `scripts/01_download.py`

- **Sursa:** openFDA *Drug Product Labeling*, arhiva completă (14 fișiere .zip, ~1,8 GB),
  listată în manifestul `https://api.fda.gov/download.json`. Sunt aceleași documente SPL
  (*Structured Product Labeling*) publicate pe DailyMed (NLM). Licență: domeniu public (CC0).
- **Metoda:** descărcare completă prin API-ul oficial + parsare JSON, nu web scraping. Am ales
  arhiva completă în locul căutărilor per medicament pentru că o căutare întoarce maximum
  25 de rezultate, iar așa nu pierdem niciun prospect.
- **Filtre:**

  | Filtru | Prospecte eliminate | Motiv |
  |---|---|---|
  | fără `product_type` în blocul `openfda` | 181.836 | FDA nu a putut lega prospectul de un produs din registrul său |
  | nu e medicament uman | 18 | ex. terapii celulare |
  | nu se administrează oral | 37.744 | decizie de proiect: ne concentrăm pe ce ia pacientul singur, acasă |

- **Câmpuri păstrate:** 32 de secțiuni de text relevante pentru pacient (vezi §5). Față de
  versiunea inițială am adăugat 17, între care **reacții adverse**, **ingrediente inactive**
  (alergeni), supradozaj, ghidul pentru pacient (*Medication Guide*) și utilizarea la copii
  sau vârstnici. Am exclus secțiunile pur tehnice (farmacocinetică, studii clinice, chimie).

## 2. Curățare: `scripts/02_clean.py`

### A. Curățarea textului

| Problemă | Exemplu înainte | După |
|---|---|---|
| Titlul secțiunii repetat în text | `2 DOSAGE AND ADMINISTRATION Swallow whole…` | `Swallow whole…` |
| Trimiteri interne la capitole | `once daily ( 2.1 )` / `(12.3)` | `once daily` |
| Spații multiple, spațiu înainte de punct | `daily ( 2.1, 2.3 ) .` | `daily.` |
| Titlu fără conținut | `4 CONTRAINDICATIONS` | *(câmp gol)* |

Valorile reale dintre paranteze, de exemplu `(2.5 mg/kg)`, **nu** sunt atinse: regula elimină
doar formatul de trimitere „număr.număr”. Textul total a scăzut cu ~15 milioane de caractere (−1,3%).

### B. Prospecte fără informație pentru pacient: 941 eliminate

Aceste prospecte nu au **nicio** secțiune informativă, doar lista de ingrediente. Sunt în
majoritate produse homeopate OTC (ex. *Nux Moschata*, *Aconitum napellus*). Lista completă, cu
link DailyMed pentru verificare manuală, se află în `data/processed/removed_empty.csv`.

### C. Normalizarea numelor de substanțe

- `active_ingredients`: lista substanțelor active, luată din câmpul oficial `openfda.substance_name`
  (pentru 102 prospecte fără acest câmp, din `generic_name`).
- Se scoate forma de sare (`metformin hydrochloride` → `metformin`, `amlodipine besylate` → `amlodipine`).
- **Bug reparat față de versiunea inițială:** când „sarea” *este* substanța activă, numele
  rămâne întreg. Înainte, `calcium carbonate` devenea `carbonate` și `sodium fluoride`
  devenea `fluoride`.
- `drug`: cheia de căutare, adică substanțele sortate alfabetic și unite cu „ + ”
  (ex. `acetaminophen + codeine`). Ordinea din numele comercial nu mai contează.

### D. Deduplicare: 11.717 copii comasate în 4.441 de grupuri

Același prospect apare de multe ori, pentru că firmele care reambalează sau vând sub marcă
proprie (Kroger, Walgreens, Equate…) republică textul producătorului. Avem până la 45 de
copii ale aceluiași text.

- **Regula (strictă):** două prospecte sunt duplicate doar dacă **toate** cele 31 de
  secțiuni de text sunt identice, caracter cu caracter (ignorând majusculele, spațiile și,
  din *v1.1*, caracterele de formatare: bullet-uri „•”, ghilimele, „:”, „;”, „*”)
  **și** au aceleași substanțe active. Am folosit o amprentă (hash SHA-1) a textului.
  Nu ignorăm punctul, virgula, cifrele sau semnele `< > % / -`, care pot schimba sensul
  (`2.5 mg` ≠ `25 mg`). Regula din *v1.1* a comasat încă 358 de copii față de v1.0.
- **Ce păstrăm:** cea mai recentă versiune din grup (apoi cea mai completă).
- **Nu pierdem informația din copii.** Rândul păstrat conține:
  - `n_copies`, numărul de copii;
  - `duplicate_set_ids`, ID-urile copiilor;
  - `all_brand_names` și `all_manufacturers`, toate numele comerciale și toți producătorii;
  - `all_ingredient_lists`, lista de ingrediente a fiecărei copii. Asta contează pentru alergii:
    în 3.557 de grupuri listele diferă (de ex. un colorant în plus), deci le păstrăm pe toate.
- Lista grupurilor se află în `data/processed/duplicate_groups.csv`.
- **Alegere conservatoare:** nu comasăm prospecte *aproape* identice. Preferăm să rămână
  câteva duplicate decât să ștergem o diferență reală (ex. o doză diferită).

![Cele mai duplicate substanțe](figures/03_top_duplicates.png)

### E. Outlieri: marcați, nu șterși

| Steag | Regulă | Prospecte |
|---|---|---|
| `flag_very_long` | text total > percentila 99 (128.805 caractere) | 307 |
| `flag_few_sections` | ≤ 2 secțiuni informative | 69 |
| `is_homeopathic` (*v1.1*) | textul conține „homeopathic” / „HPUS” sau substanța are o potență de tip `9C`, `6X`, `30CH` | 6.027 |
| `n_active_ingredients` (*v1.1*) | numărul de substanțe active; > 10 la 1.628 de prospecte (322 fără homeopate) | – |

Aceste prospecte sunt reale. Le marcăm ca să poată fi tratate separat (ex. împărțite în
bucăți mai mici pentru RAG).

**De ce marcăm homeopatele.** Sunt diluate atât de mult încât nu au efect farmacologic, dar
numele substanței arată ca al unui medicament real. De exemplu, *Glonoinum 9C* apare cu
`drug = nitroglycerin`. La extragerea interacțiunilor le excludem, ca să nu producă alarme
false. Am verificat manual 45 de prospecte marcate, alese aleator: toate erau homeopate.
**Detecția nu e completă.** Unele homeopate nu scriu „homeopathic”, „HPUS” sau o diluție, deci nu
sunt marcate. Estimăm **~150–280**:
- 422 de prospecte nemarcate conțin „pellets”, dar printre ele sunt și medicamente reale cu granule
  în capsulă (omeprazol, doxiciclină, venlafaxină);
- **limita de sus:** 281 scriu și „dissolve” / „under the tongue”, forma tipică a granulelor homeopate;
- **limita de jos:** 155 au o substanță care nu apare niciodată ca medicament obișnuit
  (ex. graphite, arsenic trioxide).

Cifra exactă se poate obține din categoria oficială de pe DailyMed („UNAPPROVED HOMEOPATHIC”);
rămâne ca pas următor.

### F. Verificări automate

Scriptul **refuză să salveze** rezultatul dacă oricare dintre aceste verificări eșuează.
Toate au trecut:

- ✅ fiecare `set_id` din intrare apare exact o dată în rezultat (ca rând păstrat sau ca duplicat);
- ✅ niciun medicament (`drug`) nu a dispărut la deduplicare;
- ✅ niciun nume comercial nu s-a pierdut;
- ✅ niciun producător nu s-a pierdut;
- ✅ nicio listă de ingrediente (alergeni) nu s-a pierdut;
- ✅ 2.000 de copii alese aleator au textul identic cu rândul păstrat (verificare independentă).

## 3. Acoperirea secțiunilor în setul final

Prospectele cu rețetă (Rx) și cele fără rețetă (OTC) au structuri diferite. De exemplu,
`do_not_use` și `stop_use` există doar la OTC, iar `contraindications` și `adverse_reactions`
apar în principal la Rx. De aceea nicio secțiune, în afară de indicații și dozaj, nu acoperă 100%.

![Acoperirea secțiunilor](figures/02_section_coverage.png)

## 4. Limitări cunoscute

- Datele sunt **din SUA, în engleză**. Numele comerciale diferă de cele din România
  (substanța activă rămâne aceeași).
- openFDA precizează că datele nu sunt validate pentru decizii medicale. Un sistem construit
  pe ele trebuie să fie informativ și să citeze sursa (de aceea avem `dailymed_url`).
- Tabelele din prospecte sunt aplatizate în text.
- 1.879 de prospecte au `drug` mai lung de 200 de caractere (1.575 dintre ele sunt homeopate).
- Rămân aproape-duplicate: ~9.700 de prospecte au aceleași indicații, doză și avertismente ca
  un alt prospect cu aceeași substanță, dar diferă în alte secțiuni.
- La prospectele OTC rămân titluri de secțiune în text (ex. `USE(S)`, `STOP USE AND ASK DOCTOR`).
- 2.196 de prospecte Rx nu au secțiunea `drug_interactions`. La 1.223 dintre ele, interacțiunile
  sunt în `precautions` (format vechi de prospect, unde „Drug Interactions” e un sub-capitol din
  PRECAUTIONS); alte 51 le menționează în `warnings`.
- **Prospecte reale pierdute la filtrul „fără bloc `openfda`”:** din cele 181.836, ~48.100 par
  medicamente orale (după text), adică ~30.800 de prospecte unice. Cel mai probabil sunt produse
  care nu mai au cod NDC activ. Nu le-am inclus: lipsesc tipul, calea de administrare și
  substanța, care ar trebui ghicite.

## 5. Schema și proveniența câmpurilor

**Original** = copiat din openFDA. **Derivat** = calculat de noi prin reguli deterministe.

| Câmp | Proveniență | Descriere |
|---|---|---|
| `drug` | derivat | cheie normalizată: substanțele active sortate, unite cu „ + ” |
| `active_ingredients` | derivat | lista substanțelor active normalizate (din `substance_name`) |
| `is_combination` | derivat | mai mult de o substanță activă |
| `brand_name`, `generic_name`, `manufacturer_name`, `product_type`, `route`, `rxcui`, `substance_name` | original (openFDA) | identificare produs |
| `set_id`, `id`, `version`, `effective_time` | original | identificare și versiune prospect |
| `openfda_last_updated`, `fetched_on`, `source_file` | derivat (proces) | când și din ce fișier a fost luat |
| `dailymed_url`, `openfda_url` | derivat | link către prospectul original (trasabilitate) |
| `n_copies`, `duplicate_set_ids`, `all_brand_names`, `all_manufacturers`, `all_ingredient_lists` | derivat (deduplicare) | ce copii au fost comasate în acest rând |
| `n_sections`, `total_chars`, `has_boxed_warning` | derivat | statistici per prospect |
| `flag_very_long`, `flag_few_sections` | derivat | marcaje de outlieri |
| `is_homeopathic`, `n_active_ingredients` | derivat (*v1.1*) | produs homeopat; numărul de substanțe active |
| 32 de secțiuni de text (`indications_and_usage`, `dosage_and_administration`, `contraindications`, `drug_interactions`, `adverse_reactions`, `inactive_ingredient`, …) | original, **curățat** (§2A) | conținutul prospectului |

Etape planificate: câmpuri **generate cu AI** (rezumat pe înțelesul pacientului, etichete
de tipul „se ia cu mâncare”, „risc în sarcină”, „interacționează cu alcoolul”) și **anotare
manuală** a unui subset, pentru evaluare.

## 6. Reproducere

```bash
pip install -r requirements.txt
python scripts/01_download.py   # ~1,8 GB descărcare -> data/interim/labels_raw.parquet
python scripts/02_clean.py      # -> data/processed/drug_labels_clean.parquet (+ rapoarte, grafice, eșantion)
```

Datele (`data/raw`, `data/interim`, `data/processed`) **nu** se urcă pe GitHub, ci se
regenerează cu comenzile de mai sus. În repo se află doar eșantionul `data/sample/sample.jsonl`
(40 de prospecte alese aleator: 20 Rx + 20 OTC).

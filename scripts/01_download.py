"""
Pasul 1 - Descarcare + filtrare + parsare (openFDA Drug Label, bulk download).

Ce face:
  1. Citeste manifestul openFDA (https://api.fda.gov/download.json) ca sa afle
     lista fisierelor .zip din arhiva completa de prospecte.
  2. Descarca fiecare .zip in data/raw/openfda_label/ (o singura data; daca
     fisierul exista deja, nu il mai descarca).
  3. Citeste prospectele unul cate unul (streaming, ca sa nu umple memoria)
     si pastreaza DOAR:
        - medicamente pentru oameni (HUMAN PRESCRIPTION DRUG / HUMAN OTC DRUG)
        - cu administrare orala (route contine ORAL)
  4. Din fiecare prospect pastreaza doar campurile relevante pentru pacient
     si le salveaza intr-un tabel: data/interim/labels_raw.parquet
     (text NEMODIFICAT - curatarea se face in 02_clean.py).
  5. Salveaza statisticile filtrarii in data/interim/download_stats.json.

Bazat pe scraper.py (versiunea initiala a echipei); fata de aceasta:
  - pastreaza si campuri care lipseau (reactii adverse, ingrediente
    inactive/alergeni, supradozaj, informatii pentru pacient, ghid medicatie...)
  - pastreaza substance_name (lista oficiala a substantelor active)
  - nu mai genereaza coloana `query` (nu era folosita la descarcare)
  - salveaza statistici despre cate prospecte au fost eliminate si de ce

Rulare:  python scripts/01_download.py
"""
import json
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import ijson
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "openfda_label"
INTERIM_DIR = ROOT / "data" / "interim"
MANIFEST_URL = "https://api.fda.gov/download.json"
HUMAN_TYPES = {"HUMAN PRESCRIPTION DRUG", "HUMAN OTC DRUG"}

# Campuri de identificare / metadate (din prospect)
META_FIELDS = ["set_id", "id", "version", "effective_time"]

# Campuri armonizate de openFDA (blocul "openfda")
OPENFDA_FIELDS = [
    "brand_name", "generic_name", "manufacturer_name", "product_type",
    "route", "rxcui", "substance_name",
]

# Sectiuni de text din prospect, relevante pentru pacient.
# (o) = existau in versiunea initiala, (n) = adaugate acum
TEXT_FIELDS = [
    # --- ce este si la ce foloseste
    "indications_and_usage",          # (o) pentru ce se ia
    "purpose",                        # (n) OTC: scopul ("pain reliever")
    "active_ingredient",              # (n) OTC: substanta activa + cantitate
    "inactive_ingredient",            # (n) OTC: excipienti -> ALERGII
    "spl_product_data_elements",      # (n) lista tuturor ingredientelor (Rx+OTC) -> ALERGII
    "dosage_forms_and_strengths",     # (n) forma (comprimat, sirop) + concentratie
    # --- cum se ia
    "dosage_and_administration",      # (o) doza, orar, cu/fara mancare
    # --- cand NU se ia / atentionari
    "boxed_warning",                  # (o) avertismentul cel mai grav
    "contraindications",              # (o)
    "warnings_and_cautions",          # (o)
    "warnings",                       # (o)
    "precautions",                    # (o)
    "do_not_use",                     # (o) OTC
    "ask_doctor",                     # (o) OTC
    "ask_doctor_or_pharmacist",       # (o) OTC
    "when_using",                     # (n) OTC: "cand folositi acest produs..."
    "stop_use",                       # (o) OTC
    "keep_out_of_reach_of_children",  # (n) OTC
    # --- interactiuni si efecte
    "drug_interactions",              # (o)
    "adverse_reactions",              # (n) REACTII ADVERSE / efecte secundare
    "overdosage",                     # (n) ce se intampla la supradozaj
    # --- populatii speciale
    "use_in_specific_populations",    # (o)
    "pregnancy",                      # (o)
    "pregnancy_or_breast_feeding",    # (o) OTC
    "nursing_mothers",                # (n) alaptare (prospecte vechi)
    "pediatric_use",                  # (n) copii (prospecte vechi)
    "geriatric_use",                  # (n) varstnici (prospecte vechi)
    # --- informatii scrise direct pentru pacient
    "information_for_patients",       # (n)
    "patient_medication_information", # (n)
    "spl_patient_package_insert",     # (n) prospectul pentru pacient
    "spl_medguide",                   # (n) Medication Guide (ghid FDA pentru pacient)
    # --- altele utile
    "storage_and_handling",           # (n) cum se pastreaza
]

COLUMNS = META_FIELDS + ["openfda_last_updated", "fetched_on", "source_file"] \
    + OPENFDA_FIELDS + TEXT_FIELDS


def join(v, sep="\n\n"):
    """openFDA tine textele ca liste de paragrafe -> le unim intr-un singur text."""
    if v is None:
        return None
    if isinstance(v, list):
        return sep.join(str(x).strip() for x in v if x) or None
    return str(v)


def download(url, dest):
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  (exista deja) {dest.name}", file=sys.stderr)
        return
    tmp = dest.with_suffix(".part")
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.rename(dest)


def convert(rec, export_date, fetched_on, source_file):
    of = rec.get("openfda", {}) or {}
    row = {f: rec.get(f) for f in META_FIELDS}
    row["openfda_last_updated"] = export_date
    row["fetched_on"] = fetched_on
    row["source_file"] = source_file
    for f in OPENFDA_FIELDS:
        v = of.get(f)
        row[f] = v[0] if (f == "product_type" and v) else join(v, " | ")
    for f in TEXT_FIELDS:
        row[f] = join(rec.get(f))
    return row


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)

    manifest = requests.get(MANIFEST_URL, timeout=60).json()["results"]["drug"]["label"]
    export_date = manifest.get("export_date")
    parts = manifest["partitions"]
    fetched_on = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print(f"openFDA export {export_date}: {len(parts)} fisiere", file=sys.stderr)

    stats = Counter()
    rows, seen = [], set()
    for i, p in enumerate(parts, 1):
        name = p["file"].rsplit("/", 1)[-1]
        print(f"[{i}/{len(parts)}] {name} ({p.get('size_mb')} MB)", file=sys.stderr)
        dest = RAW_DIR / name
        download(p["file"], dest)
        with zipfile.ZipFile(dest) as z, z.open(z.namelist()[0]) as fh:
            for rec in ijson.items(fh, "results.item"):
                stats["0_total_in_openfda"] += 1
                of = rec.get("openfda", {}) or {}
                if not of.get("product_type"):
                    stats["1_removed_no_product_type"] += 1
                    continue
                if not (set(of.get("product_type", [])) & HUMAN_TYPES):
                    stats["2_removed_not_human_drug"] += 1
                    continue
                if "ORAL" not in [r.upper() for r in of.get("route", [])]:
                    stats["3_removed_not_oral"] += 1
                    continue
                if rec.get("id") in seen:
                    stats["4_removed_same_id_twice"] += 1
                    continue
                seen.add(rec.get("id"))
                stats["5_kept"] += 1
                rows.append(convert(rec, export_date, fetched_on, name))

    df = pd.DataFrame(rows, columns=COLUMNS)
    out = INTERIM_DIR / "labels_raw.parquet"
    df.to_parquet(out, index=False)

    stats_out = {
        "openfda_export_date": export_date,
        "fetched_on": fetched_on,
        "n_files": len(parts),
        "counts": dict(sorted(stats.items())),
    }
    (INTERIM_DIR / "download_stats.json").write_text(json.dumps(stats_out, indent=2))
    print(json.dumps(stats_out, indent=2), file=sys.stderr)
    print(f"Salvat: {out} ({len(df)} randuri)", file=sys.stderr)


if __name__ == "__main__":
    main()

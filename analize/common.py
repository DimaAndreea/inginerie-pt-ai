"""Cai si functii comune pentru scripturile de analiza.

Scripturile din analize/ doar CITESC datele (nu modifica nimic in data/) si
refolosesc regulile din scripts/ (aceleasi regex-uri ca in curatare).
"""
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
PROCESSED = DATA / "processed"
INTERIM = DATA / "interim"
RAW = DATA / "raw"
RESULTS = Path(__file__).resolve().parent / "rezultate"

DRUGS_FILE = PROCESSED / "drug_labels_clean.parquet"
SUPPS_FILE = PROCESSED / "supplement_labels_clean.parquet"
ALL_FILE = PROCESSED / "all_labels_clean.parquet"

sys.path.insert(0, str(ROOT / "scripts"))


def load_script(name):
    """Importa un script din scripts/ (numele incep cu cifre, deci nu merge `import`)."""
    spec = importlib.util.spec_from_file_location(name.replace(".py", ""), ROOT / "scripts" / name)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CLEAN = load_script("02_clean.py")
TEXT_FIELDS = CLEAN.TEXT_FIELDS            # cele 32 de sectiuni de text
INFORMATIVE_FIELDS = CLEAN.INFORMATIVE_FIELDS  # 29 (fara cele 3 tehnice)


def drugs(columns=None):
    return pd.read_parquet(DRUGS_FILE, columns=columns)


def supplements(columns=None):
    return pd.read_parquet(SUPPS_FILE, columns=columns)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def as_list(v):
    """Coloanele-lista din parquet vin ca numpy array; None/NaN -> []."""
    if isinstance(v, (list, np.ndarray)):
        return list(v)
    return []


def flag(series):
    """Coloane bool cu valori lipsa -> bool curat."""
    return series.fillna(False).astype(bool)


def pct(part, total, digits=1):
    return round(100 * part / total, digits) if total else 0.0


def any_field_contains(df, pattern, fields):
    """True pe randurile unde macar o sectiune contine pattern-ul (regex)."""
    hit = pd.Series(False, index=df.index)
    for f in fields:
        hit |= df[f].fillna("").str.contains(pattern, regex=True)
    return hit


def show(title, result):
    """Afiseaza rezultatul unui script, lizibil."""
    print(f"\n=== {title} ===")
    for k, v in result.items():
        if isinstance(v, dict):
            print(f"{k}:")
            for k2, v2 in v.items():
                print(f"    {k2}: {v2}")
        else:
            print(f"{k}: {v}")

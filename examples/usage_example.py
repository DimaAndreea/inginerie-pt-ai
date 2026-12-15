"""Scenariul de test din prezentare, ilustrat pe dataset.

Pacientul ia Accutane (isotretinoin) de 2 luni, vrea sa ia si multivitaminele
Flintstones Complete si intreaba: le pot lua impreuna?

Scriptul cauta cele doua etichete, extrage pasajele relevante (contextul pe care
l-ar primi un LLM in varianta RAG) si semnaleaza daca eticheta medicamentului
vorbeste despre o substanta din supliment. Cautarea se face prin reguli de text:
nu apeleaza niciun model AI si nu este o recomandare medicala.

Rulare (din radacina repo-ului, dupa scripturile 01-04):
    python examples/usage_example.py                               # scenariul din prezentare
    python examples/usage_example.py warfarin "green tea"          # alta combinatie
    python examples/usage_example.py levothyroxine "flintstones complete"

Primul argument: substanta activa sau nume comercial al medicamentului.
Al doilea: numele exact al suplimentului sau substanta lui (ex. "ginkgo").
"""
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DRUGS = ROOT / "data" / "processed" / "drug_labels_clean.parquet"
SUPPLEMENTS = ROOT / "data" / "processed" / "supplement_labels_clean.parquet"

# Scenariul din prezentare, folosit cand nu se dau argumente.
DEFAULT_DRUG, DEFAULT_SUPPLEMENT = "accutane", "flintstones complete"

# Sectiunile de medicament in care cautam mentiuni despre substantele suplimentului.
DRUG_SECTIONS = [
    "drug_interactions", "boxed_warning", "contraindications", "warnings_and_cautions",
    "warnings", "precautions", "information_for_patients", "spl_medguide",
]
# Pastram doar propozitiile care suna a avertisment; altfel apar potriviri
# intamplatoare (ex. "iron" din "ferric oxide ... iron" in lista de excipienti).
CAUTION = re.compile(r"supplement|avoid|should not|do not|tell your doctor|interaction|toxic|high doses", re.I)
MAX_SENTENCES = 5
# "sodium" apare in numele sarii ("levothyroxine sodium"), nu ca interactiune.
IGNORE = {"sodium"}


def sentences(text):
    if not isinstance(text, str):
        return []
    text = text.replace("\u2019", "'")  # "John\u2019s" si "John's" sa fie la fel
    # punctul din "St. John's", "e.g." si "i.e." nu incheie propozitia
    split = r"(?<!\bSt\.)(?<!e\.g\.)(?<!i\.e\.)(?<=[.!?])\s+|\n+|\s*\u2022\s*"
    return [s.strip() for s in re.split(split, text) if s and s.strip()]


def load(path, script):
    if not path.exists():
        sys.exit(f"Lipseste {path.relative_to(ROOT)}. Ruleaza intai {script}.")
    return pd.read_parquet(path)


def pick_drug(df, name):
    """Cauta dupa substanta activa, apoi dupa nume comercial. Dintre prospectele
    gasite il ia pe cel mai raspandit (n_copies), apoi pe cel mai recent."""
    df = df[~df.is_homeopathic]
    m = df[df.drug == name]
    if m.empty:
        m = df[df.all_brand_names.map(lambda names: any(n and n.lower() == name for n in names))]
    if m.empty:
        sys.exit(f"Nu exista niciun medicament '{name}' (incearca substanta activa, in engleza).")
    return m.sort_values(["n_copies", "effective_time"], ascending=False).iloc[0]


def pick_supplement(df, name):
    """Cauta dupa numele exact al produsului; altfel ia un supliment cu o singura
    substanta, cea ceruta (preferabil cu text despre medicamente)."""
    m = df[df.brand_name.str.strip().str.lower() == name]
    if m.empty:
        m = df[df.drug == name]
    if m.empty:
        near = df[df.brand_name.str.lower().str.contains(name, regex=False, na=False)]
        hint = "; ".join(near.brand_name.drop_duplicates().head(8))
        sys.exit(f"Nu exista suplimentul '{name}'." + (f" Nume apropiate: {hint}" if hint else ""))
    m = m.assign(has_text=m.drug_interactions.notna())
    return m.sort_values(["has_text", "effective_time"], ascending=False).iloc[0]


def mentions(row, substances):
    """(sectiune, propozitie, substante) pentru propozitiile din prospect care
    numesc substante din supliment. Fiecare propozitie apare o singura data."""
    patterns = {
        # limita de cuvant: "vitamin a" nu trebuie sa prinda "vitamin and ..."
        sub: re.compile(rf"\b{re.escape(sub)}\b", re.I)
        for sub in substances if sub not in IGNORE
    }
    found, seen = [], set()
    for section in DRUG_SECTIONS:
        for s in sentences(row.get(section)):
            s = re.sub(r"^(?:Drug Interactions\s+)+", "", s)  # titlu ramas in text
            # aceeasi fraza apare in mai multe sectiuni, cu spatiere diferita
            key = re.sub(r"\W+", "", s.lower())
            subs = [sub for sub, rx in patterns.items() if rx.search(s)]
            if subs and CAUTION.search(s) and key not in seen:
                seen.add(key)
                found.append((section, s, subs))
    return found


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a.strip().lower() for a in sys.argv[1:]]
    if len(args) not in (0, 2):
        sys.exit('Utilizare: python examples/usage_example.py [medicament "supliment"]')
    drug_name, supp_name = args or [DEFAULT_DRUG, DEFAULT_SUPPLEMENT]
    drug = pick_drug(load(DRUGS, "scripts/01_download.py si scripts/02_clean.py"), drug_name)
    supp = pick_supplement(load(SUPPLEMENTS, "scripts/03 si 04"), supp_name)
    supp_url = supp.dsld_url
    substances = list(supp.active_ingredients)

    print(f"Intrebarea pacientului: iau {drug_name}. Pot lua si {supp.brand_name}?\n")
    print(f"MEDICAMENT: {drug.brand_name} ({drug.drug})\n  sursa: {drug.dailymed_url}")
    print(f"SUPLIMENT:  {supp.brand_name}\n  sursa: {supp_url}")
    print(f"  substante active: {', '.join(substances)}")

    found = mentions(drug, substances)
    print("\n--- Ce spune prospectul medicamentului ---")
    for section, s, _ in found[:MAX_SENTENCES]:
        print(f"[{section}] {s}")
    if not found:
        print("Nicio mentiune gasita. Asta NU inseamna ca asocierea este sigura.")

    print("\n--- Ce spune eticheta suplimentului ---")
    shared = list(dict.fromkeys(sub for _, _, subs in found for sub in subs))
    for line in str(supp.active_ingredient).splitlines():
        # doar randurile cu cantitate (randul-titlu fara cifre il sarim)
        if any(line.lstrip("- ").lower().startswith(sub) for sub in shared) and re.search(r"\d", line):
            print(f"[active_ingredient] {line}")
    warnings = [s for s in sentences(supp.warnings) if re.search(r"medication|medical condition", s, re.I)]
    for s in list(dict.fromkeys(warnings))[:2]:
        print(f"[warnings] {s}")

    print("\n--- Rezultat ---")
    if shared:
        print(f"SUPRAPUNERE: suplimentul contine {', '.join(shared)}, "
              "despre care vorbeste prospectul medicamentului.")
        print("Pasajele si linkurile de mai sus sunt contextul pentru RAG. "
              "Intrebati medicul sau farmacistul.")
    else:
        print("Nu s-a gasit o suprapunere prin reguli de text.")


if __name__ == "__main__":
    main()

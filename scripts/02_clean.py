"""
Pasul 2 - Curatare, normalizare, deduplicare, verificari.

Intrare : data/interim/labels_raw.parquet   (rezultatul lui 01_download.py)
Iesire  : data/processed/drug_labels_clean.parquet   (setul final)
          data/processed/removed_empty.csv           (ce am scos, pt. verificare manuala)
          data/processed/duplicate_groups.csv        (ce am comasat, pt. verificare manuala)
          data/processed/cleaning_stats.json         (toate cifrele)
          data/sample/sample.jsonl                   (esantion de 40 de randuri)
          docs/figures/*.png                         (grafice pentru prezentare)

Pasii (fiecare e documentat in docs/cleaning-report.md):
  A. Curatarea textului (spatii, titluri de capitol, trimiteri "( 2.1 )")
  B. Eliminarea prospectelor fara nicio informatie utila pentru pacient
  C. Normalizarea numelor de substante (lista `active_ingredients` + `drug`)
  D. Deduplicare EXACTA: prospecte cu text identic -> un singur rand,
     dar pastram lista tuturor copiilor (set_id, brand, producator).
     v1.1: comparatia ignora si caracterele de formatare (bullet-uri, ghilimele,
     ":" ";" "*"), dar NU punctul, virgula, cifrele sau < > % / -
  E. Campuri derivate (link-uri sursa, nr. sectiuni, lungime, steaguri;
     v1.1: is_homeopathic, n_active_ingredients)
  F. Verificari automate ca nu am pierdut nimic important
  G. Esantion + grafice + statistici

Rulare:  python scripts/02_clean.py
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from importlib import import_module  # noqa: E402

TEXT_FIELDS = import_module("01_download").TEXT_FIELDS

IN_FILE = ROOT / "data" / "interim" / "labels_raw.parquet"
OUT_DIR = ROOT / "data" / "processed"
SAMPLE_FILE = ROOT / "data" / "sample" / "sample.jsonl"
FIG_DIR = ROOT / "docs" / "figures"

# Campuri care NU conteaza ca "informatie pentru pacient" cand decidem daca un
# prospect e gol (sunt fie liste tehnice, fie texte standard repetitive).
NON_INFORMATIVE = {
    "spl_product_data_elements", "storage_and_handling",
    "keep_out_of_reach_of_children",
}
INFORMATIVE_FIELDS = [f for f in TEXT_FIELDS if f not in NON_INFORMATIVE]

# ---------------------------------------------------------------------------
# A. Curatarea textului
# ---------------------------------------------------------------------------
# Titlul fiecarei sectiuni, asa cum apare la inceputul textului
# (ex: "2 DOSAGE AND ADMINISTRATION ...", "Directions ...", "8.1 Pregnancy ...").
# Il scoatem pentru ca e deja numele coloanei.
SECTION_TITLES = {
    "indications_and_usage": r"indications?\s*(?:and|&)\s*usage|indications|uses",
    "dosage_and_administration": r"dosage\s*(?:and|&)\s*administration|directions",
    "contraindications": r"contraindications?",
    "warnings_and_cautions": r"warnings\s*(?:and|&)\s*precautions",
    "warnings": r"warnings?",
    "precautions": r"precautions",
    "drug_interactions": r"drug\s+interactions",
    "adverse_reactions": r"adverse\s+reactions",
    "overdosage": r"overdosage",
    "use_in_specific_populations": r"use\s+in\s+specific\s+populations",
    "pregnancy": r"pregnancy",
    "nursing_mothers": r"nursing\s+mothers",
    "pediatric_use": r"pediatric\s+use",
    "geriatric_use": r"geriatric\s+use",
    "information_for_patients": r"information\s+for\s+patients",
    "storage_and_handling": r"storage\s*(?:and|&)\s*handling|storage",
    "dosage_forms_and_strengths": r"dosage\s+forms\s*(?:and|&)\s*strengths",
    "purpose": r"purposes?",
    "active_ingredient": r"active\s+ingredients?",
    "inactive_ingredient": r"inactive\s+ingredients?",
}
TITLE_RE = {
    f: re.compile(rf"^\s*(?:\d+(?:\.\d+)*\s+)?(?:{t})\s*[:.\-]?(?:\s+|$)", re.I)
    for f, t in SECTION_TITLES.items()
}
# Trimiteri interne la capitole: "( 2.1 )", "(12.3)", "( 5.1, 5.2 )", "( 2 )".
# NU atingem "(2.5 mg)" sau "(2)" lipit - pot fi informatii reale.
XREF_RE = re.compile(
    r"\s?\(\s*\d+\.\d+(?:\s*,\s*\d+(?:\.\d+)?)*\s*\)|\s?\(\s+\d+\s+\)"
)
SPACES_RE = re.compile(r"[ \t\r\f\v ]+")
NEWLINES_RE = re.compile(r"\s*\n\s*\n\s*")


def clean_text(text, field):
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return None
    t = SPACES_RE.sub(" ", str(text))
    t = NEWLINES_RE.sub("\n\n", t).strip()
    if field in TITLE_RE:
        t = TITLE_RE[field].sub("", t, count=1)
    t = re.sub(r"^N/?A\s+(?=\S)", "", t)           # "N/A Recommended..." -> "Recommended..."
    t = XREF_RE.sub("", t)
    t = re.sub(r" +([.,;:])", r"\1", t)          # "text ." -> "text."
    t = SPACES_RE.sub(" ", t).strip()
    return t or None


# ---------------------------------------------------------------------------
# C. Normalizarea numelor de substante
# ---------------------------------------------------------------------------
# Cuvinte care descriu forma chimica (sarea), nu substanta activa.
SALT_WORDS = {
    "hydrochloride", "hcl", "sodium", "potassium", "calcium", "magnesium",
    "sulfate", "sulphate", "maleate", "tartrate", "succinate", "mesylate",
    "besylate", "fumarate", "citrate", "phosphate", "acetate", "bromide",
    "hydrobromide", "nitrate", "oxalate", "dihydrate", "monohydrate",
    "anhydrous", "tablets", "tablet", "usp", "bitartrate", "dihydrochloride",
    "esylate", "tosylate", "medoxomil", "trihydrate", "hyclate", "disodium",
}
# Daca dupa scoaterea "sarii" ramane DOAR un anion (ex. "carbonate"),
# inseamna ca sarea ERA substanta activa (ex. calcium carbonate) -> pastram tot.
ANION_WORDS = {
    "carbonate", "bicarbonate", "fluoride", "chloride", "oxide", "hydroxide",
    "citrate", "gluconate", "sulfate", "phosphate", "acetate", "lactate",
    "iodide", "bromide", "nitrate", "trisilicate", "salicylate", "polycarbophil",
    "aspartate", "glycinate", "picolinate", "oxalate",
}


def base_name(name):
    words = [w for w in re.split(r"[\s,]+", name.lower().strip()) if w]
    core = [w for w in words if w not in SALT_WORDS]
    if not core or all(w in ANION_WORDS for w in core):
        return " ".join(words)
    return " ".join(core)


def active_ingredients(row):
    """Lista substantelor active, normalizata. Sursa preferata: substance_name
    (lista oficiala openFDA); daca lipseste, despartim generic_name."""
    src = row["substance_name"]
    if isinstance(src, str) and src.strip():
        parts = src.split(" | ")
    else:
        g = row["generic_name"] or row["brand_name"] or ""
        parts = re.split(r"\s*\|\s*|,\s*|\s+and\s+|\s*/\s*", g, flags=re.I)
    out = []
    for p in parts:
        p = p.strip()
        if p:
            b = base_name(p)
            if b not in out:
                out.append(b)
    return out


# ---------------------------------------------------------------------------
# Caractere care tin doar de formatare: spatii, bullet-uri, ghilimele, ":" ";" "*".
# NU scoatem "." "," cifre, "<" ">" "%" "/" "-" (ar schimba sensul: 2.5 mg vs 25 mg).
FORMAT_CHARS_RE = re.compile(r"[\s•·▪●◦■□▶►✓\*\"'“”‘’:;]+")


def norm_text(v):
    return FORMAT_CHARS_RE.sub("", v.lower()) if isinstance(v, str) else None


def text_key(row):
    """Amprenta (hash) a continutului: substantele + TOATE sectiunile de text.
    Doua prospecte au aceeasi amprenta doar daca textul e identic caracter cu
    caracter (dupa curatare, ignorand majusculele si caracterele de formatare)."""
    h = hashlib.sha1()
    h.update(row["drug"].encode())
    for f in TEXT_FIELDS:
        if f == "spl_product_data_elements":
            continue  # contine numele comercial -> difera la fiecare re-ambalator
        v = row[f]
        h.update(b"\x00")
        if isinstance(v, str):
            h.update(norm_text(v).encode())
    return h.hexdigest()


# Produse homeopate: mentiune explicita sau potenta de tip "9C", "6X", "30CH".
HOMEO_RE = re.compile(r"homeopathic|\bHPUS\b", re.I)
POTENCY_RE = re.compile(r"\b\d+\s?(?:X|C|CH|CK|LM)\b")
HOMEO_FIELDS = ["active_ingredient", "purpose", "indications_and_usage",
                "dosage_and_administration", "spl_product_data_elements", "warnings"]


def is_homeopathic(row):
    txt = " ".join(row[f] for f in HOMEO_FIELDS if isinstance(row[f], str))
    if HOMEO_RE.search(txt):
        return True
    ai = row["active_ingredient"]
    return isinstance(ai, str) and bool(POTENCY_RE.search(ai))


def uniq(values):
    out = []
    for v in values:
        for x in (v.split(" | ") if isinstance(v, str) else []):
            if x and x not in out:
                out.append(x)
    return out


def strip_brand(elements, brand):
    """Scoate numele comercial de la inceputul listei de ingrediente, ca doua
    copii cu aceleasi ingrediente dar alt brand sa fie recunoscute ca identice."""
    if not isinstance(elements, str):
        return None
    e = elements.strip()
    for b in (brand or "").split(" | "):
        if b and e.lower().startswith(b.lower()):
            e = e[len(b):].strip()
            break
    return e or None


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    stats = {}
    df = pd.read_parquet(IN_FILE)
    stats["0_input_rows"] = len(df)
    stats["0_input_unique_set_id"] = int(df.set_id.nunique())
    print(f"Intrare: {len(df)} prospecte", file=sys.stderr)

    # --- A. curatare text --------------------------------------------------
    before_chars = int(sum(df[f].fillna("").str.len().sum() for f in TEXT_FIELDS))
    coverage_before = {f: float(df[f].notna().mean()) for f in TEXT_FIELDS}
    for f in TEXT_FIELDS:
        df[f] = [clean_text(v, f) for v in df[f]]
    after_chars = int(sum(df[f].fillna("").str.len().sum() for f in TEXT_FIELDS))
    stats["A_chars_before"] = before_chars
    stats["A_chars_after"] = after_chars

    # --- B. prospecte fara informatie --------------------------------------
    empty = df[INFORMATIVE_FIELDS].isna().all(axis=1)
    removed = df[empty].copy()
    removed["dailymed_url"] = (
        "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=" + removed.set_id)
    removed[["set_id", "brand_name", "generic_name", "manufacturer_name",
             "product_type", "dailymed_url"]].to_csv(
        OUT_DIR / "removed_empty.csv", index=False)
    df = df[~empty].reset_index(drop=True)
    stats["B_removed_empty"] = int(empty.sum())
    stats["B_rows_after"] = len(df)

    # --- C. nume substante --------------------------------------------------
    df["active_ingredients"] = df.apply(active_ingredients, axis=1)
    df["drug"] = [" + ".join(sorted(a)) if a else "" for a in df.active_ingredients]
    df["is_combination"] = df.active_ingredients.str.len() > 1
    stats["C_unique_drug"] = int(df.drug.nunique())
    stats["C_missing_substance_name"] = int(df.substance_name.isna().sum())

    # --- D. deduplicare exacta ---------------------------------------------
    df["_key"] = df.apply(text_key, axis=1)
    df["_n_sections"] = df[INFORMATIVE_FIELDS].notna().sum(axis=1)
    # Reprezentantul grupului: cel mai recent, apoi cel mai complet.
    df["_ingredients"] = [strip_brand(e, b) for e, b in
                          zip(df.spl_product_data_elements, df.brand_name)]
    df["_version_num"] =pd.to_numeric(df.version, errors="coerce").fillna(0)
    df = df.sort_values(["_key", "effective_time", "_n_sections", "_version_num", "set_id"],
                        ascending=[True, False, False, False, True])
    groups = df.groupby("_key", sort=False)
    agg = groups.agg(
        n_copies=("set_id", "size"),
        all_set_ids=("set_id", list),
        all_brand_names=("brand_name", uniq),
        all_manufacturers=("manufacturer_name", uniq),
        # lista de ingrediente (incl. excipienti -> alergii) a FIECAREI copii,
        # fara repetari: daca doua copii difera printr-un colorant, ambele raman
        all_ingredient_lists=("_ingredients",
                              lambda s: list(dict.fromkeys(x for x in s if x))),
    )
    rep = groups.head(1).set_index("_key").join(agg)
    rep["duplicate_set_ids"] = [
        [s for s in ids if s != own] for ids, own in zip(rep.all_set_ids, rep.set_id)]
    dup_report = rep[rep.n_copies > 1][["drug", "n_copies", "set_id", "all_brand_names",
                                        "all_manufacturers", "duplicate_set_ids"]]
    dup_report.sort_values("n_copies", ascending=False).to_csv(
        OUT_DIR / "duplicate_groups.csv", index=False)
    stats["D_duplicate_groups"] = int((rep.n_copies > 1).sum())
    stats["D_rows_merged_away"] = int((rep.n_copies - 1).sum())
    stats["D_rows_after"] = len(rep)

    # --- F. verificari automate (inainte sa salvam) ------------------------
    checks = {}
    before_ids = set(df.set_id)
    after_ids = [s for ids in rep.all_set_ids for s in ids]
    checks["fiecare set_id apare exact o data in rezultat"] = (
        len(after_ids) == len(set(after_ids)) == len(before_ids)
        and set(after_ids) == before_ids)
    checks["niciun medicament (drug) nu a disparut la deduplicare"] = (
        set(df.drug) == set(rep.drug))
    checks["niciun nume comercial nu s-a pierdut"] = (
        set(uniq(df.brand_name)) == set(b for l in rep.all_brand_names for b in l))
    checks["niciun producator nu s-a pierdut"] = (
        set(uniq(df.manufacturer_name)) == set(m for l in rep.all_manufacturers for m in l))
    checks["nicio lista de ingrediente (alergeni) nu s-a pierdut"] = (
        set(df._ingredients.dropna())
        == set(x for l in rep.all_ingredient_lists for x in l))
    stats["D_groups_with_different_ingredients"] = int(
        (rep.all_ingredient_lists.str.len() > 1).sum())
    # Verificare independenta pe 2000 de copii alese aleator: textul lor e
    # identic cu al reprezentantului pastrat?
    copies = df[df._key.isin(rep.index[rep.n_copies > 1])].sample(
        min(2000, len(df)), random_state=0)
    ok = all(
        all(norm_text(c[f]) == norm_text(rep.loc[c["_key"], f]) for f in INFORMATIVE_FIELDS)
        for _, c in copies.iterrows())
    checks["2000 copii verificate aleator au text identic cu randul pastrat"] = ok
    stats["F_checks"] = checks
    for name, passed in checks.items():
        print(f"  [{'OK' if passed else 'ESUAT'}] {name}", file=sys.stderr)
    if not all(checks.values()):
        sys.exit("Verificarile au esuat - nu salvez rezultatul.")

    # --- E. campuri derivate ------------------------------------------------
    out = rep.reset_index(drop=True)
    out["dailymed_url"] = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=" + out.set_id
    out["openfda_url"] = 'https://api.fda.gov/drug/label.json?search=set_id:"' + out.set_id + '"'
    out["n_sections"] = out["_n_sections"]
    out["total_chars"] = sum(out[f].fillna("").str.len() for f in TEXT_FIELDS)
    out["has_boxed_warning"] = out.boxed_warning.notna()
    p99 = out.total_chars.quantile(0.99)
    out["flag_very_long"] = out.total_chars > p99       # outlier: doar marcat, nu sters
    out["flag_few_sections"] = out.n_sections <= 2      # outlier: doar marcat, nu sters
    stats["E_p99_total_chars"] = int(p99)
    stats["E_flag_very_long"] = int(out.flag_very_long.sum())
    stats["E_flag_few_sections"] = int(out.flag_few_sections.sum())
    out["is_homeopathic"] = out.apply(is_homeopathic, axis=1)
    out["n_active_ingredients"] = out.active_ingredients.str.len()
    stats["E_is_homeopathic"] = int(out.is_homeopathic.sum())
    stats["E_many_ingredients_gt10"] = int((out.n_active_ingredients > 10).sum())
    rx = out.product_type == "HUMAN PRESCRIPTION DRUG"
    stats["E_rx_without_drug_interactions"] = int((rx & out.drug_interactions.isna()).sum())
    stats["E_rx_without_drug_interactions_but_precautions"] = int(
        (rx & out.drug_interactions.isna() & out.precautions.notna()).sum())

    first_cols = [
        "drug", "active_ingredients", "is_combination", "brand_name", "generic_name",
        "manufacturer_name", "product_type", "route", "rxcui", "substance_name",
        "set_id", "id", "version", "effective_time", "openfda_last_updated", "fetched_on",
        "source_file", "dailymed_url", "openfda_url",
        "n_copies", "duplicate_set_ids", "all_brand_names", "all_manufacturers",
        "all_ingredient_lists", "n_sections", "total_chars", "has_boxed_warning", "flag_very_long",
        "flag_few_sections", "is_homeopathic", "n_active_ingredients",
    ]
    out = out[first_cols + TEXT_FIELDS].sort_values(["drug", "effective_time"],
                                                     ascending=[True, False])
    out.to_parquet(OUT_DIR / "drug_labels_clean.parquet", index=False)

    # --- G. statistici, esantion, grafice ----------------------------------
    stats["G_final_rows"] = len(out)
    stats["G_final_unique_drug"] = int(out.drug.nunique())
    stats["G_product_type"] = out.product_type.value_counts().to_dict()
    stats["G_combination_share"] = float(out.is_combination.mean())
    stats["G_coverage_before"] = coverage_before
    stats["G_coverage_after"] = {f: float(out[f].notna().mean()) for f in TEXT_FIELDS}
    stats["G_top_duplicated"] = (
        dup_report.groupby("drug").n_copies.sum().sort_values(ascending=False)
        .head(10).to_dict())
    stats["G_median_chars"] = float(out.total_chars.median())
    stats["G_size_mb_parquet"] = round(
        (OUT_DIR / "drug_labels_clean.parquet").stat().st_size / 1e6, 1)
    dl = ROOT / "data" / "interim" / "download_stats.json"
    if dl.exists():
        stats["download"] = json.loads(dl.read_text())
    (OUT_DIR / "cleaning_stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False, default=str))

    sample = pd.concat([
        out[out.product_type == t].sample(20, random_state=42)
        for t in ["HUMAN PRESCRIPTION DRUG", "HUMAN OTC DRUG"]])
    SAMPLE_FILE.parent.mkdir(parents=True, exist_ok=True)
    sample.to_json(SAMPLE_FILE, orient="records", lines=True, force_ascii=False)

    make_figures(stats, out)
    print(json.dumps({k: v for k, v in stats.items() if not k.startswith("G_cov")},
                     indent=2, ensure_ascii=False, default=str), file=sys.stderr)


# ---------------------------------------------------------------------------
SERIES = "#2a78d6"
MUTED = "#c9d9ee"
INK, INK2, SURFACE, GRID = "#0b0b0b", "#52514e", "#fcfcfb", "#e6e5e0"


def _style(ax, title):
    ax.set_facecolor(SURFACE)
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, loc="left", color=INK, fontsize=13, fontweight="bold", pad=12)


def make_figures(stats, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def fmt(n):
        return f"{n:,}".replace(",", ".")

    # 1. Palnia: de la toata baza openFDA la setul final
    c = stats.get("download", {}).get("counts", {})
    steps = []
    if c:
        total = c["0_total_in_openfda"]
        human = total - c["1_removed_no_product_type"] - c["2_removed_not_human_drug"]
        steps += [("Toată baza openFDA", total),
                  ("Medicamente umane\n(Rx + OTC)", human),
                  ("Administrare orală", c["5_kept"])]
    steps += [("Cu informații pentru pacient", stats["B_rows_after"]),
              ("Fără duplicate (set final)", stats["G_final_rows"])]
    fig, ax = plt.subplots(figsize=(9, 4.2), facecolor=SURFACE)
    labels = [s[0] for s in steps][::-1]
    vals = [s[1] for s in steps][::-1]
    ax.barh(labels, vals, color=[SERIES] + [MUTED] * (len(vals) - 1), height=0.6)
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, fmt(v), va="center", color=INK, fontsize=11)
    _style(ax, "De la arhiva openFDA la setul final (nr. prospecte)")
    ax.set_xlim(0, max(vals) * 1.15)
    ax.xaxis.set_major_formatter(lambda x, _: fmt(int(x)))
    ax.tick_params(axis="y", labelsize=11, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "01_funnel.png", dpi=200)
    plt.close(fig)

    # 2. Acoperirea sectiunilor in setul final
    cov = pd.Series(stats["G_coverage_after"]).sort_values()
    fig, ax = plt.subplots(figsize=(9, 9), facecolor=SURFACE)
    ax.barh(cov.index, cov.values * 100, color=SERIES, height=0.65)
    for i, v in enumerate(cov.values):
        ax.text(v * 100 + 1, i, f"{v*100:.0f}%", va="center", color=INK, fontsize=9)
    _style(ax, "Ce procent din prospecte conține fiecare secțiune")
    ax.set_xlim(0, 110)
    ax.tick_params(axis="y", labelsize=9, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "02_section_coverage.png", dpi=200)
    plt.close(fig)

    # 3. Cele mai duplicate substante
    top = pd.Series(stats["G_top_duplicated"]).sort_values()
    fig, ax = plt.subplots(figsize=(9, 4.5), facecolor=SURFACE)
    ax.barh(top.index, top.values, color=SERIES, height=0.6)
    for i, v in enumerate(top.values):
        ax.text(v + top.max() * 0.01, i, fmt(int(v)), va="center", color=INK, fontsize=10)
    _style(ax, "Substanțele cu cele mai multe copii identice ale prospectului")
    ax.set_xlim(0, top.max() * 1.12)
    ax.tick_params(axis="y", labelsize=10, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "03_top_duplicates.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()

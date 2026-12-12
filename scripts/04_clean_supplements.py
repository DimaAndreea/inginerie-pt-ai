import hashlib
import json
import re
import sys
from collections import Counter
from importlib import import_module
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
_dl = import_module("01_download")
_cl = import_module("02_clean")
_sd = import_module("03_download_supplements")

TEXT_FIELDS = _dl.TEXT_FIELDS
INFORMATIVE_FIELDS = _cl.INFORMATIVE_FIELDS
clean_text, norm_text, uniq = _cl.clean_text, _cl.norm_text, _cl.uniq
strip_brand, is_homeopathic = _cl.strip_brand, _cl.is_homeopathic

IN_FILE = ROOT / "data" / "interim" / "supplements_raw.parquet"
OUT_DIR = ROOT / "data" / "processed"
DRUGS_FILE = OUT_DIR / "drug_labels_clean.parquet"
SAMPLE_FILE = ROOT / "data" / "sample" / "supplements_sample.jsonl"
FIG_DIR = ROOT / "docs" / "figures"

EXTRA_TEXT = ["allergen_statements", "other_label_statements"]

# Titluri de pe etichetele de suplimente (sunt deja numele coloanei).
LABEL_TITLES = {
    "dosage_and_administration":
        r"(?:suggested|recommended)\s+(?:use|usage|dose)|directions(?:\s+for\s+use)?|how\s+to\s+use|usage",
    "warnings": r"warnings?|cautions?|precautions?|caution\s*/\s*warning",
    "storage_and_handling": r"storage|store",
    "allergen_statements": r"allergen\s+information|allergy\s+information",
    "inactive_ingredient": r"other\s+ingredients?",
}
LABEL_TITLE_RE = {
    f: re.compile(rf"^\s*(?:{t})\s*[:.\-]\s*", re.I) for f, t in LABEL_TITLES.items()}


def clean_label_text(text, field):
    t = clean_text(text, field)
    if t and field in LABEL_TITLE_RE:
        t = LABEL_TITLE_RE[field].sub("", t, count=1).strip() or None
    return t


# Randurile "Nutrition/Supplement Facts" care descriu valoarea nutritiva, nu o substanta
# activa: calorii, carbohidrati, zahar, grasimi, colesterol, fibre, proteine.
# Calories nu e niciodata substanta activa. Celelalte raman DOAR daca sunt singurele
# ingrediente ale produsului (ex. proteina din whey, fibrele dintr-un supliment de fibre).
CALORIES_RE = re.compile(r"^(?:total\s+)?calories(?:\s+from\s+fat)?(?:\s*\(.*\))?$")
NUTRITION_PANEL_RE = re.compile(
    r"^(?:total\s+|added\s+|dietary\s+|soluble\s+|insoluble\s+)?(?:"
    r"carbohydrates?|sugars?|sugar\s+alcohols?|fat|fats|fat\s*\(unspecified\)"
    r"|saturated\s+fat|trans\s+fat|monounsaturated\s+fat|polyunsaturated\s+fat"
    r"|cholesterol|fiber|fibre|fiber\s*\(unspecified\)|protein|starch|other\s+carbohydrates?"
    r")(?:\s*\(unspecified\))?$")
# Daca produsul are DOAR randuri nutritionale, astea pot fi substanta lui principala.
PRIMARY_PANEL_RE = re.compile(
    r"^(?:total\s+|dietary\s+|soluble\s+|insoluble\s+)?(?:protein|fiber|fibre)(?:\s*\(unspecified\))?$")


def is_nutrition_row(name):
    n = name.strip().lower()
    return bool(CALORIES_RE.match(n) or NUTRITION_PANEL_RE.match(n))


PROTEIN_GROUP_RE = re.compile(r"^(?:total\s+)?protein(?:\s*\(unspecified\))?$")
FIBER_GROUP_RE = re.compile(r"^(?:total\s+|dietary\s+|soluble\s+|insoluble\s+)?fib(?:er|re)(?:\s*\(unspecified\))?$")


def active_ingredients(groups, removed=None, protein_product=False, fiber_product=False):
    """Grupurile DSLD, litere mici, fara randurile de valoare nutritiva.
    La produsele proteice (whey, casein...) proteina E substanta principala, chiar daca
    eticheta mai listeaza sodiu, calciu sau aminoacizi; la fel fibrele la suplimentele de fibre."""
    if not isinstance(groups, str):
        return []
    allg = list(dict.fromkeys(g.strip().lower() for g in groups.split(" | ") if g.strip()))
    no_cal = [g for g in allg if not CALORIES_RE.match(g)]

    def keep(g):
        if not NUTRITION_PANEL_RE.match(g):
            return True
        return (protein_product and PROTEIN_GROUP_RE.match(g)) or (
            fiber_product and FIBER_GROUP_RE.match(g))

    active = ([g for g in no_cal if keep(g)]
              or [g for g in no_cal if PRIMARY_PANEL_RE.match(g)]   # doar proteina/fibre
              or no_cal)
    # "protein (unspecified)" -> "protein", "fiber (unspecified)" -> "fiber"
    if removed is not None:
        removed.update(g for g in allg if g not in active)
    norm = {g: ("protein" if PROTEIN_GROUP_RE.match(g) else
                "fiber" if FIBER_GROUP_RE.match(g) else g) for g in active}
    return list(dict.fromkeys(norm[g] for g in active))


def active_forms(substances, active):
    """Forma chimica a fiecarei substante (ex. 'creatine monohydrate', 'creatine hcl'),
    fara formele randurilor nutritionale."""
    if not isinstance(substances, str):
        return []
    out = []
    for s in substances.split(" | "):
        s = s.strip().lower()
        if s and s not in out and not (is_nutrition_row(s) and s not in active):
            out.append(s)
    return out


# --- tipuri de produse (pentru intrebari de tipul "pre-workout + medicamente") ---
PRE_WORKOUT_NAME = re.compile(r"pre[\s\-]?(?:work\s?out|train(?:ing)?|wo\b|session)", re.I)
PRE_WORKOUT_ACTIVES = {
    "beta-alanine", "citrulline", "arginine", "creatine", "taurine", "betaine", "tyrosine",
    "agmatine", "nitrate", "beet", "beetroot", "norvaline", "ornithine", "theacrine",
    "synephrine", "yohimbe", "yohimbine", "dmha", "huperzine a", "alpha-gpc", "choline",
}
FAT_BURNER_NAME = re.compile(r"fat\s*burn|thermogen|weight\s*(?:loss|management)|\bshred|\bcutting\b|\blean\b", re.I)
PROTEIN_NAME = re.compile(r"\bwhey\b|\bcasein\b|\bprotein\b|\bisolate\b", re.I)
FIBER_NAME = re.compile(r"\bfib(?:er|re)\b|psyllium|\binulin\b", re.I)
SLEEP_NAME = re.compile(r"\bsleep\b|\bnight\b|\bpm\b", re.I)


def product_tags(row):
    a, name = set(row["active_ingredients"]), row["brand_name"] if isinstance(row["brand_name"], str) else ""
    powder = row["physical_state"] == "Powder"
    tags = []
    if "creatine" in a:
        tags.append("creatine")
    if PRE_WORKOUT_NAME.search(name) or (
            "caffeine" in a and len(a & PRE_WORKOUT_ACTIVES) >= 2 and powder):
        tags.append("pre_workout")
    if "protein" in a and (powder or PROTEIN_NAME.search(name)):
        tags.append("protein")
    if "caffeine" in a:
        tags.append("caffeine")
    if FAT_BURNER_NAME.search(name):
        tags.append("fat_burner")
    if "melatonin" in a or SLEEP_NAME.search(name):
        tags.append("sleep")
    return tags


# Medicamente / clase numite explicit in atentionarile de pe eticheta.
# (Simplul "if you are taking any medication" NU e o interactiune concreta.)
NAMED_DRUGS = {
    "warfarin / anticoagulants": r"warfarin|coumadin|anticoagul|blood[\s\-]+thinn|anti[\s\-]?platelet|clopidogrel|plavix",
    "aspirin / NSAIDs": r"\baspirin|\bnsaid|ibuprofen|naproxen",
    "MAO inhibitors": r"\bmaois?\b|mao[\s\-]+inhibitor|monoamine\s+oxidase",
    "antidepressants / SSRIs": r"antidepress|\bssris?\b|\bsnris?\b|serotonergic\s+(?:drug|medic)",
    "blood pressure medication": r"blood\s+pressure\s+medic|antihypertens|beta[\s\-]+blocker|ace[\s\-]+inhibitor|calcium[\s\-]+channel",
    "diuretics": r"diuretic",
    "diabetes medication / insulin": r"insulin|diabet\w*\s+medic|hypoglycemic|metformin|blood\s+sugar\s+(?:lowering\s+)?medic",
    "thyroid medication": r"thyroid\s+medic|levothyrox|synthroid|thyroid\s+hormone",
    "heart medication": r"heart\s+medic|digoxin|nitrate\s+medic|nitroglycerin|cardiac\s+medic",
    "stimulants": r"stimulant|amphetamine|methylphenidate|ephedrine|pseudoephedrine",
    "sedatives / sleep medication": r"sedative|sleep(?:ing)?\s+(?:aid|pill|medic)|benzodiazep|tranquiliz|hypnotic",
    "oral contraceptives": r"oral\s+contracep|birth\s+control|contraceptive",
    "immunosuppressants": r"immunosuppress|cyclosporin|tacrolimus",
    "antibiotics": r"antibiotic|tetracycline|quinolone|ciprofloxacin",
    "chemotherapy": r"chemotherap|cancer\s+(?:medic|treatment|drug)",
    "statins / cholesterol medication": r"\bstatin|cholesterol[\s\-]+lowering\s+medic|cholesterol\s+medic",
    "lithium": r"\blithium\b",
    "seizure medication": r"seizure\s+medic|anticonvuls|antiepilep",
    "HIV medication": r"\bhiv\b|protease\s+inhibitor",
    "psychiatric medication": r"psychiatric\s+medic|antipsychot",
    "PDE5 inhibitors": r"sildenafil|tadalafil|viagra|cialis|erectile\s+dysfunction\s+medic",
    "hormone therapy": r"hormone\s+(?:therapy|replacement)|estrogen\s+(?:therapy|medic)|testosterone\s+(?:therapy|replacement)",
    "caffeine / other caffeine sources": r"other\s+(?:sources\s+of\s+)?caffeine|caffeine[\s\-]+containing|caffeinated",
}
NAMED_DRUGS_RE = {k: re.compile(v, re.I) for k, v in NAMED_DRUGS.items()}


def named_drugs(text):
    if not isinstance(text, str):
        return []
    return [k for k, rx in NAMED_DRUGS_RE.items() if rx.search(text)]


def text_key(row):
    """Ca la prospecte: substantele + TOATE sectiunile de text (+ textele in plus de
    pe eticheta), fara lista de ingrediente care incepe cu numele comercial."""
    h = hashlib.sha1()
    h.update(row["drug"].encode())
    for f in TEXT_FIELDS + EXTRA_TEXT:
        if f == "spl_product_data_elements":
            continue
        v = row[f]
        h.update(b"\x00")
        if isinstance(v, str):
            h.update(norm_text(v).encode())
    return h.hexdigest()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    stats = {}
    df = pd.read_parquet(IN_FILE)
    stats["0_input_rows"] = len(df)
    stats["0_input_unique_set_id"] = int(df.set_id.nunique())
    print(f"Intrare: {len(df)} etichete de suplimente", file=sys.stderr)

    # --- A. curatare text --------------------------------------------------
    all_text = TEXT_FIELDS + EXTRA_TEXT
    stats["A_chars_before"] = int(sum(df[f].fillna("").str.len().sum() for f in all_text))
    coverage_before = {f: float(df[f].notna().mean()) for f in TEXT_FIELDS}
    for f in all_text:
        df[f] = [clean_label_text(v, f) for v in df[f]]
    stats["A_chars_after"] = int(sum(df[f].fillna("").str.len().sum() for f in all_text))

    # --- B. etichete fara informatie ---------------------------------------
    empty = df[INFORMATIVE_FIELDS].isna().all(axis=1)
    removed = df[empty].copy()
    removed["dsld_url"] = "https://dsld.od.nih.gov/label/" + removed.set_id
    removed[["set_id", "brand_name", "manufacturer_name", "supplement_category",
             "dsld_url"]].to_csv(OUT_DIR / "supplements_removed_empty.csv", index=False)
    df = df[~empty].reset_index(drop=True)
    stats["B_removed_empty"] = int(empty.sum())
    stats["B_rows_after"] = len(df)

    # --- C. substante -------------------------------------------------------
    removed_nutr = Counter()
    acts = []
    for g, cat, name in zip(df.ingredient_groups, df.supplement_category, df.brand_name):
        cat = cat.lower() if isinstance(cat, str) else ""
        name = name if isinstance(name, str) else ""
        rm = set()
        acts.append(active_ingredients(
            g, rm,
            protein_product="protein" in cat or bool(PROTEIN_NAME.search(name)),
            fiber_product="fiber" in cat or bool(FIBER_NAME.search(name))))
        removed_nutr.update(rm)
    df["active_ingredients"] = acts
    df["active_forms"] = [active_forms(s, a) for s, a in zip(df.substance_name, df.active_ingredients)]
    df["drug"] = [" + ".join(sorted(a)) if a else "" for a in df.active_ingredients]
    df["is_combination"] = df.active_ingredients.str.len() > 1
    stats["C_unique_drug"] = int(df.drug.nunique())
    stats["C_missing_ingredient_groups"] = int(df.ingredient_groups.isna().sum())
    stats["C_nutrition_rows_removed_from_active"] = dict(removed_nutr.most_common(40))

    # --- D. deduplicare exacta ---------------------------------------------
    df["_key"] = df.apply(text_key, axis=1)
    df["_n_sections"] = df[INFORMATIVE_FIELDS].notna().sum(axis=1)
    df["_ingredients"] = [strip_brand(e, b if isinstance(b, str) else None) for e, b in
                          zip(df.spl_product_data_elements, df.brand_name)]
    df["_id_num"] = pd.to_numeric(df.set_id, errors="coerce").fillna(0)
    # Reprezentantul grupului: cea mai recenta intrare in DSLD, apoi cea mai completa.
    df = df.sort_values(["_key", "effective_time", "_n_sections", "_id_num"],
                        ascending=[True, False, False, False], na_position="last")
    groups = df.groupby("_key", sort=False)
    agg = groups.agg(
        n_copies=("set_id", "size"),
        all_set_ids=("set_id", list),
        all_brand_names=("brand_name", uniq),
        all_manufacturers=("manufacturer_name", uniq),
        # isinstance(str): in pandas 3 valorile lipsa sunt NaN (adevarat ca bool), nu None
        all_ingredient_lists=("_ingredients",
                              lambda s: list(dict.fromkeys(x for x in s if isinstance(x, str) and x))),
        all_upc_sku=("upc_sku", uniq),
    )
    rep = groups.head(1).set_index("_key").join(agg)
    rep["duplicate_set_ids"] = [
        [s for s in ids if s != own] for ids, own in zip(rep.all_set_ids, rep.set_id)]
    dup_report = rep[rep.n_copies > 1][["drug", "n_copies", "set_id", "all_brand_names",
                                        "all_manufacturers", "duplicate_set_ids"]]
    dup_report.sort_values("n_copies", ascending=False).to_csv(
        OUT_DIR / "supplements_duplicate_groups.csv", index=False)
    stats["D_duplicate_groups"] = int((rep.n_copies > 1).sum())
    stats["D_rows_merged_away"] = int((rep.n_copies - 1).sum())
    stats["D_rows_after"] = len(rep)

    # --- F. verificari automate --------------------------------------------
    checks = {}
    before_ids = set(df.set_id)
    after_ids = [s for ids in rep.all_set_ids for s in ids]
    checks["fiecare set_id apare exact o data in rezultat"] = (
        len(after_ids) == len(set(after_ids)) == len(before_ids)
        and set(after_ids) == before_ids)
    checks["niciun supliment (drug) nu a disparut la deduplicare"] = set(df.drug) == set(rep.drug)
    checks["niciun nume de produs nu s-a pierdut"] = (
        set(uniq(df.brand_name)) == set(b for l in rep.all_brand_names for b in l))
    checks["niciun producator nu s-a pierdut"] = (
        set(uniq(df.manufacturer_name)) == set(m for l in rep.all_manufacturers for m in l))
    checks["nicio lista de ingrediente (alergeni) nu s-a pierdut"] = (
        set(df._ingredients.dropna()) == set(x for l in rep.all_ingredient_lists for x in l))
    checks["niciun avertisment despre medicamente nu s-a pierdut"] = (
        set(df.drug_interactions.dropna().map(norm_text))
        <= set(rep.drug_interactions.dropna().map(norm_text)))
    stats["D_groups_with_different_ingredients"] = int(
        (rep.all_ingredient_lists.str.len() > 1).sum())
    multi = df[df._key.isin(rep.index[rep.n_copies > 1])]
    copies = multi.sample(min(2000, len(multi)), random_state=0)
    checks["2000 copii verificate aleator au text identic cu randul pastrat"] = all(
        all(norm_text(c[f]) == norm_text(rep.loc[c["_key"], f])
            for f in INFORMATIVE_FIELDS + EXTRA_TEXT)
        for _, c in copies.iterrows())
    stats["F_checks"] = checks
    for name, passed in checks.items():
        print(f"  [{'OK' if passed else 'ESUAT'}] {name}", file=sys.stderr)
    if not all(checks.values()):
        sys.exit("Verificarile au esuat - nu salvez rezultatul.")

    # --- E. campuri derivate ------------------------------------------------
    out = rep.reset_index(drop=True)
    out["source"] = "nih_dsld"
    out["dailymed_url"] = None      # suplimentele nu sunt in DailyMed / openFDA
    out["openfda_url"] = None
    out["dsld_url"] = "https://dsld.od.nih.gov/label/" + out.set_id
    out["dsld_api_url"] = "https://api.ods.od.nih.gov/dsld/v9/label/" + out.set_id
    out["n_sections"] = out["_n_sections"]
    out["total_chars"] = sum(out[f].fillna("").str.len() for f in TEXT_FIELDS)
    out["has_boxed_warning"] = out.boxed_warning.notna()
    p99 = out.total_chars.quantile(0.99)
    out["flag_very_long"] = out.total_chars > p99
    out["flag_few_sections"] = out.n_sections <= 2
    out["is_homeopathic"] = out.apply(is_homeopathic, axis=1)
    out["n_active_ingredients"] = out.active_ingredients.str.len()
    out["mentions_medication"] = out.drug_interactions.notna()
    # Doar textul atentionarilor (nu si marketingul, unde "supports healthy blood
    # pressure" ar parea o mentiune de medicament).
    out["interaction_named_drugs"] = [named_drugs(w) for w in out.warnings]
    out["names_specific_drug"] = out.interaction_named_drugs.str.len() > 0
    out["flag_no_active_ingredient"] = out.n_active_ingredients == 0
    out["product_tags"] = out.apply(product_tags, axis=1)
    # generic_name / substance_name: doar substantele active (fara randurile nutritionale)
    out["generic_name"] = [" | ".join(a).upper() or None for a in out.active_ingredients]
    out["substance_name"] = [" | ".join(f).upper() or None for f in out.active_forms]
    stats["E_names_specific_drug"] = int(out.names_specific_drug.sum())
    stats["E_named_drug_classes"] = out.interaction_named_drugs.explode().value_counts().to_dict()
    stats["E_flag_no_active_ingredient"] = int(out.flag_no_active_ingredient.sum())
    stats["E_product_tags"] = out.product_tags.explode().value_counts().to_dict()
    stats["E_p99_total_chars"] = int(p99)
    stats["E_flag_very_long"] = int(out.flag_very_long.sum())
    stats["E_flag_few_sections"] = int(out.flag_few_sections.sum())
    stats["E_is_homeopathic"] = int(out.is_homeopathic.sum())
    stats["E_many_ingredients_gt10"] = int((out.n_active_ingredients > 10).sum())
    stats["E_mentions_medication"] = int(out.mentions_medication.sum())
    stats["E_has_boxed_warning_iron"] = int(out.has_boxed_warning.sum())

    first_cols = [
        "drug", "active_ingredients", "is_combination", "brand_name", "generic_name",
        "manufacturer_name", "product_type", "route", "rxcui", "substance_name",
        "set_id", "id", "version", "effective_time", "openfda_last_updated", "fetched_on",
        "source_file", "dailymed_url", "openfda_url",
        "n_copies", "duplicate_set_ids", "all_brand_names", "all_manufacturers",
        "all_ingredient_lists", "n_sections", "total_chars", "has_boxed_warning", "flag_very_long",
        "flag_few_sections", "is_homeopathic", "n_active_ingredients",
    ]
    supp_cols = [
        "source", "dsld_url", "dsld_api_url", "supplement_category", "physical_state",
        "claim_types", "target_groups", "upc_sku", "all_upc_sku", "off_market",
        "mentions_medication", "names_specific_drug", "interaction_named_drugs",
        "product_tags", "active_forms", "flag_no_active_ingredient",
        "ingredient_groups", "statement_types",
    ] + EXTRA_TEXT
    out = out[first_cols + TEXT_FIELDS + supp_cols].sort_values(
        ["drug", "effective_time"], ascending=[True, False])
    out_file = OUT_DIR / "supplement_labels_clean.parquet"
    out.to_parquet(out_file, index=False)

    # --- set combinat medicamente + suplimente -----------------------------
    if DRUGS_FILE.exists():
        drugs = pd.read_parquet(DRUGS_FILE)
        drugs.insert(0, "source", "openfda_drug_label")
        drugs["label_url"] = drugs["dailymed_url"]
        supp = out.copy()
        supp["label_url"] = supp["dsld_url"]
        cols = list(drugs.columns) + [c for c in supp.columns if c not in drugs.columns]
        for c in ["set_id", "id", "version", "effective_time", "rxcui"]:
            drugs[c] = drugs[c].map(lambda v: None if pd.isna(v) else str(v))
        both = pd.concat([drugs, supp[[c for c in cols if c in supp.columns]]],
                         ignore_index=True)[cols]
        both.to_parquet(OUT_DIR / "all_labels_clean.parquet", index=False)
        stats["G_combined_rows"] = len(both)
        stats["G_combined_by_source"] = both.source.value_counts().to_dict()
        print(f"Set combinat: {len(both)} randuri -> all_labels_clean.parquet", file=sys.stderr)
    else:
        print(f"(nu exista {DRUGS_FILE.name}; rulati 02_clean.py pentru setul combinat)",
              file=sys.stderr)

    # --- G. statistici, esantion, grafice ----------------------------------
    stats["G_final_rows"] = len(out)
    stats["G_final_unique_drug"] = int(out.drug.nunique())
    stats["G_supplement_category"] = out.supplement_category.value_counts().to_dict()
    stats["G_physical_state"] = out.physical_state.value_counts().to_dict()
    stats["G_combination_share"] = float(out.is_combination.mean())
    stats["G_coverage_before"] = coverage_before
    stats["G_coverage_after"] = {f: float(out[f].notna().mean()) for f in TEXT_FIELDS}
    stats["G_top_duplicated"] = (dup_report.groupby("drug").n_copies.sum()
                                 .sort_values(ascending=False).head(10).to_dict())
    stats["G_top_ingredients"] = (out.active_ingredients.explode().value_counts()
                                  .head(20).to_dict())
    stats["G_median_chars"] = float(out.total_chars.median())
    stats["G_size_mb_parquet"] = round(out_file.stat().st_size / 1e6, 1)
    dl = ROOT / "data" / "interim" / "supplements_download_stats.json"
    if dl.exists():
        stats["download"] = json.loads(dl.read_text())
    (OUT_DIR / "supplements_cleaning_stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False, default=str))

    # esantion: 40 de randuri, cat mai variat pe categorii
    n = min(40, len(out))
    sample = (out.groupby("supplement_category", group_keys=False, dropna=False)
              .apply(lambda g: g.sample(min(len(g), max(1, n // max(1, out.supplement_category.nunique()))),
                                        random_state=42)))
    if len(sample) < n:
        sample = pd.concat([sample, out.drop(sample.index).sample(n - len(sample), random_state=42)])
    SAMPLE_FILE.parent.mkdir(parents=True, exist_ok=True)
    sample.head(n).to_json(SAMPLE_FILE, orient="records", lines=True, force_ascii=False)

    make_figures(stats, out)
    print(json.dumps({k: v for k, v in stats.items() if not k.startswith(("G_cov", "download"))},
                     indent=2, ensure_ascii=False, default=str), file=sys.stderr)


def make_figures(stats, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    SERIES, MUTED, INK, SURFACE = _cl.SERIES, _cl.MUTED, _cl.INK, _cl.SURFACE

    def fmt(n):
        return f"{n:,}".replace(",", ".")

    c = stats.get("download", {}).get("counts", {})
    steps = []
    if c:
        steps += [("Toată baza DSLD", c["0_total_in_dsld"]),
                  ("Pe piață, cu Supplement Facts", c.get("4_kept", 0))]
    steps += [("Cu informații utile", stats["B_rows_after"]),
              ("Fără duplicate (set final)", stats["G_final_rows"])]
    fig, ax = plt.subplots(figsize=(9, 3.8), facecolor=SURFACE)
    labels, vals = [s[0] for s in steps][::-1], [s[1] for s in steps][::-1]
    ax.barh(labels, vals, color=[SERIES] + [MUTED] * (len(vals) - 1), height=0.6)
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, fmt(v), va="center", color=INK, fontsize=11)
    _cl._style(ax, "De la baza DSLD la setul final (nr. etichete de suplimente)")
    ax.set_xlim(0, max(vals) * 1.15)
    ax.xaxis.set_major_formatter(lambda x, _: fmt(int(x)))
    ax.tick_params(axis="y", labelsize=11, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "04_supplements_funnel.png", dpi=200)
    plt.close(fig)

    cov = pd.Series(stats["G_coverage_after"])
    cov = cov[cov > 0].sort_values()
    fig, ax = plt.subplots(figsize=(9, 0.45 * len(cov) + 1.5), facecolor=SURFACE)
    ax.barh(cov.index, cov.values * 100, color=SERIES, height=0.65)
    for i, v in enumerate(cov.values):
        ax.text(v * 100 + 1, i, f"{v*100:.0f}%", va="center", color=INK, fontsize=9)
    _cl._style(ax, "Ce procent din etichetele de suplimente conține fiecare secțiune")
    ax.set_xlim(0, 110)
    ax.tick_params(axis="y", labelsize=9, labelcolor=INK)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "05_supplements_section_coverage.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()

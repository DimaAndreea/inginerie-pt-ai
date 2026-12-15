import argparse
import io
import json
import re
import sys
import time
import zipfile
from collections import Counter
from datetime import datetime, timezone
from importlib import import_module
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
_dl = import_module("01_download")
TEXT_FIELDS = _dl.TEXT_FIELDS
META_FIELDS = _dl.META_FIELDS
OPENFDA_FIELDS = _dl.OPENFDA_FIELDS

RAW_DIR = ROOT / "data" / "raw" / "dsld"
INTERIM_DIR = ROOT / "data" / "interim"
API_BASE = "https://api.ods.od.nih.gov/dsld/v9"
PRODUCT_TYPE = "DIETARY SUPPLEMENT"

# Coloane in plus fata de prospecte (specifice suplimentelor).
EXTRA_FIELDS = [
    "supplement_category",   # productType DSLD (ex. "Amino Acid/Protein", "Botanical")
    "physical_state",        # Capsule, Powder, Tablet or Pill, ...
    "claim_types",           # tipuri de afirmatii (Structure/Function, Nutrient, ...)
    "target_groups",         # grupuri tinta de pe eticheta (Adult, Pregnant, ...)
    "upc_sku",
    "off_market",
    "allergen_statements",   # "Contains: milk, soy" / "Does not contain gluten"
    "other_label_statements",  # restul textului de pe eticheta (fara disclaimer-ul FDA)
    "ingredient_groups",     # grupurile DSLD ale ingredientelor active (nume standard)
    "statement_types",       # tipurile de statements de pe eticheta (pentru verificare)
]
COLUMNS = META_FIELDS + ["openfda_last_updated", "fetched_on", "source_file"] \
    + OPENFDA_FIELDS + TEXT_FIELDS + EXTRA_FIELDS

# --- rutarea "statements" -------------------------------------------------------
# Ordinea conteaza: prima regula care se potriveste pe `type` decide.
STATEMENT_ROUTES = [
    (re.compile(r"^fda disclaimer", re.I), None),                 # text standard, identic peste tot
    (re.compile(r"^general:\s*product/version code", re.I), None),  # e deja in `version`
    (re.compile(r"directions|suggested|recommended|usage", re.I), "dosage_and_administration"),
    (re.compile(r"^precaution", re.I), "warnings"),
    (re.compile(r"^storage", re.I), "storage_and_handling"),
    (re.compile(r"^formula re", re.I), "allergen_statements"),
    (re.compile(r"claim|structure/function", re.I), "indications_and_usage"),
]
ASK_DOCTOR_TYPE = re.compile(r"pregnan|nursing|prescription|medication|medical condition", re.I)

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")
MEDICATION_RE = re.compile(
    r"\bmedication|\bmedicine|\bdrugs?\b|prescription|\bmaoi|anticoagulant|blood[- ]thinn"
    r"|warfarin|coumadin|antidepress|\bssri|insulin|diabet\w* medic|chemotherap"
    r"|immunosuppress|blood pressure medic|thyroid medic|birth control|oral contracep"
    r"|\binteract", re.I)
PREGNANCY_RE = re.compile(r"pregnan|nursing|breast[- ]?feed|lactat", re.I)
CHILDREN_REACH_RE = re.compile(r"reach of children", re.I)
IRON_WARNING_RE = re.compile(r"accidental overdose of iron", re.I)


# Abrevieri dupa care punctul NU incheie propozitia ("St. John's Wort", "Dr. ...").
ABBREV_RE = re.compile(
    r"(?:\b(?:st|dr|mr|mrs|ms|no|vs|approx|incl|e\.g|i\.e|etc|fl|oz|tbsp|tsp|mg|mcg)|\b[A-Z])\.$",
    re.I)


def sentences(text):
    out = []
    for part in SENT_SPLIT.split(text):
        part = part.strip()
        if not part:
            continue
        if out and ABBREV_RE.search(out[-1]):
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def pick(sents, rx):
    out = [s for s in sents if rx.search(s)]
    return " ".join(dict.fromkeys(out)) or None


def join(parts, sep="\n\n"):
    parts = [p.strip() for p in parts if isinstance(p, str) and p.strip()]
    return sep.join(dict.fromkeys(parts)) or None


# --- Supplement Facts -------------------------------------------------------------
def fmt_num(x):
    if x is None:
        return ""
    return f"{x:g}" if isinstance(x, (int, float)) else str(x)


def walk_rows(rows, depth=0):
    """Ingredientele din Supplement Facts, inclusiv cele din amestecuri (nestedRows)."""
    for r in sorted(rows or [], key=lambda r: r.get("order") or 0):
        yield depth, r
        yield from walk_rows(r.get("nestedRows"), depth + 1)


def render_amount(row):
    q = [x for x in (row.get("quantity") or []) if (x.get("servingSizeOrder") or 1) == 1]
    if not q:
        return ""
    q = q[0]
    if q.get("quantity") in (None, 0) and not q.get("unit"):
        return ""
    s = f"{q.get('operator') if q.get('operator') not in (None, '=') else ''}" \
        f"{fmt_num(q.get('quantity'))} {q.get('unit') or ''}".strip()
    dv = [d for d in (q.get("dailyValueTargetGroup") or []) if d.get("percent") is not None]
    if dv:
        s += f" ({fmt_num(dv[0]['percent'])}% DV)"
    return s


def render_facts(label):
    lines = []
    for depth, r in walk_rows(label.get("ingredientRows")):
        forms = ", ".join(f["name"] for f in (r.get("forms") or []) if f.get("name"))
        name = r.get("name") or ""
        if forms:
            name += f" (as {forms})"
        amt = render_amount(r)
        # ingredientele dintr-un amestec: prefixate cu "-" (cate unul pe nivel)
        lines.append(("-" * depth + " " if depth else "") + f"{name} {amt}".strip())
    return "\n".join(lines) or None


def active_groups(label):
    """Ingredientele active (nume standard DSLD = ingredientGroup). Amestecurile
    (category == blend) nu sunt substante: luam ingredientele din interiorul lor."""
    out = []
    for _, r in walk_rows(label.get("ingredientRows")):
        if (r.get("category") or "").lower() == "blend":
            continue
        g = (r.get("ingredientGroup") or r.get("name") or "").strip()
        if g and g not in out:
            out.append(g)
    return out


def substance_names(label):
    out = []
    for _, r in walk_rows(label.get("ingredientRows")):
        if (r.get("category") or "").lower() == "blend":
            continue
        names = [f["name"] for f in (r.get("forms") or []) if f.get("name")] or [r.get("name")]
        for n in names:
            if n and n.upper() not in out:
                out.append(n.upper())
    return out


def other_ingredients(label):
    oi = label.get("otheringredients") or label.get("otherIngredients") or {}
    names = []
    for i in sorted(oi.get("ingredients") or [], key=lambda i: i.get("order") or 0):
        n = i.get("name")
        forms = ", ".join(f["name"] for f in (i.get("forms") or []) if f.get("name"))
        if n:
            names.append(f"{n} ({forms})" if forms else n)
    return join([", ".join(names), oi.get("text")], "\n\n")


def manufacturer(label):
    order = ["Manufacturer", "Distributor", "Packager", "Marketer", "Other"]
    best = None
    for c in label.get("contacts") or []:
        name = ((c.get("contactDetails") or {}).get("name") or "").strip()
        if not name:
            continue
        rank = min((order.index(t) for t in (c.get("types") or []) if t in order), default=9)
        if best is None or rank < best[0]:
            best = (rank, name)
    return best[1] if best else (label.get("brandName") or None)


def dosage_forms(label):
    parts = []
    ps = (label.get("physicalState") or {}).get("langualCodeDescription")
    if ps:
        parts.append(ps + ".")
    for s in label.get("servingSizes") or []:
        q = fmt_num(s.get("minQuantity"))
        if s.get("maxQuantity") not in (None, s.get("minQuantity")):
            q += f"-{fmt_num(s.get('maxQuantity'))}"
        txt = f"Serving size: {q} {s.get('unit') or ''}".strip()
        lo, hi = s.get("minDailyServings"), s.get("maxDailyServings")
        if lo or hi:
            n = fmt_num(lo) if lo == hi or not hi else f"{fmt_num(lo)}-{fmt_num(hi)}"
            txt += f", {n} serving(s) per day"
        parts.append(txt + ".")
    if label.get("servingsPerContainer"):
        parts.append(f"Servings per container: {label['servingsPerContainer']}.")
    nc = "; ".join(n.get("display") for n in (label.get("netContents") or []) if n.get("display"))
    if nc:
        parts.append(f"Net contents: {nc}.")
    return " ".join(parts) or None


def entry_date(label):
    d = label.get("entryDate") or ""
    return d.replace("-", "")[:8] or None


def convert(label, export_date, fetched_on, source_file, type_stats):
    routed = {f: [] for f in TEXT_FIELDS + ["allergen_statements", "other_label_statements"]}
    ask_doctor, precaution_sents, types = [], [], []
    for st in label.get("statements") or []:
        t, notes = (st.get("type") or "").strip(), st.get("notes")
        if not isinstance(notes, str) or not notes.strip():
            continue
        types.append(t)
        target = "other_label_statements"
        for rx, field in STATEMENT_ROUTES:
            if rx.search(t):
                target = field
                break
        type_stats[(t, target or "(ignorat)")] += 1
        if target is None:
            continue
        routed[target].append(notes)
        if target == "warnings":
            precaution_sents += sentences(notes)
            if ASK_DOCTOR_TYPE.search(t):
                ask_doctor.append(notes)

    groups = active_groups(label)
    subst = substance_names(label)
    facts = render_facts(label)
    other = other_ingredients(label)
    lid = str(label.get("id"))
    row = {
        "set_id": lid,
        "id": lid,
        "version": label.get("productVersionCode") or None,
        "effective_time": entry_date(label),
        "openfda_last_updated": export_date,
        "fetched_on": fetched_on,
        "source_file": source_file,
        "brand_name": label.get("fullName") or None,
        "generic_name": " | ".join(groups).upper() or None,
        "manufacturer_name": manufacturer(label),
        "product_type": PRODUCT_TYPE,
        "route": "ORAL",
        "rxcui": None,
        "substance_name": " | ".join(subst) or None,
    }
    for f in TEXT_FIELDS:
        row[f] = join(routed[f])
    row["active_ingredient"] = facts
    row["inactive_ingredient"] = other
    row["dosage_forms_and_strengths"] = dosage_forms(label)
    row["spl_product_data_elements"] = join(
        [label.get("fullName"), " ".join(subst), other], " ")
    row["ask_doctor"] = join(ask_doctor)
    row["drug_interactions"] = pick(precaution_sents, MEDICATION_RE)
    row["pregnancy_or_breast_feeding"] = pick(precaution_sents, PREGNANCY_RE)
    row["keep_out_of_reach_of_children"] = pick(precaution_sents, CHILDREN_REACH_RE)
    row["boxed_warning"] = pick(precaution_sents, IRON_WARNING_RE)
    row["supplement_category"] = (label.get("productType") or {}).get("langualCodeDescription")
    row["physical_state"] = (label.get("physicalState") or {}).get("langualCodeDescription")
    row["claim_types"] = " | ".join(c.get("langualCodeDescription") for c in
                                    (label.get("claims") or []) if c.get("langualCodeDescription")) or None
    row["target_groups"] = " | ".join(t for t in (label.get("targetGroups") or []) if t) or None
    row["upc_sku"] = label.get("upcSku") or None
    row["off_market"] = bool(label.get("offMarket"))
    row["allergen_statements"] = join(routed["allergen_statements"])
    row["other_label_statements"] = join(routed["other_label_statements"])
    row["ingredient_groups"] = " | ".join(groups) or None
    row["statement_types"] = " | ".join(dict.fromkeys(types)) or None
    return row


# --- surse ------------------------------------------------------------------------
def labels_from_bytes(raw):
    data = json.loads(raw)
    if isinstance(data, dict) and "ingredientRows" not in data and "hits" in data:
        data = [h.get("_source", h) for h in data["hits"]]
    for d in data if isinstance(data, list) else [data]:
        if isinstance(d, dict):
            yield d


def labels_from_zip(zf, origin):
    for name in sorted(zf.namelist()):
        base = name.rsplit("/", 1)[-1]
        if "__MACOSX" in name or base.startswith("."):
            continue
        if name.lower().endswith(".json"):
            for lab in labels_from_bytes(zf.read(name)):
                yield lab, f"{origin}!{base}"
        elif name.lower().endswith(".zip"):            # zip in zip
            with zipfile.ZipFile(io.BytesIO(zf.read(name))) as inner:
                yield from labels_from_zip(inner, f"{origin}!{base}")


def labels_from_api(query, max_labels, page=100, pause=0.2):
    sess = requests.Session()
    ids, start = [], 0
    while len(ids) < max_labels:
        r = sess.get(f"{API_BASE}/search-filter", timeout=60, params={
            "q": query, "from": start, "size": page, "status": 2,
            "sort_by": "_score", "sort_order": "desc"})
        r.raise_for_status()
        hits = r.json().get("hits") or []
        if not hits:
            break
        ids += [h["_id"] for h in hits]
        start += page
    for i, lid in enumerate(ids[:max_labels], 1):
        if i % 50 == 0:
            print(f"  API: {i}/{min(len(ids), max_labels)}", file=sys.stderr)
        r = sess.get(f"{API_BASE}/label/{lid}", timeout=60)
        r.raise_for_status()
        yield r.json(), f"api:/label/{lid}"
        time.sleep(pause)


def find_zip(path):
    if path:
        return Path(path)
    zips = sorted(RAW_DIR.glob("*.zip"))
    if not zips:
        sys.exit(
            f"Nu am gasit arhiva DSLD in {RAW_DIR}.\n"
            "Descarc-o de pe https://dsld.od.nih.gov/ (Download -> full database, JSON)\n"
            "si pune .zip-ul acolo, sau ruleaza cu --api-query <termen> pentru un subset.")
    return zips[-1]


def main():
    ap = argparse.ArgumentParser(description="Descarcare etichete de suplimente din NIH DSLD")
    ap.add_argument("--zip", help="arhiva DSLD JSON (implicit: ultimul .zip din data/raw/dsld/)")
    ap.add_argument("--api-query", help="foloseste API-ul DSLD pentru un subset (ex. creatine)")
    ap.add_argument("--api-max", type=int, default=1000, help="max. etichete din API")
    ap.add_argument("--include-off-market", action="store_true",
                    help="pastreaza si produsele retrase de pe piata")
    ap.add_argument("--export-date", help="data versiunii DSLD (implicit: data fisierului)")
    args = ap.parse_args()

    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    fetched_on = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if args.api_query:
        source = f"DSLD API v9, q={args.api_query!r}, max {args.api_max}"
        export_date = args.export_date or fetched_on
        stream = labels_from_api(args.api_query, args.api_max)
    else:
        zpath = find_zip(args.zip)
        source = zpath.name
        export_date = args.export_date or datetime.fromtimestamp(
            zpath.stat().st_mtime, timezone.utc).strftime("%Y-%m-%d")
        zf = zipfile.ZipFile(zpath)
        stream = labels_from_zip(zf, zpath.name)
    print(f"Sursa: {source}", file=sys.stderr)

    stats, type_stats = Counter(), Counter()
    rows, seen = [], set()
    for label, src in stream:
        stats["0_total_in_dsld"] += 1
        if stats["0_total_in_dsld"] % 20000 == 0:
            print(f"  {stats['0_total_in_dsld']} etichete citite", file=sys.stderr)
        if label.get("offMarket") and not args.include_off_market:
            stats["1_removed_off_market"] += 1
            continue
        if not label.get("ingredientRows"):
            stats["2_removed_no_supplement_facts"] += 1
            continue
        if label.get("id") in seen:
            stats["3_removed_same_id_twice"] += 1
            continue
        seen.add(label.get("id"))
        stats["4_kept"] += 1
        rows.append(convert(label, export_date, fetched_on, src, type_stats))

    df = pd.DataFrame(rows, columns=COLUMNS)
    out = INTERIM_DIR / "supplements_raw.parquet"
    df.to_parquet(out, index=False)

    st = pd.DataFrame([(t, f, n) for (t, f), n in type_stats.items()],
                      columns=["statement_type", "mapped_to", "n"]).sort_values("n", ascending=False)
    stats_out = {
        "source": "NIH ODS Dietary Supplement Label Database (DSLD), CC0 1.0",
        "input": source,
        "dsld_export_date": export_date,
        "fetched_on": fetched_on,
        "include_off_market": args.include_off_market,
        "counts": dict(sorted(stats.items())),
        "statement_types": st.to_dict(orient="records"),
    }
    (INTERIM_DIR / "supplements_download_stats.json").write_text(
        json.dumps(stats_out, indent=2, ensure_ascii=False))
    print(json.dumps(stats_out["counts"], indent=2), file=sys.stderr)
    unmapped = st[st.mapped_to == "other_label_statements"].head(15)
    if len(unmapped):
        print("Tipuri de statements nemapate (raman in other_label_statements):", file=sys.stderr)
        print(unmapped.to_string(index=False), file=sys.stderr)
    print(f"Salvat: {out} ({len(df)} randuri)", file=sys.stderr)


if __name__ == "__main__":
    main()

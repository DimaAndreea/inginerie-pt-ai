"""Prospecte orale pierdute pentru ca nu au metadate openFDA (datasheet 6; slide 12).

openFDA nu adauga blocul `openfda` (tip, cale de administrare, substanta) la
181.836 de prospecte, iar 01_download.py le elimina. Ca sa estimam cate ne-ar fi
interesat, citim textul lor si aplicam reguli pe cuvinte:
- "pare oral": tablet, capsule, syrup, by mouth... si NU cream, injection, eye drops...
- scoatem homeopatele si suplimentele;
- comasam copiile identice (acelasi text in toate sectiunile).

Rezultatul e o ESTIMARE: regulile nu au fost verificate de mana.

Implicit foloseste data/interim/no_openfda_candidates.parquet (salvat pe 12 dec.).
Cu --scan reface scanarea din arhivele brute (data/raw/openfda_label, ~10 min).

Ruleaza: python analize/07_prospecte_fara_metadate.py [--scan]
"""
import collections
import hashlib
import re
import sys
import zipfile

import pandas as pd

from common import DRUGS_FILE, INTERIM, RAW, TEXT_FIELDS, load_script, pct, show

CACHE = INTERIM / "no_openfda_candidates.parquet"

ORAL = re.compile(r"\b(tablets?|caplets?|capsules?|softgels?|lozenges?|chewable|by mouth|orally|oral "
                  r"(?:solution|suspension|liquid)|swallow|syrup|gummies|gummy)\b", re.I)
NOT_ORAL = re.compile(r"\b(hand sanitiz\w*|sanitizer|sunscreen|spf ?\d+|apply (?:to|liberally|a thin|evenly|on)|"
                      r"topical|for external use|shampoo|toothpaste|mouthwash|rinse|ophthalmic|eye drops?|"
                      r"nasal spray|lotion|ointment|cream|wipes?|vaginal|rectal|injection|inject|intravenous|skin)\b",
                      re.I)
HOMEO = re.compile(r"homeopathic|\bHPUS\b|\b\d+\s?(?:x|c|ch|ck|lm)\b", re.I)
SUPP = re.compile(r"supplement facts|dietary supplement", re.I)
RX = re.compile(r"\brx only\b|℞", re.I)
OTC = re.compile(r"drug facts", re.I)


def scan_raw():
    """Aceeasi scanare ca pe 12 dec.: citeste toate cele 14 arhive si salveaza candidatii."""
    import ijson
    dl = load_script("01_download.py")
    rows = []
    for zp in sorted((RAW / "openfda_label").glob("*.zip")):
        print(zp.name, file=sys.stderr, flush=True)
        with zipfile.ZipFile(zp) as z, z.open(z.namelist()[0]) as fh:
            for rec in ijson.items(fh, "results.item"):
                if rec.get("openfda"):
                    continue

                def g(k):
                    v = rec.get(k)
                    return " ".join(v) if isinstance(v, list) else (v or "")
                body = " ".join(g(k) for k in ["dosage_and_administration", "indications_and_usage",
                                               "package_label_principal_display_panel",
                                               "spl_unclassified_section", "warnings"])[:20000]
                prod = g("spl_product_data_elements")
                supp = bool(SUPP.search(body + prod))
                homeo = bool(HOMEO.search(body[:5000] + " " + prod))
                oral = bool(ORAL.search(body)) and not NOT_ORAL.search(
                    g("dosage_and_administration") + " " + g("indications_and_usage") + " " + prod)
                if oral or supp:
                    row = {"set_id": rec.get("set_id"), "id": rec.get("id"), "version": rec.get("version"),
                           "effective_time": rec.get("effective_time"), "source_file": zp.name,
                           "is_supp_text": supp, "is_homeo_text": homeo, "is_oral_text": oral,
                           "rx_marker": bool(RX.search(body + prod)), "otc_marker": bool(OTC.search(body)),
                           "package_label": g("package_label_principal_display_panel")[:1500]}
                    for f in TEXT_FIELDS:
                        row[f] = dl.join(rec.get(f))
                    rows.append(row)
    df = pd.DataFrame(rows)
    df.to_parquet(CACHE, index=False)
    return df


def text_key(row, fields):
    h = hashlib.sha1()
    for f in fields:
        v = row[f]
        h.update(b"|")
        if isinstance(v, str):
            h.update(re.sub(r"[^a-z0-9]", "", v.lower()).encode())
    return h.hexdigest()


def run(scan=False):
    c = scan_raw() if scan or not CACHE.exists() else pd.read_parquet(CACHE)
    oral = c[c.is_oral_text]
    cand = c[c.is_oral_text & ~c.is_homeo_text & ~c.is_supp_text]
    skip = {"spl_product_data_elements", "storage_and_handling", "keep_out_of_reach_of_children"}
    fields = [f for f in TEXT_FIELDS if f in c.columns and f not in skip]
    unique = cand.apply(lambda r: text_key(r, fields), axis=1).nunique()
    yc = cand.effective_time.astype(str).str[:4]
    yk = pd.read_parquet(DRUGS_FILE, columns=["effective_time"]).effective_time.astype(str).str[:4]
    return {
        "prospecte salvate din scanare": len(c),
        "par orale dupa text": len(oral),
        "  - homeopate": int((c.is_oral_text & c.is_homeo_text).sum()),
        "  - suplimente": int((c.is_oral_text & c.is_supp_text & ~c.is_homeo_text).sum()),
        "= par medicamente orale": len(cand),
        "  din care cu 'Rx only' / cu 'Drug Facts' (OTC)": f"{int(cand.rx_marker.sum())} / {int(cand.otc_marker.sum())}",
        "unice (fara copii identice)": int(unique),
        "actualizate 2024-2026: pierdute / setul nostru":
            f"{pct((yc >= '2024').sum(), len(yc))}% / {pct((yk >= '2024').sum(), len(yk))}%",
        "exemple (aleator)": cand.spl_product_data_elements.fillna("").str[:40].sample(6, random_state=3).tolist(),
    }


if __name__ == "__main__":
    show("Prospecte fara metadate openFDA", run(scan="--scan" in sys.argv))

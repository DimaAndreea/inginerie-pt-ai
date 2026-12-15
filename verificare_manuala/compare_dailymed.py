"""Compara automat cele 50 de prospecte din checklist_50.csv cu originalul de pe DailyMed.

Pentru fiecare prospect:
  1. descarca XML-ul (SPL) de pe DailyMed (se pastreaza in data/interim/dailymed_50/);
  2. scoate sectiunile dupa codul LOINC (acelasi cod din care openFDA face coloanele noastre);
  3. compara textul fiecarei sectiuni cu coloana noastra: ce parte din textul DailyMed
     se regaseste la noi (bucati de 5 cuvinte consecutive), si invers;
  4. verifica substantele active si marcajul homeopat (categoria de marketing din XML).

Rulare:  .venv\\Scripts\\python.exe -X utf8 verificare_manuala\\compare_dailymed.py
Iesire:  verificare_manuala/checklist_50_auto.csv  si  verificare_manuala/checklist_50_auto_sectiuni.csv
"""
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
ROOT = HERE.parent
CACHE = ROOT / "data/interim/dailymed_50"
CACHE.mkdir(parents=True, exist_ok=True)
NS = {"v3": "urn:hl7-org:v3"}
URL = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls/{}.xml"

# cod LOINC -> coloana noastra (aceleasi coduri pe care le foloseste openFDA)
LOINC = {
    "34066-1": "boxed_warning", "34067-9": "indications_and_usage", "55105-1": "purpose",
    "55106-9": "active_ingredient", "51727-6": "inactive_ingredient",
    "43678-2": "dosage_forms_and_strengths", "34068-7": "dosage_and_administration",
    "34070-3": "contraindications", "43685-7": "warnings_and_cautions", "34071-1": "warnings",
    "42232-9": "precautions", "34072-1": "precautions", "50570-1": "do_not_use",
    "50569-3": "ask_doctor", "50568-5": "ask_doctor_or_pharmacist", "50567-7": "when_using",
    "50566-9": "stop_use", "50565-1": "keep_out_of_reach_of_children",
    "34073-7": "drug_interactions", "34084-4": "adverse_reactions", "34088-5": "overdosage",
    "43684-0": "use_in_specific_populations", "42228-7": "pregnancy",
    "53414-9": "pregnancy_or_breast_feeding", "34080-2": "nursing_mothers",
    "34081-0": "pediatric_use", "34082-8": "geriatric_use", "34076-0": "information_for_patients",
    "68498-5": "patient_medication_information", "42230-3": "spl_patient_package_insert",
    "42231-1": "spl_medguide", "44425-7": "storage_and_handling",
}
# titluri de sectiune OTC scrise ca text la inceputul sectiunii (ex. "Active ingredient (in each tablet)")
HEADING_RE = re.compile(r"^\s*(?:active ingredients?|inactive ingredients?|purposes?|uses?|warnings?|directions"
                        r"|other information|indications and usage)\s*:?", re.I)
OK = 0.90  # sectiune "la fel" daca >= 90% din textul DailyMed se regaseste la noi


def download(set_id):
    path = CACHE / f"{set_id}.xml"
    if not path.exists():
        req = urllib.request.Request(URL.format(set_id), headers={"User-Agent": "dataset-check/1.0"})
        path.write_bytes(urllib.request.urlopen(req, timeout=60).read())
        time.sleep(0.5)
    return ET.parse(path).getroot()


def words(text):
    # litere mici, doar cuvinte; scoatem numerele singure (trimiterile "(2.1)" le-am sters noi)
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if not w.isdigit()]


def shingles(ws, n=5):
    return {tuple(ws[i:i + n]) for i in range(max(len(ws) - n + 1, 1))} if ws else set()


def share(a, b):
    """Ce parte din bucatile lui a se gasesc in b."""
    return len(a & b) / len(a) if a else 1.0


def sections(root):
    out = {}
    for sec in root.iter("{urn:hl7-org:v3}section"):
        code = sec.find("v3:code", NS)
        field = LOINC.get(code.get("code") if code is not None else None)
        if field:
            text = " ".join(sec.itertext())
            title = sec.find("v3:title", NS)
            if title is not None:  # titlul sectiunii il scoatem si noi la curatare
                text = text.replace(" ".join(title.itertext()), " ", 1)
            # unele prospecte OTC scriu titlul ca paragraf obisnuit, nu ca <title>
            text = HEADING_RE.sub(" ", text, count=1)
            out[field] = out.get(field, "") + " " + text
    return out


def main():
    checklist = pd.read_csv(HERE / "checklist_50.csv", encoding="utf-8-sig", dtype=str).fillna("")
    ours = pd.read_parquet(ROOT / "data/processed/drug_labels_clean.parquet").set_index("set_id")
    rows, detail = [], []
    for _, c in checklist.iterrows():
        root = download(c.set_id)
        lab = ours.loc[c.set_id]
        version = root.find("v3:versionNumber", NS).get("value")
        dm = sections(root)

        # 1. substante active
        dm_subst = {n.text.strip().lower() for n in root.iterfind(".//v3:activeIngredientSubstance/v3:name", NS) if n.text}
        drug = str(lab["drug"]).lower()
        missing_subst = sorted(s for s in dm_subst if not set(words(s)) <= set(words(drug)))

        # 2. homeopat (categoria de marketing din XML)
        cats = {a.get("displayName", "").lower() for a in root.iterfind(".//v3:approval/v3:code", NS)}
        dm_homeo = any("homeopathic" in x for x in cats)
        our_homeo = bool(lab["is_homeopathic"])

        # 3. sectiuni
        missing, partial, extra = [], [], []
        for field, text in dm.items():
            dm_sh = shingles(words(text))
            if len(dm_sh) < 3:          # sectiune doar cu titlu, fara continut
                continue
            our_text = lab[field] if isinstance(lab[field], str) else ""
            our_sh = shingles(words(our_text))
            found, ours_in_dm = share(dm_sh, our_sh), share(our_sh, dm_sh)
            detail.append({"nr": c.nr, "set_id": c.set_id, "sectiune": field,
                           "cuvinte_DailyMed": len(words(text)), "cuvinte_la_noi": len(words(our_text)),
                           "din_DailyMed_gasit_la_noi": round(found, 3),
                           "de_la_noi_gasit_in_DailyMed": round(ours_in_dm, 3)})
            if not our_text:
                missing.append(field)
            elif found < OK:
                partial.append(f"{field} ({found:.0%})")
        for field in ours.columns:
            if field in LOINC.values() and isinstance(lab[field], str) and lab[field].strip() and field not in dm:
                extra.append(field)

        same_version = version == str(c.versiune_noastra)
        note = []
        if not same_version:
            note.append(f"DailyMed are versiunea {version}, noi {c.versiune_noastra}")
        if missing:
            note.append("lipsesc la noi: " + ", ".join(missing))
        if partial:
            note.append("text diferit: " + ", ".join(partial))
        if extra:
            note.append("la noi in plus: " + ", ".join(extra))
        if missing_subst:
            note.append("substante negasite in drug: " + ", ".join(missing_subst))
        rows.append({
            "nr": c.nr, "set_id": c.set_id, "drug": c.drug, "brand_name": c.brand_name,
            "product_type": c.product_type, "versiune_noastra": c.versiune_noastra,
            "versiune_DailyMed": version, "aceeasi_versiune": same_version,
            "sectiuni_DailyMed": len([d for d in detail if d["set_id"] == c.set_id]),
            "drug_corect": "da" if not missing_subst else "nu",
            "sectiuni_complete": "da" if not missing else "nu",
            "text_corect": "da" if not partial else "nu",
            "homeopat_corect": "da" if dm_homeo == our_homeo else "nu",
            "homeopat_DailyMed": dm_homeo, "homeopat_la_noi": our_homeo,
            "observatii": "; ".join(note), "dailymed_url": c.dailymed_url,
        })

    res = pd.DataFrame(rows)
    res.to_csv(HERE / "checklist_50_auto.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(detail).to_csv(HERE / "checklist_50_auto_sectiuni.csv", index=False, encoding="utf-8-sig")

    same = res[res.aceeasi_versiune]
    print(f"Prospecte: {len(res)}  (aceeasi versiune ca pe DailyMed: {len(same)})")
    for col in ["drug_corect", "sectiuni_complete", "text_corect", "homeopat_corect"]:
        print(f"  {col:18s} da: {(same[col] == 'da').sum()}/{len(same)}")
    all_ok = same[(same[["drug_corect", "sectiuni_complete", "text_corect", "homeopat_corect"]] == "da").all(axis=1)]
    print(f"  complet corecte: {len(all_ok)}/{len(same)}")
    print("\nProbleme:")
    for _, r in res[res.observatii != ""].iterrows():
        print(f"  {r.nr:>2}. {r.drug[:35]:35s} {r.observatii}")


if __name__ == "__main__":
    main()

"""Face o pagina HTML pentru verificarea manuala a celor 50 de prospecte din checklist_50.csv.

Pagina arata, pentru fiecare prospect, textul NOSTRU pe sectiuni si un buton spre DailyMed.
Omul compara si bifeaza da/nu. Raspunsurile raman salvate in browser; la final butonul
"Descarca CSV" da checklist_50_completat.csv (aceleasi coloane ca checklist_50.csv).

Rulare:  .venv\\Scripts\\python.exe -X utf8 verificare_manuala\\make_review_page.py
Apoi deschide verificare_manuala\\verificare_50.html in browser (dublu-click).
"""
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
ROOT = HERE.parent

checklist = pd.read_csv(HERE / "checklist_50.csv", encoding="utf-8-sig", dtype=str).fillna("")
labels = pd.read_parquet(ROOT / "data/processed/drug_labels_clean.parquet")
labels = labels[labels.set_id.isin(checklist.set_id)].set_index("set_id")

# sectiunile de text, in ordinea din prospect
SECTIONS = [
    "boxed_warning", "indications_and_usage", "purpose", "active_ingredient", "inactive_ingredient",
    "dosage_forms_and_strengths", "dosage_and_administration", "contraindications",
    "warnings_and_cautions", "warnings", "precautions", "do_not_use", "ask_doctor",
    "ask_doctor_or_pharmacist", "when_using", "stop_use", "keep_out_of_reach_of_children",
    "drug_interactions", "adverse_reactions", "overdosage", "use_in_specific_populations",
    "pregnancy", "pregnancy_or_breast_feeding", "nursing_mothers", "pediatric_use",
    "geriatric_use", "information_for_patients", "patient_medication_information",
    "spl_patient_package_insert", "spl_medguide", "storage_and_handling",
]
SECTIONS = [s for s in SECTIONS if s in labels.columns]

items = []
for _, row in checklist.iterrows():
    lab = labels.loc[row.set_id]
    items.append({
        "nr": row.nr,
        "set_id": row.set_id,
        "drug": row.drug,
        "brand_name": row.brand_name,
        "manufacturer": str(lab.get("manufacturer_name") or ""),
        "product_type": row.product_type,
        "is_homeopathic": row.is_homeopathic,
        "titlu_dailymed": row.get("titlu_pe_DailyMed", ""),
        "versiune_noastra": row.get("versiune_noastra", ""),
        "versiune_dailymed": row.get("versiune_DailyMed", ""),
        "url": row.dailymed_url,
        "sections": [[s, lab[s]] for s in SECTIONS if isinstance(lab[s], str) and lab[s].strip()],
    })

COLUMNS = list(checklist.columns)
TEMPLATE = (HERE / "review_template.html").read_text(encoding="utf-8")
html = (TEMPLATE
        .replace("__DATA__", json.dumps(items, ensure_ascii=False).replace("</", "<\\/"))
        .replace("__COLUMNS__", json.dumps(COLUMNS))
        .replace("__ROWS__", json.dumps(checklist.to_dict("records"), ensure_ascii=False).replace("</", "<\\/")))
out = HERE / "verificare_50.html"
out.write_text(html, encoding="utf-8")
print(f"Scris {out} ({len(items)} prospecte, {out.stat().st_size // 1024} KB)")

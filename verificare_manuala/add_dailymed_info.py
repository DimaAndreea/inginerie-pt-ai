"""Ajutor pentru verificarea manuala: pentru cele 50 de prospecte aduce titlul si versiunea
de pe DailyMed (API oficial) si adauga ce avem noi, ca sa se compare rapid."""
from pathlib import Path
import time
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).parent
SECTIONS = ["indications_and_usage", "dosage_and_administration", "contraindications", "warnings",
            "warnings_and_cautions", "drug_interactions", "do_not_use", "ask_doctor",
            "ask_doctor_or_pharmacist", "stop_use", "adverse_reactions"]

chk = pd.read_csv(HERE / "checklist_50.csv", encoding="utf-8-sig", keep_default_na=False)
d = pd.read_parquet(ROOT / "data/processed/drug_labels_clean.parquet").set_index("set_id")

dm_title, dm_ver, our_ver, secs, start = [], [], [], [], []
for sid in chk.set_id:
    r = d.loc[sid]
    try:
        j = requests.get("https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json",
                         params={"setid": sid}, timeout=30).json()["data"]
        dm_title.append(j[0]["title"] if j else "NU MAI EXISTA PE DAILYMED")
        dm_ver.append(str(j[0]["spl_version"]) if j else "")
    except Exception as e:  # noqa
        dm_title.append(f"eroare: {e}"); dm_ver.append("")
    our_ver.append(str(r["version"]))
    secs.append(", ".join(s for s in SECTIONS if isinstance(r[s], str)))
    txt = r["indications_and_usage"] if isinstance(r["indications_and_usage"], str) else (r["purpose"] or "")
    start.append(str(txt)[:250])
    time.sleep(0.2)

chk.insert(4, "titlu_pe_DailyMed", dm_title)
chk.insert(5, "versiune_noastra", our_ver)
chk.insert(6, "versiune_DailyMed", dm_ver)
chk.insert(7, "sectiuni_la_noi", secs)
chk.insert(8, "inceputul_indicatiilor_la_noi", start)
chk.to_csv(HERE / "checklist_50.csv", index=False, encoding="utf-8-sig")
print((chk.versiune_noastra != chk.versiune_DailyMed).sum(), "prospecte au alta versiune pe DailyMed")
print((chk.titlu_pe_DailyMed == "NU MAI EXISTA PE DAILYMED").sum(), "nu mai exista")
print(chk[["nr", "drug", "titlu_pe_DailyMed"]].head(8).to_string(index=False))

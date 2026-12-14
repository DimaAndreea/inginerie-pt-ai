"""Alege 50 de prospecte aleator si scrie un tabel de verificat manual fata de DailyMed."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
df = pd.read_parquet(ROOT / "data/processed/drug_labels_clean.parquet")
s = df.sample(50, random_state=7)
out = pd.DataFrame({
    "nr": range(1, 51),
    "set_id": s.set_id.values,
    "drug": s.drug.values,
    "brand_name": s.brand_name.values,
    "product_type": s.product_type.values,
    "is_homeopathic": s.is_homeopathic.values,
    "n_sections": s.n_sections.values,
    "dailymed_url": s.dailymed_url.values,
    "drug_corect": "",          # da / nu
    "sectiuni_complete": "",    # da / nu (lipseste sau e taiata vreo sectiune?)
    "text_corect": "",          # da / nu (text amestecat, titluri ramase, tabele stricate?)
    "homeopat_corect": "",      # da / nu
    "observatii": "",
})
out.to_csv(Path(__file__).parent / "checklist_50.csv", index=False, encoding="utf-8-sig")
print(out[["nr", "drug", "product_type"]].to_string(index=False))

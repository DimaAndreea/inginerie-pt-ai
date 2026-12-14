"""Prospecte Rx fara sectiunea drug_interactions (datasheet 6; slide 12).

Prospectele in format vechi nu au capitol separat "Drug Interactions": e un
sub-capitol din PRECAUTIONS, deci textul a ajuns in coloana `precautions`.

Ruleaza: python analize/08_rx_fara_interactiuni.py
"""
from common import drugs, flag, show

INTERACT = r"(?i)interact"


def year_median(df):
    return int(df.effective_time.astype(str).str[:4].astype(int).median())


def run():
    d = drugs(["product_type", "is_homeopathic", "drug_interactions", "precautions", "warnings",
               "warnings_and_cautions", "effective_time"])
    rx = d[d.product_type.str.contains("PRESCRIPTION")]
    no_di = rx[rx.drug_interactions.isna()]
    in_prec = no_di.precautions.fillna("").str.contains(INTERACT)
    rest = no_di[~in_prec]
    homeo = flag(rest.is_homeopathic)
    in_warn = (rest.warnings.fillna("") + " " + rest.warnings_and_cautions.fillna("")).str.contains(INTERACT)
    nothing = rest[~homeo & ~in_warn]
    return {
        "Rx total": len(rx),
        "Rx cu drug_interactions": f"{len(rx) - len(no_di)} ({round(100 * (len(rx) - len(no_di)) / len(rx), 1)}%)",
        "Rx fara drug_interactions": len(no_di),
        "  au sectiunea precautions": int(no_di.precautions.notna().sum()),
        "  in precautions scrie despre interactiuni ('interact')": int(in_prec.sum()),
        "  restul": len(rest),
        "    homeopate Rx": int(homeo.sum()),
        "    pomenesc interactiuni in warnings (nehomeopate)": int((~homeo & in_warn).sum()),
        "    nu am gasit nimic despre interactiuni": len(nothing),
        "an median al versiunii (fara drug_interactions / cu)": f"{year_median(no_di)} / "
            f"{year_median(rx[rx.drug_interactions.notna()])}",
    }


if __name__ == "__main__":
    show("Rx fara drug_interactions", run())

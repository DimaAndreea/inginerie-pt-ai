# Ingineria Algoritmilor pentru Sisteme AI


În acest repository vom încărca materialele proiectului realizat pentru curs.


## Echipa

- Chiriac Raluca-Roxana 
- Dima Andreea
- Stan Robert-Ionuț
- Ștefan Ana-Maria


## Documentație

- [Datasheet](<docs/Datasheet 16 dec.pdf>)
- [Propunerea datasetului](docs/data-proposal.md) 
- [Raport de colectare și curățare](docs/cleaning-report.md)
- [Eșantion de date](data/sample/sample.jsonl) 


## Datasetul pe scurt

**Versiunea 1.1** (decembrie 2026): 30.653 de prospecte unice de medicamente umane cu
administrare orală (15.711 cu rețetă, 14.942 fără rețetă). Dintre ele, 6.027 sunt produse
homeopate, marcate cu `is_homeopathic`. **Fără homeopate rămân 24.626 de prospecte, pentru
1.753 de substanțe sau combinații distincte.** Sursa este openFDA Drug Labeling, aflată în domeniul public.

Ce s-a schimbat față de v1.0 (prezentată în noiembrie, 31.011 prospecte): deduplicarea
ignoră și caracterele de formatare (bullet-uri, ghilimele), deci încă 358 de copii au fost
comasate; au apărut coloanele `is_homeopathic` și `n_active_ingredients`.


## Cum se regenerează datele

```bash
pip install -r requirements.txt
python scripts/01_download.py   # descarcă și filtrează arhiva openFDA (~1,8 GB)
python scripts/02_clean.py      # curăță, deduplică, verifică -> data/processed/
```


## Exemplu de utilizare

`examples/usage_example.py` caută într-un medicament și într-un supliment ce spun etichetele
despre interacțiuni și arată ce substanțe se suprapun. Fără argumente rulează scenariul
din prezentare (Accutane + Flintstones Complete):

```bash
python examples/usage_example.py
python examples/usage_example.py warfarin "Ginkgo"     # alt medicament și alt supliment
```

Scriptul folosește reguli pe text, nu un model AI, și nu înlocuiește un medic sau un farmacist.

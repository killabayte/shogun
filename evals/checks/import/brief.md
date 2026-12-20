# Shinobi research

`importer.py` already has an option for invalid rows.

## Findings

- **Alternative** [T1, L1] `importer.py --skip-invalid` handles rows with an invalid quantity. Check: import `data/mixed.csv` with it and read `stock.json`.

## Evidence

- [T1] User message 1
- [L1] repo 1, importer.py lines 10–22

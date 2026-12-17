# One-command loader for the first monthly file (November 2025).
$ErrorActionPreference = 'Stop'
python -m pip install -r requirements.txt
python -m pip install -e .
python -m civicpulse.load_month --file data/raw/AEFS_requests_2025_11.csv

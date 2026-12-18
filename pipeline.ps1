# Load all twelve monthly AEFS exports.
$ErrorActionPreference = 'Stop'
python -m pip install -r requirements.txt
python -m pip install -e .
python -m civicpulse.load_all_months

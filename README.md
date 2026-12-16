# CivicPulse

Python 3.11+ starter project with a Dockerfile, Windows-friendly one-command pipeline stub, and GitHub Actions CI.

## Requirements

- Python 3.11 or newer
- Git
- Docker (optional; only needed to build the container)

## Windows PowerShell quick start

If multiple versions of Python are installed, select 3.11 explicitly:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
python -m pip install -r requirements.txt
.\pipeline.ps1
```

If your installed Python is 3.12 or newer instead, use `py -3.12 -m venv .venv` or `python -m venv .venv` with a verified version of 3.11+.

If PowerShell prevents activation, you can still run the pipeline without activating the environment:

```powershell
.\.venv\Scripts\python.exe --version
powershell -NoProfile -ExecutionPolicy Bypass -File .\pipeline.ps1
```

The pipeline stub prints `CivicPulse pipeline stub executed successfully.` and exits with code 0. It does not require Make, Chocolatey, or Docker. Lint, tests, and Docker build are future extensions.

## Docker (optional)

```powershell
docker build -t civicpulse .
docker run --rm civicpulse
```

## Push to GitHub

Create an **empty** repository inside your GitHub team/organization, then in this extracted folder run:

```powershell
git init
git add .
git commit -m "Initialize CivicPulse Python project"
git branch -M main
git remote add origin https://github.com/OWNER/CivicPulse.git
git push -u origin main
```

Replace `OWNER` with your GitHub username or organization. If Git has not been configured, set `git config --global user.name` and `git config --global user.email` first.

## Acceptance checks

1. Open the GitHub repo and confirm `README.md` and `requirements.txt` are present.
2. In the Python virtual environment run `python --version`; confirm it prints Python 3.11 or newer.
3. Run `.\pipeline.ps1`; confirm the success message and a zero exit code.

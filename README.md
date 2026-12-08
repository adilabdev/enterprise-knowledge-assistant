# Enterprise Knowledge Assistant

## Kurulum (Windows PowerShell, proje klasorunde)
Gerekli: Python 3.12, Git, Docker Desktop.

    py -3.12 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install --no-cache-dir -r requirements.txt
    Copy-Item .env.example .env      # sonra .env icindeki sifreyi degistir
    docker compose up -d
    docker compose ps
    pytest -q
    uvicorn app.main:app --reload

Tarayici: http://127.0.0.1:8000/health, /health/ready ve /docs

Activate.ps1 engellenirse: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned

## C: diski icin (ilk `docker compose up` ONCESI)
Docker Desktop > Settings > Resources > Advanced > Disk image location > E: surucusu.

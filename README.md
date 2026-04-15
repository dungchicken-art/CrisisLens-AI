# CrisisLens AI

CrisisLens AI la mot du an theo doi khung hoang theo huong production-minded, tap trung truoc het vao Iran va tac dong toan cau. Codebase nay cung cap:

- backend FastAPI;
- luu tru SQLite de chay local nhanh;
- pipeline ingest tu bootstrap dataset va san sang mo rong sang GDELT / RSS;
- event clustering, claim extraction va evidence scoring;
- dashboard frontend tinh de xem event, nguon, impact va hoi dap grounded.

## Kien truc

- `app/main.py`: khoi dong API va trang dashboard.
- `app/services/ingest.py`: registry provider va luong ingest.
- `app/services/clustering.py`: gom bai viet thanh su kien.
- `app/services/scoring.py`: cham diem bang chung.
- `app/services/qa.py`: tra loi grounded tren event va citation.
- `app/providers/`: ket noi bootstrap JSON, RSS va GDELT.
- `app/static/`: dashboard.

## Chay bang Docker

```bash
docker compose up --build
```

Sau do mo [http://localhost:8000](http://localhost:8000).

## Chay bang Python local

Can Python 3.12+.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## API chinh

- `GET /api/health`
- `GET /api/overview`
- `GET /api/events`
- `GET /api/events/{event_id}`
- `GET /api/sources`
- `GET /api/pipeline/runs`
- `POST /api/ask`
- `POST /api/pipeline/refresh-bootstrap`
- `POST /api/pipeline/refresh-live`

## Du lieu

Luu y quan trong:

- bootstrap dataset chi dung de khoi dong local nhanh;
- codebase da co san provider va schema cho luong du lieu lon;
- de mo rong, ban co the bat them GDELT va RSS ingest trong `app/services/ingest.py`.

## Buoc tiep theo hop ly

1. doi SQLite sang PostgreSQL + pgvector;
2. bo sung worker schedule voi Prefect / Airflow;
3. them auth va alerting;
4. thay grounded QA bang LLM + RAG co citation;
5. ingest them ACLED, EIA va maritime data co license.

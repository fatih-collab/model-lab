# Arsitektur Sistem & Alur Kerja GlowMatch

Dokumen ini merangkum arsitektur sistem GlowMatch (baik mode **produksi daring** maupun **Docker Compose lokal**), alur pengguna dari awal sampai hasil warna, serta struktur modul kode di repositori.

---

## 1. Arsitektur Sistem

![Arsitektur Sistem GlowMatch](./assets/arsitektur.svg)

GlowMatch terdiri atas lima komponen utama:

| Komponen | Deployment Produksi | Deployment Lokal (Docker Compose) |
|---|---|---|
| **Frontend (SPA)** | React 19 + Vite di-build statis (`npm run build`), di-hosting di Rumahweb.id (LiteSpeed, HTTPS) pada `glowmatch.balitara.com` | Container `glowmatch-web` (`nginx` melayani `dist/` + reverse proxy `/api/*` ke `api:8000`) |
| **Backend API & ML** | Hugging Face Spaces `mautobat04/glowmatch-api` (`app.py`, Gradio + router FastAPI `/api/*`, Python 3.12, CPU) | Container `glowmatch-api` (`uvicorn app.main:app`, PyTorch CPU, OpenCV YuNet) |
| **Artefak Model** | Hugging Face Model Hub (`mautobat04/glowmatch-models`, Git LFS), diunduh otomatis saat startup via `snapshot_download` | Volume host `backend/models/` (`undertone/`, `season/`, `pyfacer/`, `hf_cache/`) |
| **Database** | Neon PostgreSQL (`GLOWMATCH_DATABASE_URL`) | Neon PostgreSQL atau container `postgres:16-alpine` (`--profile local-db`) |
| **Layanan Chat AI (Opsional)** | Endpoint OpenAI-compatible (`9router`) + generator gambar outfit | `9router` di host (`http://host.docker.internal:20128/v1`) |
| **TLS / HTTPS** | HTTPS otomatis di Rumahweb.id & HF Spaces | Container `caddy:2-alpine` (`--profile tls`, Let's Encrypt) |

> **Catatan kamera browser:** Browser modern hanya mengizinkan akses kamera (`getUserMedia`) pada konteks aman (**HTTPS** atau `localhost`). Karena itu deployment publik wajib menggunakan HTTPS.

### Mode Docker Compose Lokal (`docker-compose.yml`)

```text
Browser (kamera) ──HTTPS──▶ caddy (opsional, profil tls)
                              │
                              ▼
                     web: nginx  ── file statis React (Vite build)
                              │  /api/*
                              ▼
                     api: FastAPI + PyTorch CPU  ◀── volume: backend/models/{undertone,season,pyfacer,hf_cache}
                              │
                              ├──▶ PostgreSQL (Neon / profil local-db)
                              └──▶ 9router LLM (opsional, via host.docker.internal)
```

---

## 2. Alur Pengguna

![Flowchart Alur Pengguna GlowMatch](./assets/flow.svg)

1. **Landing (`/`)** — Halaman pembuka layar penuh dengan logo 3D interaktif (*Three.js*).
2. **Lengkapi Profil (`/lengkapi-profil`)** — Pengguna mengisi nama, gender, dan usia tanpa perlu membuat akun atau login. Backend membuat sesi otomatis berbasis token (`user_sessions`) dan menandai `is_complete = true`.
3. **Scan Wajah (`/scan-wajah`)** — Kamera *live* mengirimkan *frame* secara berkala ke `POST /api/frame/check` (`kind=face`) untuk validasi deteksi wajah, pencahayaan, dan ketajaman sebelum pengambilan foto.
4. **Scan Undertone (`/scan-undertone`)** — Opsional: pengguna memotret bagian dalam pergelangan tangan (validasi lewat `POST /api/frame/check` dengan `kind=wrist`, lalu klasifikasi `POST /api/undertone`), atau melewati tahap ini agar undertone mengikuti kecenderungan model season.
5. **Analisis & Hasil (`/hasil`)** — `POST /api/analyze` menjalankan *preprocessing*, inferensi model Undertone & Season v3, dan Rules Engine Gatekeeper. Hasil otomatis dicatat ke `/api/history` dan menampilkan:
   - Season akhir, undertone, dan status keyakinan (`yakin` / `perlu_konfirmasi`).
   - Cincin palet di sekitar foto wajah pengguna serta mode **Coba Live** (*Live Try-On*).
   - Palet warna utama, netral, lengkap, dan warna yang sebaiknya dihindari.
   - Season tetangga (*visual swapping*) untuk perbandingan langsung.
   - Simpan hasil favorit (`/api/saved`), ekspor laporan PDF (`jspdf` + `html2canvas`), dan **Chat AI Stylist** (`/api/chat`).

---

## 3. Struktur Modul Repositori

Struktur pada branch utama (`Master` & `backend`):

```text
Glowmatch/
├── backend/
│   ├── app/
│   │   ├── main.py                   # Factory FastAPI & seluruh endpoint /api/*
│   │   ├── pipeline.py               # Orkestrasi preprocess -> Undertone -> Season -> Rules Engine
│   │   ├── rules_engine.py           # Logic Gatekeeper & roda 12-season (neighbors)
│   │   ├── palettes.py               # Definisi palet & karakter 12 season
│   │   ├── color_recommendations.py  # Loader rekomendasi warna dari Color Season Palette.xlsx
│   │   ├── chat.py                   # Pipeline Chat AI (RAG + 9router + rate limiter)
│   │   ├── data/fashion_kb.json      # Knowledge base fashion per season (pria/wanita/looks)
│   │   ├── models.py                 # Model ORM SQLAlchemy (4 tabel)
│   │   ├── schemas.py                # Skema Pydantic request/response OpenAPI
│   │   ├── db.py                     # Manajemen koneksi PostgreSQL, retry & keepalive
│   │   └── settings.py               # Konfigurasi environment (prefix GLOWMATCH_)
│   ├── ml/
│   │   ├── preprocess.py             # Deteksi wajah YuNet, ROI pergelangan, white balance, quality check
│   │   ├── undertone_model.py        # Inferensi DINOv2 + SVM + ConvNeXt-T 5-fold
│   │   ├── season_model.py           # Inferensi FaRL FaceParser + ConvNeXt-T 5-fold + LightGBM 30 booster
│   │   ├── compat.py                 # Helper unpickle artefak notebook
│   │   └── nb_generated/             # Kode ekstraksi fitur yang diekstrak dari notebook
│   ├── migrations/                   # Migrasi skema database Alembic
│   ├── models/manifest.json          # Manifest konfigurasi & artefak model
│   ├── scripts/                      # extract_models.py, mock_server.py
│   ├── tests/                        # Unit & API test (pytest)
│   └── Dockerfile
├── model-lab-Front-end/              # Aplikasi SPA React 19 + Vite + Tailwind + Three.js
├── Model/                            # Notebook pelatihan Kaggle (Undertone & Season v3)
├── deploy/Caddyfile                  # Konfigurasi reverse proxy TLS Caddy
├── docker-compose.yml                # Orkestrasi api, web, migrate, db, caddy
├── Color Season Palette.xlsx         # Sumber tabel warna 12 season
├── DEPLOYMENT.md                     # Panduan deployment Docker ringkas
└── docs/                             # Dokumentasi teknis terpadu (branch docs)
```

Pada branch `model_history`, struktur repositori dikhususkan untuk pencatatan eksperimen ML:

```text
model-lab/ (branch: model_history)
├── experiments/{topic-a,topic-b}/    # Notebook hasil run Kaggle
├── registry/{topic-a,topic-b}/       # Metadata eksperimen terstruktur (JSON)
├── scripts/                          # register_experiment.py, validate_registry.py, generate_*.py
├── README.md                         # Ringkasan otomatis 17 eksperimen (11 topic-a, 6 topic-b)
└── research_log.md                   # Log kronologis eksperimen
```

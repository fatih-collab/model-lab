# Panduan Instalasi & Deployment GlowMatch

Dokumen ini merangkum cara menyiapkan artefak model, menjalankan GlowMatch secara lokal (Docker Compose maupun tanpa Docker), serta panduan deployment produksi ke **Rumahweb.id** + **Hugging Face Spaces** + **Hugging Face Model Hub** + **Neon PostgreSQL**.

*(Untuk referensi ringkas Docker Compose, lihat juga `DEPLOYMENT.md` di root branch `Master`/`backend`.)*

---

## 1. Prasyarat

- **Docker 24+** dengan **Docker Compose v2** (untuk mode container), atau **Python 3.12** & **Node.js 20+** (untuk dev lokal tanpa Docker).
- **Spesifikasi server API:** minimal 2 vCPU dan **4 GB RAM** (disarankan 4 vCPU / 6 GB RAM) serta ruang disk ±6 GB.
- **HTTPS wajib untuk publik:** browser hanya mengizinkan akses kamera di `https://` atau `http://localhost`.

---

## 2. Menyiapkan Artefak Model

Bobot model berukuran besar sehingga **tidak** di-commit ke Git (hanya `backend/models/manifest.json` yang di-commit). Ada dua cara menyiapkan bobot:

### Cara A — Unduh langsung dari Hugging Face Model Hub (Direkomendasikan)

Seluruh bobot produksi tersedia publik di `mautobat04/glowmatch-models` (`undertone/`, `season/`, `pyfacer/`):

```bash
pip install huggingface_hub
python -c "from huggingface_hub import snapshot_download; snapshot_download('mautobat04/glowmatch-models', local_dir='backend/models')"
```

Pada backend produksi (`bekend/backend/app.py`), langkah ini berjalan otomatis saat startup jika `models/season/season_bundle.joblib` belum ditemukan.

### Cara B — Ekstrak dari Output Notebook Kaggle

```bash
cd backend
pip install -r requirements-dev.txt
pip install --no-deps -r requirements-nodeps.txt   # pyfacer tanpa opencv-python (hindari bentrok opencv-headless)

# 1. Unduh artefak Kaggle (undertone & season_v3)
kaggle kernels output <user>/<kernel-undertone> -p ~/kaggle_out/undertone
kaggle kernels output <user>/<kernel-season> -p ~/kaggle_out/season_v3 \
  --file-pattern '(armo_v3_hasil\.joblib|meta\.csv|ensemble_config\.json|convnext_t_f[0-4]\.pt|lgb_.*\.txt)$'

# 2. Kumpulkan, repack, dan verifikasi (harus berakhir: [verify] SEMUA OK)
python scripts/extract_models.py all --src ~/kaggle_out/undertone ~/kaggle_out/season_v3

# 3. Unduh bobot pretrained (DINOv2, YuNet, RetinaFace 1,8 MB + FaRL LaPa 646 MB)
python scripts/extract_models.py fetch
```

> **Penting:** Samakan versi `scikit-learn` di `backend/requirements.txt` dengan versi Kaggle agar unpickle `joblib` tidak gagal.

Struktur akhir direktori model:

```text
backend/models/
├── manifest.json
├── undertone/  undertone_bundle.joblib, convnext_ft_fold0-4.pth, ...
├── season/     season_bundle.joblib, convnext_t_f0-4.pt, lgb_*.txt (30), armo_v3_hasil.joblib, meta.csv
├── pyfacer/    mobilenet0.25_Final.pth, face_parsing.farl.lapa.main_ema_136500_jit191.pt
└── hf_cache/   hub/models--timm--vit_small_patch14_dinov2...
```

---

## 3. Menjalankan dengan Docker Compose

```bash
cp .env.example .env
# Edit .env: isi GLOWMATCH_DATABASE_URL (Neon) atau aktifkan profil local-db

# (Opsional) Jalankan migrasi database Alembic
docker compose --profile migrate run --rm migrate

# Jalankan API + Web (http://localhost:8080)
docker compose up -d --build
docker compose logs -f api
curl http://localhost:8080/api/health
```

### Profil Docker Compose yang Tersedia

| Profil | Perintah | Fungsi |
|---|---|---|
| *(default)* | `docker compose up -d --build` | Menjalankan `api` (FastAPI) dan `web` (nginx) pada `http://localhost:8080` |
| `migrate` | `docker compose --profile migrate run --rm migrate` | Menjalankan `alembic upgrade head` satu kali tanpa memuat model ML |
| `local-db` | `docker compose --profile local-db up -d` | Menjalankan PostgreSQL 16 lokal bila tidak memakai Neon |
| `tls` | `docker compose --profile tls up -d --build` | Mengaktifkan `caddy:2-alpine` untuk sertifikat HTTPS Let's Encrypt otomatis (`DOMAIN` di `.env`) |

---

## 4. Pengembangan Lokal Tanpa Docker

### Backend
```bash
cd backend
alembic upgrade head

# Opsi 1: Model asli
uvicorn app.main:app --reload --port 8000

# Opsi 2: Mock server (bobot acak, cepat untuk pengembangan UI)
python scripts/mock_server.py
```

### Frontend
```bash
cd model-lab-Front-end
npm install
npm run dev   # http://localhost:5173 (otomatis proxy /api -> localhost:8000)
```

### Pengujian Backend
```bash
cd backend
python -m pytest
```

---

## 5. Deployment Produksi (Rumahweb.id + Hugging Face Spaces)

Konfigurasi produksi saat ini memisahkan frontend statis, backend CPU, bobot model, dan database:

1. **Bobot Model (Hugging Face Model Hub — `mautobat04/glowmatch-models`):**
   - Diunggah dengan `scripts/upload_to_hf.py` menggunakan token `HF_TOKEN` (berkas `*.pth`, `*.pt`, `*.joblib`, `*.onnx` memakai Git LFS via `.gitattributes`).
2. **Backend API (Hugging Face Spaces — `mautobat04/glowmatch-api`):**
   - SDK Gradio (`Python 3.12`, `app_file: app.py`), paket sistem di `packages.txt` (`libglib2.0-0`, `libgomp1`).
   - Set *Space Secrets*: `GLOWMATCH_DATABASE_URL` (Neon PostgreSQL) serta variabel `GLOWMATCH_AI_*` bila fitur Chat AI diaktifkan.
   - Saat startup, `app.py` memastikan `pyfacer==0.0.5` terpasang tanpa konflik OpenCV, mengunduh bobot dari Model Hub, mengunduh YuNet, memuat model, lalu memasang router FastAPI `/api/*` pada server Gradio.
3. **Frontend (Rumahweb.id — `https://glowmatch.balitara.com`):**
   - Build dengan `VITE_API_URL=https://mautobat04-glowmatch-api.hf.space npm run build`.
   - Unggah isi `dist/` ke web server LiteSpeed dan aktifkan *SPA fallback* ke `index.html`.

---

## 6. Variabel Lingkungan Utama (`.env`)

| Variabel | Default | Keterangan |
|---|---|---|
| `WEB_PORT` | `8080` | Port host layanan web (`127.0.0.1:8080` bila di belakang Caddy) |
| `DOMAIN` | `localhost` | Domain publik untuk profil `tls` Caddy |
| `GLOWMATCH_DATABASE_URL` | *(wajib)* | Connection string PostgreSQL aplikasi (Neon atau `db:5432`) |
| `GLOWMATCH_MIGRATION_DATABASE_URL` | *(wajib saat migrasi)* | Connection string role administratif untuk Alembic |
| `GLOWMATCH_DB_KEEPALIVE_SECONDS` | `240` | Interval ping Neon agar tidak tidur (`0` = nonaktif) |
| `GLOWMATCH_DEVICE` | `auto` / `cpu` | Device PyTorch (`cpu` atau `cuda`) |
| `TORCH_THREADS` / `GLOWMATCH_TORCH_THREADS` | `0` | Jumlah thread CPU PyTorch (`0` = otomatis) |
| `MAX_FOLDS` / `GLOWMATCH_MAX_FOLDS` | `0` | Jumlah fold ConvNeXt (`0` = semua 5 fold; `1`–`2` lebih cepat) |
| `WHITE_BALANCE` / `WB_STRENGTH` | `1` / `1.0` | Koreksi Gray-World white balance |
| `MAX_UPLOAD_MB` | `8` | Batas ukuran unggah foto (MB) |
| `API_MEMORY` | `4g` | Batas RAM container API |
| `GLOWMATCH_CORS_ORIGINS` | `localhost:5173,8080` | Daftar origin yang diizinkan (dipisah koma) |
| `GLOWMATCH_AI_BASE_URL` | `http://localhost:20128/v1` | URL endpoint LLM OpenAI-compatible (`9router`); Docker memakai `DOCKER_AI_BASE_URL` |
| `GLOWMATCH_AI_API_KEY` | *(kosong)* | API key 9router (rahasia, jangan di-commit) |
| `GLOWMATCH_AI_MODEL` | *(kosong)* | Nama model/combo pada 9router |
| `GLOWMATCH_AI_MAX_TOKENS` | `1500` | Batas token jawaban LLM |
| `GLOWMATCH_AI_RATE_LIMIT` | `20` | Maksimal pesan chat per sesi tiap 10 menit |
| `GLOWMATCH_OUTFIT_IMAGE_URL` | Pollinations template | Template URL generator gambar outfit (`{prompt}`, `{seed}`) |

---

## 7. Troubleshooting

| Gejala | Penyebab & Solusi |
|---|---|
| Kamera gagal terbuka ("hanya bisa diakses lewat HTTPS") | Akses memakai HTTP/IP publik. Gunakan HTTPS (`--profile tls` atau domain produksi) atau `http://localhost`. |
| `/api/health` mengembalikan `degraded` (`FileNotFoundError`) | Artefak model belum tersedia di `backend/models/`. Unduh dari Model Hub atau jalankan `extract_models.py all`. |
| Error `huggingface` / offline saat memuat model | Bobot pretrained belum di-cache. Jalankan `python scripts/extract_models.py fetch`. |
| `InconsistentVersionWarning` / gagal unpickle `joblib` | Versi `scikit-learn` berbeda dari lingkungan training Kaggle. Samakan versi lalu build ulang. |
| `504 Gateway Timeout` pada `/api/analyze` | Timeout reverse proxy terlalu pendek. Naikkan minimal ke **180 detik** dan body maksimal **10 MB**, atau kecilkan `MAX_FOLDS`. |
| Container API restart sendiri (OOM) | Naikkan `API_MEMORY` minimal `4g` (disarankan `6g`) atau turunkan `MAX_FOLDS`. |
| Chat AI mengembalikan `503` | `GLOWMATCH_AI_API_KEY` / `GLOWMATCH_AI_MODEL` belum diisi atau layanan `9router` belum aktif. |

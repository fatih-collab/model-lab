# Dokumentasi GlowMatch

**GlowMatch** adalah aplikasi web analisis *personal color* 12-season berbasis *computer vision* yang memadukan dua model:
1. **Model Undertone Pergelangan Tangan** (`cool`, `neutral`, `warm`) menggunakan *ensemble* ConvNeXt-Tiny *fine-tune* + SVM RBF di atas fitur DINOv2 ViT-S/14 dan 61 fitur warna.
2. **Model Season Wajah Armocromia v3** (4 season induk & 12 sub-season) menggunakan *face parsing* FaRL, ConvNeXt-Tiny berkepala hierarkis, dan LightGBM pada 120 fitur warna per organ wajah.

Kedua model dipadukan melalui **Rules Engine Gatekeeper** (undertone pergelangan mengunci keluarga season) dan dilengkapi palet warna, perbandingan season tetangga (*visual swapping*), *Live Try-On*, riwayat tersimpan di PostgreSQL (Neon), ekspor laporan PDF, serta **Chat AI Stylist** berbasis RAG (`9router`).

---

## Daftar Dokumentasi

| Dokumen | Cakupan | Branch Terkait |
|---|---|---|
| [Arsitektur & Peta Branch](./arsitektur.md) | Arsitektur lokal (Docker) & produksi (Rumahweb + HF Spaces + Neon), alur pengguna, dan peta struktur branch repositori | `Master`, `backend`, `Front-end`, `model_history` |
| [Model Machine Learning & Eksperimen](./model-ml.md) | Dataset, *preprocessing*, arsitektur model Undertone (`topic-b`) & Season v3 (`topic-a`), Rules Engine Gatekeeper, hasil evaluasi, dan analisis kesalahan | `model_history`, `backend`, `Master` |
| [REST API & Skema Database](./api-dan-database.md) | Referensi 11 endpoint FastAPI, mekanisme sesi (`cookie` & `X-Session-Token`), pipeline Chat AI RAG, dan ERD 4 tabel PostgreSQL + migrasi Alembic | `backend`, `feat/profile-analysis-persistence` |
| [Aplikasi Frontend](./frontend.md) | Rute halaman SPA React 19 + Vite + Tailwind + Three.js, komponen utama, fitur antarmuka, dan catatan sinkronisasi produksi | `Front-end`, `front-end-sinkron`, `fix/frontend-juna` |
| [Instalasi & Deployment](./deployment.md) | Cara menjalankan lokal (Docker Compose & non-Docker), ekstraksi bobot model, unggah ke Hugging Face Model Hub, deployment produksi, variabel `.env`, & *troubleshooting* | `Master`, `backend` |
| [Pengujian & Riwayat Pembaruan](./pengujian-dan-riwayat.md) | Hasil `pytest`, pengujian *black-box* API, pengujian deployment produksi, latensi CPU, serta catatan pembaruan sistem (`backend/` -> `bekend/backend/` & HF Spaces) | `backend`, `docs` |

---

## Peta Branch Repositori

Repositori `fatih-collab/model-lab` dibagi berdasarkan fungsi kerja masing-masing bagian sistem:

| Branch | Fokus & Konteks |
|---|---|
| `Master` | Integrasi arsitektur utama (`backend/`, `model-lab-Front-end/`, `Model/`, `deploy/`, `docker-compose.yml`, `DEPLOYMENT.md`, `Color Season Palette.xlsx`) |
| `backend` | Pengembangan API FastAPI, persistensi profil/riwayat Neon PostgreSQL, integrasi model Season v3 (`ConvNeXt-T + LightGBM + FaRL`), Chat AI RAG, dan ketahanan koneksi database |
| `Front-end` | Pengembangan antarmuka React terbaru (`frontend-baru/` & `model-lab-Front-end/`), tema editorial, dan logo 3D Three.js |
| `front-end-sinkron` | Sinkronisasi `frontend-baru` dengan skema respons model Season v3 dan perbaikan penanganan status riwayat |
| `model_history` | Pelacakan eksperimen ML otomatis (`experiments/`, `registry/`, `research_log.md`) untuk `topic-a` (Season, 11 eksperimen) dan `topic-b` (Undertone, 6 eksperimen) |
| `feat/profile-analysis-persistence` | Branch fitur persistensi profil dan riwayat analisis berbasis sesi ke Neon PostgreSQL (sudah di-merge ke `Master`) |
| `fix/frontend-juna` | Branch perbaikan spesifik pada sisi antarmuka |
| `docs` | Dokumentasi teknis terpadu lintas branch (folder `docs/` ini) |

---

## Tautan Layanan & Sumber Daya

- **Aplikasi Web (Produksi):** https://glowmatch.balitara.com
- **Backend API & Swagger UI:** https://mautobat04-glowmatch-api.hf.space/docs
- **Repositori Bobot Model (Hugging Face Hub):** https://huggingface.co/mautobat04/glowmatch-models
- **Repositori Kode (GitHub):** https://github.com/fatih-collab/model-lab
- **Video Demo:** https://drive.google.com/drive/folders/1WoWZheu3yY8BgK3iR1uwa1yuG4-cxN3M
- **Dataset Undertone:** https://universe.roboflow.com/undertone-too4s/skin-undertone-classification
- **Dataset Season (Deep Armocromia):** https://lorenzo-stacchio.github.io/Deep-Armocromia

---

## Tim Penyusun

Proyek Mata Kuliah **Proyek Sistem Cerdas** — Program Studi Sains Data Terapan, Departemen Teknik Informatika dan Komputer, **Politeknik Elektronika Negeri Surabaya (PENS)** (Dosen Pengampu: Renovita Edelani, S.ST., M.Tr.Kom):

| Nama | NRP |
|---|---|
| Egyanta Bareka Sebayang | 3324600032 |
| Indy Nailuvar Hamro' Faqi | 3324600037 |
| I Gede Arjuna D. P. H. | 3324600040 |
| Fatih Itsbatul Haq | 3324600042 |
| Dailatul Arofah | 3324600046 |

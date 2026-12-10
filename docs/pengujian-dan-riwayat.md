# Hasil Pengujian & Riwayat Pembaruan Sistem

Dokumen ini merangkum hasil pengujian otomatis, *black-box* API, pengujian deployment produksi, pengukuran performa CPU, serta ringkasan pembaruan sistem dan daftar tindak lanjut teknis (*known issues*).

---

## 1. Pengujian Otomatis (`pytest`)

Rangkaian uji pada `backend/tests/` mencakup:
- `test_api.py` — alur endpoint sesi, profil, validasi unggahan, analisis, riwayat, dan isolasi antarsesi.
- `test_rules_engine.py` — aturan gatekeeper `warm`/`cool`/`neutral`, konflik undertone, dan roda 12-season.
- `test_preprocess.py` — dekode gambar, deteksi wajah/ROI, kualitas frame, dan *white balance*.
- `test_chat.py` — deteksi season dari pesan, filter *off-topic*, retrieval RAG, validasi hex, dan *rate limiter*.
- `test_extract_models.py` & `test_models_smoke.py` — ekstraksi, repack, dan *smoke test* inferensi dengan model kecil (`tiny_models.py`).
- `test_db_resilience.py` — 7 uji ketahanan koneksi Neon PostgreSQL (pada branch `backend`).

### Ringkasan Hasil Uji
- **Versi `backend/` (dengan ketahanan DB):** 117 uji (116 lulus, 1 dilewati).
- **Versi `bekend/backend/` (klien HTTPS `base_url="https://testserver"`):** **107 lulus, 3 dilewati** (2 uji membutuhkan folder notebook `Model/`, 1 uji membutuhkan bobot pyfacer penuh).
  - *Catatan:* Bila dijalankan dengan klien HTTP biasa (`http://testserver`), 11 uji di `test_api.py` gagal karena cookie produksi menggunakan atribut `Secure` sehingga tidak dikirim ulang lewat HTTP.

---

## 2. Pengujian Fungsional Black-Box API

Diujikan dengan model asli pada **17 skenario** (**16 sesuai**, **1 tidak sesuai**):

| No | Skenario | Hasil Diharapkan | Hasil Aktual | Status |
|---:|---|---|---|---|
| 1–2 | `GET /api/health` & `GET /api/seasons` | `200`, kedua model siap, 12 season & palet | `200`, kedua model siap, 12 season | Sesuai |
| 3–5 | Profil kosong, nama kosong, profil valid | `403`, `422`, dan `200` (`is_complete=true`) | `403`, `422`, dan `200` | Sesuai |
| 6–8 | Bukan gambar, tanpa wajah, file > 8 MB | `400`, `200 rejected`, dan `413` | `400`, `200 rejected`, dan `413` | Sesuai |
| 9–10 | Analisis wajah & analisis undertone | `200`, season & undertone terdeteksi | `200`, `inverno-cool` & `warm` (0,70) | Sesuai |
| 11–12 | Gatekeeper undertone (`warm` / `cool`) | `warm` -> Spring/Autumn, `cool` -> Summer/Winter | `autunno-warm` & `inverno-cool` | Sesuai |
| 13–16 | CRUD riwayat & isolasi antarsesi | Simpan/lihat/hapus berhasil; sesi lain 0 item | Berhasil; sesi lain 0 item | Sesuai |
| 17 | Beban 60 foto wajah berurutan | Semua `ok` atau `rejected`, tanpa `500` | 58 berhasil, **2 foto eror `500` di FaRL** | **Tidak sesuai** |

---

## 3. Pengujian Deployment Produksi (8 Desember 2026)

Seluruh **8 dari 8 skenario** pada produksi lulus:

| No | Skenario | Hasil Aktual | Status |
|---:|---|---|---|
| 1 | Buka `https://glowmatch.balitara.com` | `200`, halaman GlowMatch via LiteSpeed (HTTP/2, HTTP/3) | Sesuai |
| 2 | Akses langsung rute SPA | `200`, fallback ke `index.html` | Sesuai |
| 3 | Alamat API pada bundel frontend | `https://mautobat04-glowmatch-api.hf.space` | Sesuai |
| 4 | `GET /api/health` (HF Space) | `200`, `status: ok`, `undertone_ready` & `season_ready`, `cpu`, `yunet` | Sesuai |
| 5 | `GET /api/seasons` | `200`, 12 season | Sesuai |
| 6 | Preflight CORS dari domain frontend | `200`, origin & header `x-session-token` diizinkan | Sesuai |
| 7 | `GET /docs` | `200`, Swagger UI | Sesuai |
| 8 | Repositori bobot `mautobat04/glowmatch-models` | Publik; berisi `undertone/`, `season/`, `pyfacer/` | Sesuai |

Latensi bolak-balik `GET /api/health` dari klien Indonesia: **0,78–1,14 detik** (median ~0,80 detik).

---

## 4. Pengujian Performa (CPU)

| Endpoint / Tahap | n | Rerata (detik) | Median (detik) | P95 (detik) |
|---|---:|---:|---:|---:|
| `POST /api/undertone` | 78 | 3,33 | 3,25 | 3,83 |
| `POST /api/analyze` (wajah) | 58 | 11,00 | 10,77 | 11,94 |
| End-to-end UI (Playwright: unggah sampai halaman Hasil tampil) | – | – | – | **18,3–20,5** |

Bagian terberat pada CPU adalah *face parsing* FaRL dan 5-fold ConvNeXt-Tiny. Inferensi dapat dipercepat dengan menurunkan `MAX_FOLDS` (mis. `1`–`2`), ekspor ONNX/INT8, atau memakai GPU (`GLOWMATCH_DEVICE=cuda`).

---

## 5. Riwayat Pembaruan Sistem (25 Nov -> 8 Des 2026)

Pembaruan utama dari versi Docker lokal (`backend/`) menuju deployment daring (`bekend/backend/`):

| Aspek | Sebelum (25 Nov 2026) | Sesudah (8 Des 2026) |
|---|---|---|
| **Server Backend** | Docker Compose (`uvicorn`) di host sendiri | Hugging Face Spaces (`mautobat04/glowmatch-api`, `app.py` Gradio + FastAPI) |
| **Hosting Frontend** | nginx dalam Docker (satu origin) | Rumahweb.id (LiteSpeed, HTTPS) pada `glowmatch.balitara.com` |
| **Penyimpanan Model** | Volume lokal `backend/models/` | Hugging Face Model Hub `mautobat04/glowmatch-models` (Git LFS) |
| **Sesi Pengguna** | Cookie `HttpOnly; SameSite=Lax` | Cookie `HttpOnly; Secure; SameSite=None` + header `X-Session-Token` |
| **Fusi Model Season** | `0,90` ConvNeXt-T + `0,10` LightGBM (Top-3 69,9%) | `0,75` ConvNeXt-T + `0,25` LightGBM (Top-3 **73,0%**, +3,1 pp) |
| **Logika Inti** | `pipeline.py`, `rules_engine.py`, `models.py`, `schemas.py`, `chat.py`, `ml/`, `migrations/` | **Identik** |

---

## 6. Temuan & Tindak Lanjut (*Known Issues*)

1. **Bug Face Parsing FaRL (2/60 foto -> HTTP 500):** Perlu penanganan pengecualian (*fallback* ke `heuristic_labelmap`) di `FaceParser` saat tensor/masker gagal diproses pada foto tepi tertentu.
2. **Ketahanan Koneksi Neon pada Versi Produksi:** Perbaikan *retry*, *TCP keepalive*, dan *non-blocking startup* dari branch `backend` (`d0ff0152`, `f41e57fb`) beserta `tests/test_db_resilience.py` perlu dipindahkan kembali ke varian produksi (`bekend/backend/`).
3. **Pembatasan CORS Produksi:** `bekend/backend/app.py` masih memakai `allow_origin_regex=r"^https?://.*"` dengan `allow_credentials=True`; perlu dibatasi hanya ke `https://glowmatch.balitara.com` dan `http://localhost:5173`.
4. **Sinkronisasi `X-Session-Token` di Frontend:** Kode sumber `model-lab-Front-end/src/lib/api.js` perlu disinkronkan dengan bundel produksi agar penyimpanan `glowmatch_session_token` di `localStorage` tercatat di Git.
5. **Penyesuaian Unit Test Cookie `Secure`:** Perbarui klien uji di `tests/test_api.py` agar menggunakan HTTPS atau header `X-Session-Token`.
6. **Cold Start Hugging Face Space:** Space tier gratis dapat tidur bila idle; pertimbangkan *ping* berkala atau peningkatan *hardware*.

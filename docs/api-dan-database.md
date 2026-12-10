# REST API & Skema Database

Dokumen ini mendokumentasikan spesifikasi REST API FastAPI (`backend/app/main.py`, `schemas.py`, `chat.py`) serta skema basis data PostgreSQL (`backend/app/models.py`, `db.py`, `migrations/`).

Dokumentasi OpenAPI/Swagger interaktif tersedia otomatis pada `/docs` (produksi: https://mautobat04-glowmatch-api.hf.space/docs).

---

## 1. Mekanisme Sesi & Keamanan

GlowMatch menggunakan **sesi anonim tanpa login** dengan masa berlaku 30 hari (`SESSION_TTL_DAYS = 30`):
- Backend menerbitkan token acak yang hanya disimpan di sisi klien, sementara database hanya menyimpan **SHA-256 hash** (`user_sessions.token_hash`).
- **Mode satu origin (`backend/`, Docker Compose):** Cookie `glowmatch_session` dengan atribut `HttpOnly`, `SameSite=Lax`, dan `Secure` bila HTTPS.
- **Mode lintas origin (`bekend/backend/`, produksi HF Spaces + Rumahweb):** Cookie `HttpOnly; Secure; SameSite=None` **dan** header `X-Session-Token` (dikembalikan di respons serta diekspos via `expose_headers`, disimpan di `localStorage` pada bundel produksi).
- Kepemilikan profil, riwayat, dan hasil tersimpan **selalu** ditentukan dari sesi aktif di server (bukan dari `profile_id` di payload klien).
- Semua foto yang diunggah hanya diproses di memori (tidak pernah disimpan ke database), dengan batas ukuran `GLOWMATCH_MAX_UPLOAD_MB` (default **8 MB**).

---

## 2. Daftar Endpoint REST API

### A. Status & Referensi

| Metode | Endpoint | Prasyarat | Deskripsi |
|---|---|---|---|
| `GET` | `/api/health` | Publik | Memeriksa kesiapan model (`undertone_ready`, `season_ready`), `device`, `detector`, `white_balance`, dan `load_errors`. Mengembalikan `status: "ok"` atau `"degraded"`. |
| `GET` | `/api/seasons` | Publik | Mengembalikan daftar 12 season sesuai urutan roda (`WHEEL`), lengkap dengan `family`, `subtype`, `undertone`, `neighbors`, dan `palette` (termasuk rekomendasi warna dari `Color Season Palette.xlsx`). |

### B. Analisis Kamera & Computer Vision

Seluruh endpoint analisis mewajibkan sesi aktif dan profil lengkap (`profile.is_complete == true`). Jika profil belum lengkap, API mengembalikan `403` dengan `detail.code = "PROFILE_INCOMPLETE"`.

| Metode | Endpoint | Input (`multipart/form-data`) | Output Utama |
|---|---|---|---|
| `POST` | `/api/frame/check` | `image` (file), `kind` (`"face"` \| `"wrist"`) | Objek `Quality`: `ok`, `box`, `crop_box`, `frame_size`, `white_balance`, `issues`, `warnings`, `messages`, `metrics`, `ms`. |
| `POST` | `/api/undertone` | `wrist` (file) | `UndertoneResponse`: `status` (`"ok"` \| `"rejected"`), `request_id`, `undertone` (`label`, `probs`, `confidence`, `components`), `quality`, `timings_ms`. |
| `POST` | `/api/analyze` | `face` (file), `wrist` (file, opsional), `undertone` (`"warm"` \| `"cool"` \| `"neutral"`, opsional), `debug` (bool, default `false`) | `AnalyzeResponse`: `status`, `request_id`, `result` (`season`, `neighbors`, `gate`, `ranking`, `candidates`), `undertone`, `quality`, `timings_ms`, dan `debug` (jika diminta). |

> Inferensi ML diserialisasi dengan `threading.Lock()` per proses (`pipeline.py`) agar inferensi CPU tidak saling memperlambat, sementara `/api/frame/check` berjalan ringan tanpa ikut antre.

### C. Profil, Riwayat & Hasil Tersimpan

| Metode | Endpoint | Input | Output |
|---|---|---|---|
| `GET` | `/api/profile` | – | Profil sesi aktif (`id`, `name`, `gender`, `age`, `notes`, `is_complete`, `created_at`, `updated_at`). |
| `POST` | `/api/profile` | JSON: `name` (1–120), `gender` (1–20), `age` (5–100), `notes` (opsional) | Profil yang diperbarui (`is_complete = true`). |
| `GET` | `/api/history` | Query `limit` (1–100, default 50) | Daftar `HistoryItem` milik sesi aktif (termasuk snapshot `analysis_result`, `selected_season`, `recommendations`, `profile_snapshot`). |
| `POST` | `/api/history` | JSON `HistoryCreate` (`season_id`, `season_name`, `undertone`, dll.) | `HistoryItem` baru yang tersimpan. |
| `DELETE` | `/api/history/{item_id}` | Path `item_id` (ID numerik atau `request_id`) | `{"status": "ok", "deleted_id": "..."}` |
| `GET` | `/api/saved` | – | Daftar season favorit (`SavedResultItem`) tanpa tanggal. |
| `POST` | `/api/saved` | JSON `SavedResultCreate` (`season_id`, `season_name`, `palette`) | `SavedResultItem` (unik per pasangan `profile_id` + `season_id`). |
| `DELETE` | `/api/saved/{saved_id}` | Path `saved_id` (int) | `{"status": "ok", "deleted_id": <id>}` |

### D. Chat AI Stylist (RAG + `9router`)

| Metode | Endpoint | Input (JSON) | Output |
|---|---|---|---|
| `POST` | `/api/chat` | `message` (1–500 karakter), `season_id` (opsional), `history` (maks 10 giliran) | `ChatResponse`: `season_id`, `season_name`, `reply`, `outfits` (maks 2 item dengan `name`, `items`, `colors`, `image_url`), `off_topic`. |

**Alur `backend/app/chat.py`:**
1. **Resolusi Season (berurutan):** season yang disebut di pesan pengguna -> `season_id` dari klien -> season dari riwayat analisis terbaru. Jika belum ada, mengembalikan panduan analisis wajah.
2. **Filter Topik & Rate Limit:** Pertanyaan di luar topik fashion/warna ditolak tanpa memanggil LLM (`off_topic: true`). Dibatasi `GLOWMATCH_AI_RATE_LIMIT` pesan per 10 menit (default 20) per sesi (`HTTP 429`).
3. **Retrieval (RAG Ringan):** Memfilter `app/data/fashion_kb.json` + `app/palettes.py` berdasarkan season & gender pengguna, lalu memilih *top-4* potongan paling relevan agar hemat token.
4. **Generation & Validasi:** Memanggil endpoint OpenAI-compatible (`9router`), mem-parsing JSON (mendukung respons JSON biasa maupun SSE), memvalidasi kode hex warna agar hanya berasal dari palet season yang diizinkan, serta menyusun URL ilustrasi *flat lay* (`GLOWMATCH_OUTFIT_IMAGE_URL`).

### E. Kode Status Error Standar

| HTTP | Kondisi |
|---|---|
| `400` | File kosong / gagal decode gambar (`ImageDecodeError`) atau `season_id` tidak dikenal |
| `403` | Profil belum lengkap (`PROFILE_INCOMPLETE`) atau akses melanggar kepemilikan |
| `404` | Profil, riwayat, atau hasil tersimpan tidak ditemukan |
| `413` | Ukuran berkas melebihi `GLOWMATCH_MAX_UPLOAD_MB` (8 MB) |
| `422` | Validasi skema Pydantic gagal (misalnya nama kosong atau usia di luar 5–100) |
| `429` | Melebihi batas laju `/api/chat` |
| `503` | Model ML belum siap (`ModelsNotReady`) atau layanan AI/9router tidak tersedia (`ChatUnavailable`) |

---

## 3. Skema Database (PostgreSQL / Neon)

Database produksi menggunakan **Neon PostgreSQL** (dengan *fallback* SQLite untuk *unit testing* lewat *dependency injection* `create_app(database=...)`).

![Entity Relationship Diagram Database GlowMatch](./assets/erd.svg)

### Tabel & Relasi (`backend/app/models.py`)

1. **`user_sessions`**
   - `id` (PK), `token_hash` (String 64, unique, indexed — SHA-256), `created_at`, `expires_at`, `last_seen_at`.
   - Relasi `1 : 1` ke `profiles` (`CASCADE`).
2. **`profiles`**
   - `id` (PK), `session_id` (FK -> `user_sessions.id`, unique, indexed), `name` (default `"Pengguna GlowMatch"`), `gender` (default `"wanita"`), `age` (default `22`), `notes`, `is_complete` (default `false`), `created_at`, `updated_at`.
   - Relasi `1 : N` ke `analysis_history` dan `saved_results` (`CASCADE`).
3. **`analysis_history`**
   - `id` (PK), `request_id` (String 128, unique), `profile_id` (FK -> `profiles.id`), `season_id`, `season_name`, `detected_season`, `undertone`, `undertone_source`, `confidence`, `palette_json` (`JSONB`), `analysis_result_json` (`JSONB`), `selected_season_json` (`JSONB`), `recommendation_json` (`JSONB`), `profile_snapshot_json` (`JSONB`), `notes`, `created_at`.
   - Indeks komposit: `ix_analysis_history_profile_created_at (profile_id, created_at)`.
4. **`saved_results`**
   - `id` (PK), `profile_id` (FK -> `profiles.id`), `season_id`, `season_name`, `palette_json` (`JSONB`), `created_at`.
   - Batasan unik: `uq_saved_results_profile_season (profile_id, season_id)`.

### Migrasi Alembic (`backend/migrations/versions/`)

| Urutan | File Migrasi | Perubahan |
|---|---|---|
| 1 | `d567120171ee_create_profile_and_analysis_history_.py` | Membuat tabel awal `user_sessions`, `profiles`, `analysis_history` |
| 2 | `f942132f74f0_add_profile_completion_status.py` | Menambahkan kolom status kelengkapan profil |
| 3 | `91d4ee37da42_add_is_complete_to_profiles.py` | Menambahkan `is_complete` pada `profiles` |
| 4 | `b3c8e21a4f10_add_recommendation_json_to_history.py` | Menambahkan `recommendation_json` pada `analysis_history` |
| 5 | `c4d9f3a2b7e1_create_saved_results.py` | Membuat tabel `saved_results` dengan unique constraint per profil & season |

### Ketahanan Koneksi Neon (`branch: backend`)

Pada commit `d0ff0152` dan `f41e57fb` di branch `backend`, `app/db.py` dan `app/main.py` menambahkan:
- Pengecekan koneksi *non-blocking* saat startup (jika jaringan kampus/Neon putus sementara, model tetap dimuat dan API tetap hidup).
- *Keepalive* berkala (`GLOWMATCH_DB_KEEPALIVE_SECONDS`, default `240` detik) agar Neon (*scale-to-zero* ±5 menit) tetap hangat.
- *Retry* otomatis saat koneksi terputus (diuji di `tests/test_db_resilience.py`).

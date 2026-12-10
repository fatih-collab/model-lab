# Aplikasi Frontend GlowMatch

Dokumen ini merangkum arsitektur, rute halaman, komponen, serta catatan sinkronisasi aplikasi frontend GlowMatch (`model-lab-Front-end/` pada branch `Master` / `backend` serta `frontend-baru/` pada branch `Front-end` & `front-end-sinkron`).

---

## 1. Teknologi & Desain Antarmuka

| Aspek | Detail |
|---|---|
| **Framework & Build** | React 19 (`^19.2.8`), Vite (`^8.3.0`), React Router DOM (`^7.18.4`) |
| **Styling & Ikon** | Tailwind CSS (`^3.4.19`), `react-icons` (`^5.7.0`) |
| **Visual 3D** | Three.js (`^0.186.0`) — logo 3D interaktif pada halaman Landing |
| **Ekspor Laporan** | `jspdf` (`^4.2.1`) + `html2canvas` (`^1.4.1`) |
| **Tipografi & Tema** | Gaya editorial lembut: judul *Instrument Serif*, teks *DM Sans*, latar krem hangat (`bg-paper`), aksen gradasi ungu–merah muda |

![Wireframe Halaman Hasil Warna GlowMatch](./assets/wireframe.svg)

---

## 2. Daftar Rute & Halaman (`src/App.jsx`)

Seluruh halaman selain Landing dibungkus oleh `SiteLayout` (berisi `Navbar`, latar ambient, `Footer`, dan `ChatBubble`). Halaman pemindaian kamera dilindungi oleh `RequireCompleteProfile`: bila `profile.is_complete` bernilai `false`, pengguna otomatis diarahkan ke `/lengkapi-profil`.

| Rute | Halaman (`src/pages/`) | Proteksi | Fungsi |
|---|---|---|---|
| `/` | `Landing.jsx` | Publik | Layar penuh dengan logo 3D (`LogoSculpture.jsx`); menu navigasi muncul saat interaksi dengan logo |
| `/beranda` | `Home.jsx` | Publik | Ringkasan hasil analisis terakhir, daftar fitur, penjelasan 12 season, dan FAQ |
| `/lengkapi-profil` | `ProfileSetup.jsx` | Publik | Onboarding pengisian nama, gender, dan usia tanpa login |
| `/scan-wajah` | `ScanFace.jsx` | Profil lengkap | Kamera live dengan umpan balik kualitas real-time (`/api/frame/check`) untuk mengambil foto wajah |
| `/scan-undertone` | `ScanUndertone.jsx` | Profil lengkap | Pengambilan foto bagian dalam pergelangan tangan (opsional, dapat dilewati) |
| `/hasil` | `Result.jsx` | Publik | Hasil season akhir, undertone, status keyakinan, cincin palet di sekitar foto, *Live Try-On*, season tetangga, simpan favorit, & ekspor PDF |
| `/full-palette/:type` | `FullPalette.jsx` | Publik | Eksplorasi palet warna lengkap (utama, netral, lengkap, hindari) dan rekomendasi fashion untuk suatu season |
| `/riwayat` | `Riwayat.jsx` | Publik | Daftar riwayat analisis otomatis dari PostgreSQL + membuka kembali hasil lama & hapus item |
| `/profil` | `Profile.jsx` | Publik | Ubah data profil pengguna dan kelola hasil tersimpan (*bookmark* `SavedResults.jsx`) |
| `/penjelasan-analisis` | `AnalysisExplanation.jsx` | Publik | Penjelasan teori personal color Armocromia dan cara kerja model untuk pengguna awam |

---

## 3. Komponen, Context & Hooks Utama

- **State Global:** `src/context/AnalysisContext.jsx` — memuat profil sesi, menyimpan hasil analisis aktif, sinkronisasi riwayat/saved results, dan menangani error koneksi tanpa *infinite loading*.
- **Kamera & Deteksi Frame (`src/hooks/`):**
  - `useCamera.js` — akses `navigator.mediaDevices.getUserMedia` dan pengambilan snapshot.
  - `useFrameCheck.js` — *polling* berkala ke `POST /api/frame/check` untuk validasi wajah/pergelangan, eksposur, dan ketajaman.
  - `useSmoothedBox.js` — penghalusan koordinat kotak wajah (`box`) agar cincin palet dan overlay kamera tidak bergetar.
- **Komponen Visual & Interaktif (`src/components/`):**
  - `CameraStage.jsx`, `ScanParts.jsx` — antarmuka panduan kamera dan status kualitas frame.
  - `LiveTryOn.jsx`, `RadialBurst.jsx`, `ColorSwatch.jsx`, `PaletteSection.jsx` — tampilan cincin palet, swatch warna, dan uji coba warna langsung pada foto wajah.
  - `SeasonSwitcher.jsx` — perbandingan interaktif antara season hasil akhir dengan season tetangga (*visual swapping*).
  - `FashionRecommendations.jsx` — rekomendasi busana, aksesori, dan bahan berdasarkan season & gender.
  - `ChatBubble.jsx` — jendela mengambang kanan bawah untuk Chat AI Stylist (`/api/chat`) yang otomatis memakai season terbaru dari riwayat.
  - `LogoSculpture.jsx` — komponen Three.js pada halaman Landing.
- **Utilitas (`src/lib/`):**
  - `api.js` — wrapper `fetch` ke `/api/*` (menggunakan `VITE_API_URL` saat build produksi, atau proxy Vite `/api -> http://localhost:8000` saat dev lokal).
  - `exportPdf.js` — generator laporan personal color dalam format PDF.

---

## 4. Pengembangan Lokal & Build

```bash
cd model-lab-Front-end
npm install
npm run dev       # http://localhost:5173 (proxy /api ke localhost:8000)
```

Build produksi (misalnya diarahkan ke backend Hugging Face Spaces):

```bash
VITE_API_URL=https://mautobat04-glowmatch-api.hf.space npm run build
```

Hasil build statis berada di `model-lab-Front-end/dist/`. Pastikan server web produksi (nginx / LiteSpeed) mengarahkan semua rute yang tidak dikenal ke `index.html` agar *routing* SPA React Router berjalan.

---

## 5. Catatan Sinkronisasi Branch (`Front-end` / `front-end-sinkron` / Produksi)

- Commit `7ce9f4d5` pada branch `backend` telah menyalin antarmuka dari `frontend-baru` ke `model-lab-Front-end/` dan menyesuaikannya dengan respons model Season v3.
- Commit `0e652d86` (`front-end-sinkron`) dan `f41e57fb` (`backend`) memperbaiki halaman Riwayat agar tidak terus memuat saat koneksi database terganggu, serta membersihkan `# syntax` pada `Dockerfile`.
- **Perbedaan dengan bundel produksi (`glowmatch.balitara.com`):** Bundel produksi di Rumahweb.id mendukung autentikasi lintas-origin dengan membaca/menyimpan header `X-Session-Token` di `localStorage` (`glowmatch_session_token`), sedangkan `model-lab-Front-end/src/lib/api.js` di repositori saat ini baru mengandalkan cookie (`credentials: 'include'`). Logika `X-Session-Token` perlu disinkronkan ke `src/lib/api.js` sebelum melakukan build produksi ulang ke domain terpisah.

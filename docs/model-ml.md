# Model Machine Learning, Rules Engine & Riwayat Eksperimen

Dokumen ini merangkum seluruh komponen *machine learning* GlowMatch yang mencakup eksperimen di branch `model_history` (`topic-a` & `topic-b`), notebook pelatihan di `Model/`, serta implementasi inferensi di `backend/ml/` dan `backend/app/rules_engine.py`.

---

## 1. Ringkasan Dataset & Pembagian Data

| Aspek | Undertone Pergelangan (`topic-b`) | Deep Armocromia Wajah (`topic-a`) |
|---|---|---|
| **Sumber** | Roboflow `skin-undertone-classification` v2 | Stacchio dkk. (2024), gabungan CelebA & Pivotal Armocromia Set |
| **Lisensi** | CC BY 4.0 | Lisensi riset akademik |
| **Jumlah & Kelas** | 857 citra, 3 kelas (`cool`: 218, `neutral`: 358, `warm`: 281) | 4.920 citra, 4 season induk, 12 sub-season (329–557 citra/kelas) |
| **Resolusi** | 218–12.000 px (median 838 × 1.314) | 93–2.912 px (60% berukuran 1.024²) |
| **Split Data** | 625 train + 153 val (digabung 778 untuk *Stratified Group K-Fold 5×2*), 79 test | Split resmi: 4.008 train (*5-fold Stratified K-Fold*) & 912 test |
| **Cleaning** | Cek integritas PIL, deduplikasi dHash 256-bit (0 duplikat), audit OOF menemukan 42/778 (5,4%) kandidat salah label (tetap dipertahankan untuk evaluasi objektif) | Semua 4.920 citra valid; perbaikan 6 path CSV; pembuatan ulang masker organ FaRL pada 2.980 citra |

---

## 2. Preprocessing & Augmentasi

- **Undertone (`backend/ml/preprocess.py` & `ml/nb_generated/undertone_nb.py`):**
  - Koreksi orientasi EXIF, pemilihan ROI kulit adaptif dengan masker Mahalanobis pada ruang warna CIELAB, YCrCb, dan HSV untuk membuang latar/watermark, serta *unsharp mask* untuk mempertegas pembuluh darah/urat.
  - Resize ke `224×224` px (ROI `384` px) dan **TTA 8 view** saat ekstraksi fitur (4 view pada ConvNeXt fine-tune).
  - Augmentasi pelatihan hanya geometrik (*crop*, *flip*, rotasi 20°). Augmentasi perubahan *hue* atau *white balance* tidak digunakan saat training agar tidak membalik label undertone.
- **Season (`backend/ml/season_model.py` & `ml/nb_generated/season_nb.py`):**
  - Deteksi wajah (`RetinaFace/MobileNet`) + *face parsing* (`FaRL/LaPa/448`) memisahkan piksel ke 8 label (`bg`, `skin`, `hair`, `eye`, `brow`, `lip`, `nose`, `mouth`). Jika wajah tidak terdeteksi oleh parser, digunakan `heuristic_labelmap` sebagai *fallback*.
  - Citra **RGB-M** (wajah + rambut, latar hitam) di-*crop* dan *letterbox* ke `352` px lalu di-resize ke `288` px untuk ConvNeXt-Tiny dengan TTA *horizontal flip*.
  - Ekstraksi **120 fitur warna** (CIELAB, HSV, YCrCb, kroma $C^*$, kontras antarbagian $\Delta E^*_{ab}$, dan ITA°) dari 5 organ (`skin`, `hair`, `eye`, `lip`, `brow`) sebagai masukan LightGBM.
  - Augmentasi pelatihan: geometrik + adaptasi kromatik ringan (±250 K).
- **Kamera Live (`POST /api/frame/check`):**
  - Deteksi wajah memakai OpenCV **YuNet**, validasi eksposur, ketajaman, dan *Gray-World white balance* (dapat diatur via `GLOWMATCH_WHITE_BALANCE` & `GLOWMATCH_WB_STRENGTH`).

---

## 3. Arsitektur Model Undertone (`topic-b`)

Notebook sumber: `Model/EXP-20261008-163613-7e87.ipynb` (`backend/ml/undertone_model.py`).

![Pipeline Model Undertone](./assets/undertone_pipe.svg)

Model menggabungkan dua cabang secara terbobot:
1. **Cabang Fitur Beku + SVM RBF (bobot `0,171`):** DINOv2 ViT-S/14 (`timm/vit_small_patch14_dinov2.lvd142m`, 768 dimensi dari *mean patch token* + *CLS token*, TTA 8 view) digabung dengan 61 fitur warna -> PCA 64 dimensi -> SVM RBF (di-tuning 40 *trial* Optuna).
2. **Cabang Fine-Tune CNN (bobot `0,829`):** ConvNeXt-Tiny 5-fold dengan `features[0..3]` dibekukan, stage akhir dan kepala klasifikasi (`Dropout(0.3) -> Linear(768, 3)`) dilatih ulang (maks 15 epoch, *early stopping* 4, batch 16, AdamW, OneCycleLR, *label smoothing* 0,1).

$$P = 0{,}171 \cdot P_{\text{SVM}} + 0{,}829 \cdot P_{\text{ConvNeXt}}$$

### Perbandingan & Evaluasi Model Undertone (79 Citra Uji)

![Perbandingan Model Undertone](./assets/ut_compare.png)

| Model | Acc CV | Acc Uji | Macro-F1 Uji | Gap Train–CV |
|---|---:|---:|---:|---:|
| LogReg (PCA 32) | 0,533 | 0,595 | 0,582 | 0,067 |
| SVM RBF (PCA 64) | 0,532 | 0,608 | 0,584 | 0,145 |
| ConvNeXt-T fine-tune | 0,599 | 0,671 | 0,664 | 0,265 |
| **Ensemble SVM + ConvNeXt (Final)** | **0,605** | **0,696** | **0,690** | – |

Metrik per kelas pada 79 citra uji:

| Kelas | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| `cool` | 0,588 | 0,769 | 0,667 | 13 |
| `neutral` | 0,730 | 0,692 | 0,711 | 39 |
| `warm` | 0,720 | 0,667 | 0,692 | 27 |
| **Macro Avg** | **0,679** | **0,709** | **0,690** | **79** |

![Confusion Matrix dan Learning Curve Undertone](./assets/ut_cell15_0.png)

---

## 4. Arsitektur Model Season v3 (`topic-a`)

Notebook sumber: `Model/armocromia_season_detection_v3.ipynb` (`backend/ml/season_model.py`).

![Pipeline Model Season](./assets/season_pipe.svg)

Model aplikasi menggunakan *ensemble* dua keluarga model yang ringan di CPU (menggantikan ensemble 7 model / 25 jaringan deep learning dari eksperimen penuh):
1. **ConvNeXt-Tiny Berkepala Hierarkis (5 fold, `convnext_tiny.fb_in22k_ft_in1k`):**
   - Dilatih *full fine-tune* pada citra RGB-M `288×288` px dengan loss hierarkis:
     $$\mathcal{L} = \mathcal{L}_{\text{season}} + \mathcal{L}_{\text{sub}} + 0{,}5\,\mathcal{L}_{\text{seg}} + 0{,}5\,\mathcal{L}_{\text{kons}}$$
   - Dua kepala linear: **4 season induk** dan **12 sub-season**. Probabilitas digabungkan agar konsisten:
     $$P^*(\text{sub}_k) = \frac{P_{\text{sub}}(\text{sub}_k) \cdot P_{\text{season}}(\text{induk}(k))}{\sum_j P_{\text{sub}}(\text{sub}_j) \cdot P_{\text{season}}(\text{induk}(j))}$$
2. **LightGBM Tabular (30 booster, 5 fold):**
   - Terdiri dari `lgb_flat` (5 booster 12 kelas) dan `lgb_hier` (5 booster season induk + 20 booster *expert* 4 season × 5 fold) pada 120 fitur warna organ wajah.
3. **Fusi & Kalibrasi:**
   - Probabilitas masing-masing cabang dikalibrasi dengan *temperature scaling* lalu digabung:
     - Artefak produksi Hugging Face (`mautobat04/glowmatch-models`): **0,75 ConvNeXt-T + 0,25 LightGBM** (suhu 2,96 / 1,07 / 1,06).
     - Run sebelumnya (17 Nov 2026): 0,90 ConvNeXt-T + 0,10 LightGBM (suhu 3,18 / 1,08 / 1,07).
   - Keputusan hierarkis (`family_first`): pilih keluarga season dengan massa probabilitas tertinggi lebih dulu, lalu sub-season terbaik di dalamnya.
   - Himpunan kandidat konformal (`CONFORMAL_ALPHA = 0.20`, ~80% cakupan) dan ambang status keyakinan (`yakin` vs `perlu_konfirmasi`) dihitung dari prediksi OOF oleh `backend/scripts/extract_models.py repack`.

### Perbandingan & Evaluasi Model Season (912 Citra Uji Resmi)

*(Tebakan acak: 25% untuk 4 season dan 8,3% untuk 12 sub-season)*

![Perbandingan Model Season](./assets/season_compare.png)

| Model | Acc Season | Acc Sub-Season | Macro-F1 Sub | Top-3 Sub |
|---|---:|---:|---:|---:|
| ResNet-50 (baseline) | 54,93% | 33,33% | 0,302 | 67,4% |
| EfficientNetV2-S | 56,47% | 32,89% | 0,302 | 67,5% |
| ConvNeXt-T hierarkis | 58,77% | 34,76% | 0,327 | 69,9% |
| U-Net ResNet-34 | 57,79% | 34,76% | 0,321 | 69,3% |
| LightGBM 120 fitur | 56,36% | 33,88% | 0,309 | 68,4% |
| Ensemble 7 model (acuan notebook) | **58,99%** | **36,18%** | **0,335** | 72,0% |
| **Model Aplikasi (0,75 ConvNeXt-T + 0,25 LGBM)** | **58,77%** | **35,86%** | **0,330** | **73,0%** |

Metrik per season pada 912 citra uji:

| Season | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| Autunno (Autumn) | 0,595 | 0,591 | 0,593 | 259 |
| Estate (Summer) | 0,529 | 0,591 | 0,558 | 186 |
| Inverno (Winter) | 0,658 | 0,708 | **0,682** | 264 |
| Primavera (Spring) | 0,528 | 0,424 | 0,470 | 203 |

![Confusion Matrix Season](./assets/cm_season.png)

---

## 5. Analisis Kesalahan

- **Undertone:** Tidak pernah salah menebak `cool` sebagai `warm` atau sebaliknya. Kesalahan terkonsentrasi antara kelas `neutral` dengan `warm`/`cool` (7 `neutral` -> `warm`, 7 `warm` -> `neutral`), terutama akibat filter foto atau lampu kekuningan.
- **Season:** Sebanyak **276 dari 376 kesalahan season (73,4%)** merupakan kesalahan arah undertone (menukar season hangat dan dingin yang tingkat kecerahan/kegelapannya mirip):
  - `autunno-deep` -> `inverno-deep` (33 kasus)
  - `inverno-cool` -> `inverno-deep` (26 kasus, masih satu keluarga)
  - `inverno-deep` -> `autunno-deep` (19 kasus)
  - `primavera-light` -> `estate-soft` (18 kasus)
  - `estate-soft` -> `estate-cool` (17 kasus, masih satu keluarga)
- Penyebab utama: pergeseran pencahayaan/white balance, riasan dan pewarnaan rambut pada foto selebritas, sifat kontinu batas sub-season, serta ukuran iris mata yang kecil pada resolusi `288` px.

Temuan bahwa 73,4% kesalahan berasal dari arah undertone menjadi dasar utama perancangan **Rules Engine Gatekeeper**.

---

## 6. Rules Engine Gatekeeper & Roda 12-Season

Implementasi: `backend/app/rules_engine.py`.

### Aturan Bisnis Gatekeeper
- **`WARM` (dari foto pergelangan):** Mengunci hasil otomatis hanya ke keluarga **Spring** (`primavera_*`) atau **Autumn** (`autunno_*`).
- **`COOL` (dari foto pergelangan):** Mengunci hasil otomatis hanya ke keluarga **Summer** (`estate_*`) atau **Winter** (`inverno_*`).
- **`NEUTRAL` atau tanpa foto pergelangan:** Tidak dikunci; mengikuti kecenderungan hangat/dingin (`season_p_warm >= 0.5`) model Season sendiri.
- **Deteksi konflik (`conflict`):** Bernilai `true` jika massa probabilitas sisi undertone model Season di bawah ambang `0,25` terhadap undertone pergelangan.
- **Penentuan akhir:** Probabilitas pada kelas yang diizinkan dinormalisasi ulang lalu dipilih secara hierarkis (`family_first`).

### Roda 12-Season (*Visual Swapping*)

Urutan melingkar (`WHEEL`) yang menentukan 2 season tetangga untuk perbandingan manual di frontend:

```text
primavera_light ─ primavera_warm ─ primavera_bright
       │                                  │
  estate_light                      inverno_bright
       │                                  │
  estate_cool                        inverno_cool
       │                                  │
  estate_soft                        inverno_deep
       │                                  │
  autunno_soft ─── autunno_warm ─── autunno_deep
```

Empat pasangan perbatasan lintas undertone:
- `primavera_light` <-> `estate_light` (Light Spring <-> Light Summer)
- `primavera_bright` <-> `inverno_bright` (Bright Spring <-> Bright Winter)
- `inverno_deep` <-> `autunno_deep` (Deep Winter <-> Deep Autumn)
- `autunno_soft` <-> `estate_soft` (Soft Autumn <-> Soft Summer)

Jika undertone `neutral` dan hasil berada di kelas *"true"* (kedua tetangga satu sisi), sistem menambahkan 1 kandidat terbaik dari sisi undertone seberang (`relation: "opposite_side_best"`).

---

## 7. Ringkasan Eksperimen (`branch: model_history`)

Tercatat **17 eksperimen** pada *registry* otomatis di branch `model_history`:

### `topic-a` — Season / Armocromia (11 Eksperimen, Owner: Fatih Itsbatul Haq)

| Experiment ID | Model | F1 | Tanggal |
|---|---|---:|---|
| `EXP-20261117-004154-09d5` | Hierarchical Ensemble v3 + Soft voting Optuna + chromatic arbiter | **0,3350** | 2026-11-17 |
| `EXP-20261115-155423-d1ca` | Hierarchical Ensemble v3 + Soft voting Optuna | 0,3297 | 2026-11-15 |
| `EXP-20261023-192230-45bf` | DINOv3 ViT-S/16 Fusion + fitur tahan white balance | 0,3282 | 2026-10-23 |
| `EXP-20261015-154748-c376` | DINOv3 ViT-B/16 + ViT-S/16 Fusion | 0,3246 | 2026-10-15 |
| `EXP-20261012-191927-3fc3` | DINOv3 ViT | 0,3232 | 2026-10-12 |
| `EXP-20261014-210445-07c0` | DINOv3 ViT-B/16 Fusion | 0,3205 | 2026-10-14 |
| `EXP-20261020-111752-4ace` | Audit `emb_color_lr` (DINOv3 ViT-S frozen + Lab) | 0,3062 | 2026-10-20 |
| `EXP-20261007-141215-f4c5` | FaRL16 | 0,2741 | 2026-10-07 |
| `EXP-20261006-152728-5f94` | EfficientNet-B0 | 0,2604 | 2026-10-06 |
| `EXP-20261007-131650-8bb4` | EfficientNet-B0 | 0,2585 | 2026-10-07 |
| `EXP-20261007-111955-3fc1` | EfficientNet-B0 | 0,2515 | 2026-10-07 |

### `topic-b` — Undertone Pergelangan (6 Eksperimen, Owner: Egyanta Bareka Sebayang)

| Experiment ID | Model | F1 (%) | Tanggal |
|---|---|---:|---|
| `EXP-20261008-163613-7e87` | Ensemble(`svm (tuned)`, `convnext_finetune`) on `dinov2_vits14` + color | **68,98** | 2026-10-08 |
| `EXP-20261008-145741-57f4` | ConvNeXt-Tiny + XGBoost | 60,68 | 2026-10-08 |
| `EXP-20261007-194428-8b7e` | ConvNeXt V2 | 55,70 | 2026-10-07 |
| `EXP-20261007-193310-43fb` | ConvNeXt V2 | 55,70 | 2026-10-07 |
| `EXP-20261007-200149-7175` | ResNet-50 | 53,43 | 2026-10-07 |
| `EXP-20261007-202830-6697` | Enhanced Journal CNN | 50,50 | 2026-10-07 |

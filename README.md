# SISBA — Sistem Manajemen Bantuan Biaya Pendidikan Siswa

Aplikasi demonstrasi untuk membantu sekolah mengelola pengajuan bantuan biaya pendidikan: data siswa, dokumen pendukung, penilaian awal, survei rumah, dan keputusan akhir.

> **Catatan:** aplikasi ini adalah MVP take-home test. Seluruh akun dan sample data bersifat sintetis. Rubric scoring di bawah adalah asumsi demonstrasi, bukan kebijakan resmi sekolah.

## Demo online

Link demo: https://sm888sm.pythonanywhere.com/

> **Catatan demo online:** upload image tidak tersedia karena keterbatasan fitur cloud.

## 1. Pemahaman masalah

Proses manual melalui dokumen fisik dan Microsoft Excel berisiko menimbulkan input ganda, kesalahan pencatatan, penilaian yang tidak konsisten, dan sulitnya memantau progres setiap pengajuan.

SISBA menyediakan database terpusat, pemeriksaan dokumen, kalkulasi skor awal yang transparan, workflow asesor dan survei, serta pencatatan keputusan akhir.

## 2. Fitur MVP

- Login dan role-based access: Admin, Operator, Assessor, Surveyor, Decision Maker.
- Master data siswa dengan NIS unik.
- Pengajuan bantuan per siswa per tahun ajaran.
- Data profil ekonomi keluarga.
- Upload dokumen PDF/JPG/JPEG/PNG (maksimum 5 MB) atau referensi dokumen simulasi.
- Verifikasi SKTM dan dokumen pendukung.
- Weighted scoring (SAW sederhana) dengan breakdown per kriteria.
- Rekomendasi asesor dan catatan penilaian.
- Pencatatan survei rumah.
- Keputusan akhir sekolah dengan alasan.
- Dashboard, pencarian, filter, dan ekspor CSV.
- Audit log untuk tindakan penting.

## 3. Technology stack

- Python 3.12+
- Django 5.2 LTS series
- SQLite untuk local quick start
- PostgreSQL 16 untuk Docker Compose
- Django Templates dan custom CSS (tanpa frontend build step)

Arsitektur adalah modular monolith. Business logic workflow dan scoring berada pada service layer, bukan disebar di template.

## 4. Metode penilaian dan asumsi

Metode demo: **Rule-Based Weighted Scoring / Simple Additive Weighting (SAW)**.

`total_score = Σ (criterion_score × criterion_weight)`

Semua nilai kriteria berada pada skala 0–100.

| Kriteria | Bobot |
|---|---:|
| Pendapatan per kapita | 50% |
| Jumlah tanggungan | 20% |
| Stabilitas penghasilan | 15% |
| Kondisi tempat tinggal | 15% |
| **Total** | **100%** |

Semua bobot dan kategori skor adalah **demo assumptions** yang perlu disetujui sekolah sebelum dipakai untuk keputusan nyata. Skor hanya mendukung prioritas asesmen; skor tidak otomatis memutuskan kelayakan. Asesor memberikan rekomendasi survei dan sekolah membuat keputusan akhir setelah survei.

Pendapatan per kapita dihitung sebagai pendapatan keluarga bulanan dibagi jumlah anggota keluarga. Data kosong/invalid menimbulkan validation error, bukan dianggap bernilai nol.

## 5. Workflow

1. Operator membuat pengajuan dan profil keluarga.
2. Operator mengunggah SKTM dan dokumen pendukung.
3. Operator mengirim pengajuan.
4. Operator memverifikasi seluruh dokumen terbaru; SKTM wajib terverifikasi.
5. Asesor menjalankan scoring dan memberi rekomendasi.
6. Pengajuan yang direkomendasikan masuk antrean survei.
7. Surveyor memulai dan menyimpan hasil survei rumah.
8. Decision Maker menetapkan approved/rejected beserta alasan.

Backend memvalidasi setiap transisi status. Keputusan akhir tidak dapat disimpan sebelum survei selesai.

## 6. Struktur project

```text
config/                 Django project configuration
core/models.py          Data model and relationships
core/forms.py           Django forms and validation
core/permissions.py     Role-based view access
core/services.py        Scoring, workflow transitions, audit log
core/views.py           Server-rendered application views
core/templates/core/   HTML templates
core/static/core/       CSS
core/management/        Synthetic demo data command
fixtures/               Small synthetic household dataset
core/tests/             Automated tests
```

## 7. Menjalankan secara lokal (SQLite)

Membutuhkan Python 3.12 atau lebih baru.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

Buka http://127.0.0.1:8000/.

Untuk membuat sample data dengan skala berbeda:

```bash
python manage.py seed_demo_data --students 1200 --applications 200
```

Command ini menggunakan `fixtures/sample_households.csv` sebagai delapan sample record pertama dan menghasilkan record sisanya secara sintetis. Command ini ditujukan untuk database demo yang bersih. Command ini menghindari NIS duplikat dan satu pengajuan per siswa/tahun, tetapi tidak membangun ulang atau me-reset data yang sudah ada.

## 8. Demo credentials

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin-demo-123` |
| Operator | `operator` | `operator-demo-123` |
| Assessor | `assessor` | `assessor-demo-123` |
| Surveyor | `surveyor` | `surveyor-demo-123` |
| Decision Maker | `decisionmaker` | `decision-demo-123` |

Ubah credentials ini sebelum digunakan secara bersama/public. Akun dibuat oleh `seed_demo_data`.

## 9. Menjalankan dengan PostgreSQL (Docker Compose)

```bash
docker compose up --build
```

Kemudian, di terminal lain:

```bash
docker compose exec web python manage.py seed_demo_data
```

Buka http://127.0.0.1:8000/.

## 10. Menjalankan tests

```bash
python manage.py test
```

Tests mencakup rentang scoring, data household yang invalid, workflow transition guards, dan prasyarat verifikasi SKTM.

## 11. Limitations

- Tidak ada integrasi dengan verifikasi dokumen pemerintah/pihak ketiga.
- Tidak ada student self-service portal; operator memasukkan pengajuan sesuai yang ditentukan dalam case study.
- Kategori dan bobot scoring bersifat ilustratif dan memerlukan persetujuan kebijakan sekolah.
- Tidak ada integrasi notifikasi (email/WhatsApp).
- Local media storage dan Django development server hanya untuk demonstrasi.
- Diperlukan kontrol produksi tambahan: private object storage, malware scanning, secure secret management, HTTPS, backups, retention policy, monitoring, dan formal privacy/security review.
- Pada demo online, upload image tidak tersedia karena keterbatasan fitur cloud.

## 12. Potensi perbaikan

- Configurable assessment criteria dan effective-dated scoring versions.
- Student/parent submission portal.
- Modul approval quota dan budget allocation.
- Notifikasi dan survey scheduling.
- Audit history yang lebih detail dan immutable decision snapshots.
- Production deployment dengan private document storage dan operational monitoring.

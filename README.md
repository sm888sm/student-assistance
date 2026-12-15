# SISBA — Student Financial Assistance Management System

Aplikasi demonstrasi untuk membantu sekolah mengelola pengajuan bantuan biaya pendidikan: data siswa, dokumen pendukung, penilaian awal, survei rumah, dan keputusan akhir.

> **Catatan:** aplikasi ini adalah MVP take-home test. Seluruh akun dan sample data bersifat sintetis. Rubric scoring di bawah adalah asumsi demonstrasi, bukan kebijakan resmi sekolah.

## 1. Problem understanding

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

## 4. Assessment method and assumptions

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

## 6. Project structure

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

## 7. Run locally (SQLite)

Requires Python 3.12 or newer.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

Open http://127.0.0.1:8000/.

To create sample data with a different scale:

```bash
python manage.py seed_demo_data --students 1200 --applications 200
```

The command uses `fixtures/sample_households.csv` as the first eight sample records and generates the remaining records synthetically. It is intended for a clean demo database. It avoids duplicate NIS and one application per student/year, but it does not rebuild or reset existing data.

## 8. Demo credentials

| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `admin-demo-123` |
| Operator | `operator` | `operator-demo-123` |
| Assessor | `assessor` | `assessor-demo-123` |
| Surveyor | `surveyor` | `surveyor-demo-123` |
| Decision Maker | `decisionmaker` | `decision-demo-123` |

Change these credentials before any shared/public use. Accounts are created by `seed_demo_data`.

## 9. Run with PostgreSQL (Docker Compose)

```bash
docker compose up --build
```

Then, in another terminal:

```bash
docker compose exec web python manage.py seed_demo_data
```

Open http://127.0.0.1:8000/.

## 10. Run tests

```bash
python manage.py test
```

The tests cover scoring ranges, invalid household data, workflow transition guards, and the SKTM verification prerequisite.

## 11. Limitations

- No integration with government/third-party document verification.
- No student self-service portal; operator enters applications as specified in the case study.
- Scoring categories and weights are illustrative and require school policy approval.
- No notification integration (email/WhatsApp).
- Local media storage and Django development server are for demonstration only.
- Additional production controls are needed: private object storage, malware scanning, secure secret management, HTTPS, backups, retention policy, monitoring, and formal privacy/security review.

## 12. Potential improvements

- Configurable assessment criteria and effective-dated scoring versions.
- Student/parent submission portal.
- Approval quota and budget allocation module.
- Notifications and survey scheduling.
- More detailed audit history and immutable decision snapshots.
- Production deployment with private document storage and operational monitoring.

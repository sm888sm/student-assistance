import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Student",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nis", models.CharField(max_length=30, unique=True, verbose_name="NIS")),
                ("full_name", models.CharField(max_length=160, verbose_name="Nama lengkap")),
                ("class_name", models.CharField(max_length=40, verbose_name="Kelas")),
                ("grade", models.CharField(blank=True, max_length=20, verbose_name="Tingkat")),
                ("is_active", models.BooleanField(default=True, verbose_name="Siswa aktif")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["full_name"]},
        ),
        migrations.CreateModel(
            name="Application",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("academic_year", models.CharField(help_text="Contoh: 2026/2027", max_length=9, verbose_name="Tahun ajaran")),
                ("status", models.CharField(choices=[("draft", "Draft"), ("submitted", "Diajukan"), ("needs_correction", "Perlu perbaikan"), ("verified", "Terverifikasi"), ("assessed", "Sudah dinilai"), ("not_recommended", "Tidak direkomendasikan"), ("survey_pending", "Menunggu survei"), ("survey_in_progress", "Survei berlangsung"), ("survey_completed", "Survei selesai"), ("approved", "Disetujui"), ("rejected", "Ditolak")], default="draft", max_length=30)),
                ("submitted_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_applications", to=settings.AUTH_USER_MODEL)),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="applications", to="core.student")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="HouseholdProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("monthly_income", models.DecimalField(decimal_places=0, max_digits=14, validators=[django.core.validators.MinValueValidator(0)], verbose_name="Pendapatan keluarga per bulan")),
                ("household_members", models.PositiveSmallIntegerField(validators=[django.core.validators.MinValueValidator(1)], verbose_name="Jumlah anggota keluarga")),
                ("dependents", models.PositiveSmallIntegerField(default=0, verbose_name="Jumlah tanggungan")),
                ("income_source", models.CharField(choices=[("unstable", "Tidak tetap"), ("irregular", "Serabutan/tidak menentu"), ("contract", "Kontrak/temporer"), ("permanent", "Tetap")], max_length=20)),
                ("housing_condition", models.CharField(choices=[("poor", "Kurang layak"), ("basic", "Sederhana"), ("adequate", "Cukup layak"), ("good", "Layak/baik")], max_length=20)),
                ("notes", models.TextField(blank=True, verbose_name="Catatan kondisi keluarga")),
                ("application", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="household_profile", to="core.application")),
            ],
        ),
        migrations.CreateModel(
            name="Document",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("document_type", models.CharField(choices=[("sktm", "Surat Keterangan Tidak Mampu (SKTM)"), ("family_card", "Kartu Keluarga"), ("income_proof", "Bukti penghasilan"), ("other", "Dokumen lain")], max_length=30)),
                ("file", models.FileField(blank=True, null=True, upload_to="application_documents/%Y/%m/")),
                ("simulated_reference", models.CharField(blank=True, help_text="Gunakan untuk dokumen simulasi/demo tanpa file asli.", max_length=160)),
                ("verification_status", models.CharField(choices=[("pending", "Menunggu verifikasi"), ("verified", "Terverifikasi"), ("rejected", "Ditolak/perlu perbaikan")], default="pending", max_length=20)),
                ("verification_note", models.TextField(blank=True)),
                ("verified_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("application", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="documents", to="core.application")),
                ("uploaded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="uploaded_documents", to=settings.AUTH_USER_MODEL)),
                ("verified_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="verified_documents", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["document_type", "-created_at"]},
        ),
        migrations.CreateModel(
            name="Assessment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("total_score", models.DecimalField(decimal_places=2, max_digits=5)),
                ("scoring_version", models.CharField(default="demo-v1", max_length=30)),
                ("score_breakdown", models.JSONField(default=dict)),
                ("recommendation", models.CharField(choices=[("recommended", "Direkomendasikan untuk survei"), ("not_recommended", "Tidak direkomendasikan"), ("needs_clarification", "Perlu klarifikasi")], max_length=30)),
                ("assessor_note", models.TextField(blank=True)),
                ("assessed_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("application", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="assessment", to="core.application")),
                ("assessor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="Survey",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("survey_date", models.DateField(default=django.utils.timezone.localdate)),
                ("housing_observation", models.CharField(choices=[("poor", "Kurang layak"), ("basic", "Sederhana"), ("adequate", "Cukup layak"), ("good", "Layak/baik")], max_length=20)),
                ("income_observation", models.CharField(choices=[("unstable", "Tidak tetap"), ("irregular", "Serabutan/tidak menentu"), ("contract", "Kontrak/temporer"), ("permanent", "Tetap")], max_length=20)),
                ("recommendation", models.CharField(choices=[("supportive", "Mendukung pemberian bantuan"), ("not_supportive", "Tidak mendukung pemberian bantuan"), ("needs_review", "Perlu peninjauan lanjutan")], max_length=30)),
                ("survey_notes", models.TextField()),
                ("completed_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("application", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="survey", to="core.application")),
                ("surveyor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="surveys", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="Decision",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("outcome", models.CharField(choices=[("approved", "Disetujui"), ("rejected", "Ditolak")], max_length=20)),
                ("decision_reason", models.TextField()),
                ("decided_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("application", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="decision", to="core.application")),
                ("decided_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="decisions", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="AuditLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(max_length=80)),
                ("target_type", models.CharField(max_length=80)),
                ("target_id", models.PositiveBigIntegerField()),
                ("details", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="audit_events", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="application",
            constraint=models.UniqueConstraint(fields=("student", "academic_year"), name="unique_student_application_per_year"),
        ),
    ]

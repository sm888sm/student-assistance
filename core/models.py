from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Student(models.Model):
    nis = models.CharField(max_length=30, unique=True, verbose_name="NIS")
    full_name = models.CharField(max_length=160, verbose_name="Nama lengkap")
    class_name = models.CharField(max_length=40, verbose_name="Kelas")
    grade = models.CharField(max_length=20, blank=True, verbose_name="Tingkat")
    is_active = models.BooleanField(default=True, verbose_name="Siswa aktif")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.nis} — {self.full_name}"


class Application(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Diajukan"
        NEEDS_CORRECTION = "needs_correction", "Perlu perbaikan"
        VERIFIED = "verified", "Terverifikasi"
        ASSESSED = "assessed", "Sudah dinilai"
        NOT_RECOMMENDED = "not_recommended", "Tidak direkomendasikan"
        SURVEY_PENDING = "survey_pending", "Menunggu survei"
        SURVEY_IN_PROGRESS = "survey_in_progress", "Survei berlangsung"
        SURVEY_COMPLETED = "survey_completed", "Survei selesai"
        APPROVED = "approved", "Disetujui"
        REJECTED = "rejected", "Ditolak"

    student = models.ForeignKey(Student, on_delete=models.PROTECT, related_name="applications")
    academic_year = models.CharField(max_length=9, help_text="Contoh: 2026/2027", verbose_name="Tahun ajaran")
    status = models.CharField(max_length=30, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_applications")
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["student", "academic_year"], name="unique_student_application_per_year")
        ]

    def __str__(self):
        return f"{self.student.full_name} ({self.academic_year})"

    @property
    def latest_score(self):
        return getattr(self.assessment, "total_score", None)


class HouseholdProfile(models.Model):
    class IncomeSource(models.TextChoices):
        UNSTABLE = "unstable", "Tidak tetap"
        IRREGULAR = "irregular", "Serabutan/tidak menentu"
        CONTRACT = "contract", "Kontrak/temporer"
        PERMANENT = "permanent", "Tetap"

    class HousingCondition(models.TextChoices):
        POOR = "poor", "Kurang layak"
        BASIC = "basic", "Sederhana"
        ADEQUATE = "adequate", "Cukup layak"
        GOOD = "good", "Layak/baik"

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="household_profile")
    monthly_income = models.DecimalField(max_digits=14, decimal_places=0, validators=[MinValueValidator(0)], verbose_name="Pendapatan keluarga per bulan")
    household_members = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)], verbose_name="Jumlah anggota keluarga")
    dependents = models.PositiveSmallIntegerField(default=0, verbose_name="Jumlah tanggungan")
    income_source = models.CharField(max_length=20, choices=IncomeSource.choices)
    housing_condition = models.CharField(max_length=20, choices=HousingCondition.choices)
    notes = models.TextField(blank=True, verbose_name="Catatan kondisi keluarga")

    def __str__(self):
        return f"Profil keluarga — {self.application}"


class Document(models.Model):
    class DocumentType(models.TextChoices):
        SKTM = "sktm", "Surat Keterangan Tidak Mampu (SKTM)"
        FAMILY_CARD = "family_card", "Kartu Keluarga"
        INCOME_PROOF = "income_proof", "Bukti penghasilan"
        OTHER = "other", "Dokumen lain"

    class VerificationStatus(models.TextChoices):
        PENDING = "pending", "Menunggu verifikasi"
        VERIFIED = "verified", "Terverifikasi"
        REJECTED = "rejected", "Ditolak/perlu perbaikan"

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(max_length=30, choices=DocumentType.choices)
    file = models.FileField(upload_to="application_documents/%Y/%m/", blank=True, null=True)
    simulated_reference = models.CharField(max_length=160, blank=True, help_text="Gunakan untuk dokumen simulasi/demo tanpa file asli.")
    verification_status = models.CharField(max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING)
    verification_note = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="uploaded_documents")
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="verified_documents")
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["document_type", "-created_at"]

    def __str__(self):
        return f"{self.get_document_type_display()} — {self.application}"


class Assessment(models.Model):
    class Recommendation(models.TextChoices):
        RECOMMENDED = "recommended", "Direkomendasikan untuk survei"
        NOT_RECOMMENDED = "not_recommended", "Tidak direkomendasikan"
        NEEDS_CLARIFICATION = "needs_clarification", "Perlu klarifikasi"

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="assessment")
    assessor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assessments")
    total_score = models.DecimalField(max_digits=5, decimal_places=2)
    scoring_version = models.CharField(max_length=30, default="demo-v1")
    score_breakdown = models.JSONField(default=dict)
    recommendation = models.CharField(max_length=30, choices=Recommendation.choices)
    assessor_note = models.TextField(blank=True)
    assessed_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Penilaian {self.application} — {self.total_score}"


class Survey(models.Model):
    class Recommendation(models.TextChoices):
        SUPPORTIVE = "supportive", "Mendukung pemberian bantuan"
        NOT_SUPPORTIVE = "not_supportive", "Tidak mendukung pemberian bantuan"
        NEEDS_REVIEW = "needs_review", "Perlu peninjauan lanjutan"

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="survey")
    surveyor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="surveys")
    survey_date = models.DateField(default=timezone.localdate)
    housing_observation = models.CharField(max_length=20, choices=HouseholdProfile.HousingCondition.choices)
    income_observation = models.CharField(max_length=20, choices=HouseholdProfile.IncomeSource.choices)
    recommendation = models.CharField(max_length=30, choices=Recommendation.choices)
    survey_notes = models.TextField()
    completed_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Survei {self.application}"


class Decision(models.Model):
    class Outcome(models.TextChoices):
        APPROVED = "approved", "Disetujui"
        REJECTED = "rejected", "Ditolak"

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name="decision")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="decisions")
    outcome = models.CharField(max_length=20, choices=Outcome.choices)
    decision_reason = models.TextField()
    decided_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Keputusan {self.application}: {self.get_outcome_display()}"


class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="audit_events")
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=80)
    target_id = models.PositiveBigIntegerField()
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.actor} — {self.action} — {self.target_type}:{self.target_id}"

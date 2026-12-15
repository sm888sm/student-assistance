from decimal import Decimal, ROUND_HALF_UP
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Application, Assessment, AuditLog, Document, HouseholdProfile

SCORING_VERSION = "demo-v1"
WEIGHTS = {
    "income_per_capita": Decimal("0.50"),
    "dependents": Decimal("0.20"),
    "income_stability": Decimal("0.15"),
    "housing_condition": Decimal("0.15"),
}

# Contoh rubric untuk demonstrasi saja. Bukan kebijakan resmi sekolah.
def score_income_per_capita(value: Decimal) -> int:
    if value <= Decimal("500000"):
        return 100
    if value <= Decimal("750000"):
        return 80
    if value <= Decimal("1000000"):
        return 60
    if value <= Decimal("1500000"):
        return 40
    return 20


def score_dependents(value: int) -> int:
    if value >= 5:
        return 100
    if value >= 3:
        return 80
    if value == 2:
        return 60
    if value == 1:
        return 40
    return 20


def score_income_stability(value: str) -> int:
    mapping = {"unstable": 100, "irregular": 80, "contract": 60, "permanent": 30}
    if value not in mapping:
        raise ValidationError("Kategori sumber penghasilan tidak dikenal.")
    return mapping[value]


def score_housing(value: str) -> int:
    mapping = {"poor": 100, "basic": 75, "adequate": 50, "good": 20}
    if value not in mapping:
        raise ValidationError("Kategori kondisi rumah tidak dikenal.")
    return mapping[value]


def calculate_assessment(profile: HouseholdProfile) -> dict:
    if profile.household_members <= 0:
        raise ValidationError("Jumlah anggota keluarga harus lebih dari nol.")
    if profile.dependents < 0 or profile.dependents > profile.household_members:
        raise ValidationError("Jumlah tanggungan tidak valid.")
    if profile.monthly_income is None or profile.monthly_income < 0:
        raise ValidationError("Pendapatan bulanan wajib diisi dan tidak boleh negatif.")

    income_per_capita = Decimal(profile.monthly_income) / Decimal(profile.household_members)
    scores = {
        "income_per_capita": score_income_per_capita(income_per_capita),
        "dependents": score_dependents(profile.dependents),
        "income_stability": score_income_stability(profile.income_source),
        "housing_condition": score_housing(profile.housing_condition),
    }

    breakdown = {}
    total = Decimal("0")
    for criterion, weight in WEIGHTS.items():
        raw_score = Decimal(scores[criterion])
        weighted_score = raw_score * weight
        total += weighted_score
        breakdown[criterion] = {
            "score": int(raw_score),
            "weight": str(weight),
            "weighted_score": str(weighted_score),
        }

    return {
        "version": SCORING_VERSION,
        "income_per_capita": str(income_per_capita.quantize(Decimal("0.01"))),
        "total_score": total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "breakdown": breakdown,
    }


def log_action(actor, action, target, details=None):
    AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target.__class__.__name__,
        target_id=target.pk,
        details=details or {},
    )


ALLOWED_TRANSITIONS = {
    Application.Status.DRAFT: {Application.Status.SUBMITTED},
    Application.Status.SUBMITTED: {Application.Status.NEEDS_CORRECTION, Application.Status.VERIFIED},
    Application.Status.NEEDS_CORRECTION: {Application.Status.SUBMITTED},
    Application.Status.VERIFIED: {Application.Status.ASSESSED},
    Application.Status.ASSESSED: {Application.Status.SURVEY_PENDING, Application.Status.NOT_RECOMMENDED, Application.Status.NEEDS_CORRECTION},
    Application.Status.SURVEY_PENDING: {Application.Status.SURVEY_IN_PROGRESS},
    Application.Status.SURVEY_IN_PROGRESS: {Application.Status.SURVEY_COMPLETED},
    Application.Status.SURVEY_COMPLETED: {Application.Status.APPROVED, Application.Status.REJECTED},
}


@transaction.atomic
def transition_application(application, new_status, actor, note=""):
    application = Application.objects.select_for_update().get(pk=application.pk)
    allowed = ALLOWED_TRANSITIONS.get(application.status, set())
    if new_status not in allowed:
        raise ValidationError(f"Transisi status {application.get_status_display()} ke {new_status} tidak diizinkan.")
    old_status = application.status
    application.status = new_status
    if new_status == Application.Status.SUBMITTED and not application.submitted_at:
        application.submitted_at = timezone.now()
    application.save(update_fields=["status", "submitted_at", "updated_at"])
    log_action(actor, "status_changed", application, {"from": old_status, "to": new_status, "note": note})
    return application


@transaction.atomic
def verify_application_documents(application, actor):
    application = Application.objects.select_for_update().get(pk=application.pk)
    if application.status != Application.Status.SUBMITTED:
        raise ValidationError("Pengajuan harus dikirim ulang sebelum verifikasi dokumen.")
    docs = list(application.documents.order_by("document_type", "-created_at"))
    latest_by_type = {}
    for document in docs:
        latest_by_type.setdefault(document.document_type, document)
    sktm = latest_by_type.get(Document.DocumentType.SKTM)
    if sktm is None:
        raise ValidationError("Dokumen SKTM wajib tersedia.")
    if sktm.verification_status != Document.VerificationStatus.VERIFIED:
        raise ValidationError("SKTM terbaru harus berstatus terverifikasi.")
    pending_types = [doc.get_document_type_display() for doc in latest_by_type.values() if doc.verification_status == Document.VerificationStatus.PENDING]
    rejected_types = [doc.get_document_type_display() for doc in latest_by_type.values() if doc.verification_status == Document.VerificationStatus.REJECTED]
    if pending_types or rejected_types:
        details = ", ".join(pending_types + rejected_types)
        raise ValidationError(f"Masih ada dokumen terbaru yang belum lolos verifikasi: {details}.")
    return transition_application(application, Application.Status.VERIFIED, actor, "Dokumen wajib sudah diverifikasi")


def run_assessment(application, assessor, recommendation, note=""):
    with transaction.atomic():
        application = Application.objects.select_for_update().get(pk=application.pk)
        if application.status != Application.Status.VERIFIED:
            raise ValidationError("Asesmen hanya dapat dilakukan setelah dokumen terverifikasi.")
        if not hasattr(application, "household_profile"):
            raise ValidationError("Profil keluarga belum tersedia.")
        result = calculate_assessment(application.household_profile)
        assessment, _ = Assessment.objects.update_or_create(
            application=application,
            defaults={
                "assessor": assessor,
                "total_score": result["total_score"],
                "scoring_version": result["version"],
                "score_breakdown": {"criteria": result["breakdown"], "income_per_capita": result["income_per_capita"]},
                "recommendation": recommendation,
                "assessor_note": note,
                "assessed_at": timezone.now(),
            },
        )
        transition_application(application, Application.Status.ASSESSED, assessor, "Perhitungan asesmen selesai")
        target_status = {
            Assessment.Recommendation.RECOMMENDED: Application.Status.SURVEY_PENDING,
            Assessment.Recommendation.NOT_RECOMMENDED: Application.Status.NOT_RECOMMENDED,
            Assessment.Recommendation.NEEDS_CLARIFICATION: Application.Status.NEEDS_CORRECTION,
        }[recommendation]
        transition_application(application, target_status, assessor, f"Rekomendasi asesor: {recommendation}")
        log_action(assessor, "assessment_completed", assessment, {"score": str(result["total_score"]), "recommendation": recommendation})
        return assessment

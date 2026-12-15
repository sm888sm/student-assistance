import csv
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.core.exceptions import ValidationError

from .forms import (
    ApplicationCreateForm, AssessmentReviewForm, DecisionForm,
    DocumentForm, StudentForm, SurveyForm,
)
from .models import Application, Assessment, Decision, Document, HouseholdProfile, Student, Survey
from .permissions import role_required
from .services import log_action, run_assessment, transition_application, verify_application_documents


def handle_validation_error(request, error):
    if hasattr(error, "messages"):
        for message in error.messages:
            messages.error(request, message)
    elif hasattr(error, "items"):
        for field, errors in error.items():
            prefix = "" if field == "__all__" else f"{field}: "
            for item in errors:
                messages.error(request, prefix + str(item))
    else:
        messages.error(request, str(error))


@login_required
def dashboard(request):
    status_counts = {
        key: Application.objects.filter(status=key).count()
        for key, _label in Application.Status.choices
    }
    recent_applications = Application.objects.select_related("student", "created_by", "assessment", "decision").order_by("-created_at")[:8]
    context = {
        "total_students": Student.objects.filter(is_active=True).count(),
        "total_applications": Application.objects.count(),
        "pending_verification": status_counts.get(Application.Status.SUBMITTED, 0) + status_counts.get(Application.Status.NEEDS_CORRECTION, 0),
        "pending_survey": status_counts.get(Application.Status.SURVEY_PENDING, 0) + status_counts.get(Application.Status.SURVEY_IN_PROGRESS, 0),
        "approved": status_counts.get(Application.Status.APPROVED, 0),
        "rejected": status_counts.get(Application.Status.REJECTED, 0),
        "status_counts": status_counts,
        "status_choices": Application.Status.choices,
        "status_rows": [(label, status_counts.get(key, 0)) for key, label in Application.Status.choices if status_counts.get(key, 0)],
        "recent_applications": recent_applications,
    }
    return render(request, "core/dashboard.html", context)


@role_required("Admin", "Operator")
def student_list(request):
    query = request.GET.get("q", "").strip()
    students = Student.objects.all()
    if query:
        students = students.filter(Q(nis__icontains=query) | Q(full_name__icontains=query) | Q(class_name__icontains=query))
    return render(request, "core/student_list.html", {"students": students[:250], "query": query, "result_count": students.count()})


@role_required("Admin", "Operator")
def student_create(request):
    if request.method == "POST":
        form = StudentForm(request.POST)
        if form.is_valid():
            student = form.save()
            log_action(request.user, "student_created", student, {"nis": student.nis})
            messages.success(request, "Data siswa berhasil ditambahkan.")
            return redirect("student_list")
    else:
        form = StudentForm()
    return render(request, "core/form_page.html", {"form": form, "title": "Tambah siswa", "back_url": "student_list", "submit_label": "Simpan siswa"})


@role_required("Admin", "Operator", "Assessor", "Surveyor", "Decision Maker")
def application_list(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "")
    applications = Application.objects.select_related("student", "created_by", "assessment", "decision").all()
    if query:
        applications = applications.filter(Q(student__nis__icontains=query) | Q(student__full_name__icontains=query))
    if status:
        applications = applications.filter(status=status)
    return render(request, "core/application_list.html", {
        "applications": applications[:300], "query": query,
        "selected_status": status, "status_choices": Application.Status.choices,
        "result_count": applications.count(),
    })


@role_required("Admin", "Operator")
def application_create(request):
    if request.method == "POST":
        form = ApplicationCreateForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    application = form.save(commit=False)
                    application.created_by = request.user
                    application.status = Application.Status.DRAFT
                    application.save()
                    HouseholdProfile.objects.create(
                        application=application,
                        monthly_income=form.cleaned_data["monthly_income"],
                        household_members=form.cleaned_data["household_members"],
                        dependents=form.cleaned_data["dependents"],
                        income_source=form.cleaned_data["income_source"],
                        housing_condition=form.cleaned_data["housing_condition"],
                        notes=form.cleaned_data["household_notes"],
                    )
                    log_action(request.user, "application_created", application)
                messages.success(request, "Pengajuan berhasil dibuat. Tambahkan dokumen SKTM sebelum mengirim pengajuan.")
                return redirect("application_detail", pk=application.pk)
            except IntegrityError:
                form.add_error("student", "Siswa sudah memiliki pengajuan pada tahun ajaran tersebut.")
    else:
        form = ApplicationCreateForm()
    return render(request, "core/form_page.html", {"form": form, "title": "Buat pengajuan bantuan", "back_url": "application_list", "submit_label": "Buat pengajuan", "wide": True})


@role_required("Admin", "Operator")
def application_edit(request, pk):
    application = get_object_or_404(Application.objects.select_related("student"), pk=pk)
    if application.status not in {Application.Status.DRAFT, Application.Status.NEEDS_CORRECTION, Application.Status.SUBMITTED}:
        messages.error(request, "Pengajuan tidak dapat diedit pada tahap ini.")
        return redirect("application_detail", pk=pk)
    profile = application.household_profile
    initial = {
        "monthly_income": profile.monthly_income,
        "household_members": profile.household_members,
        "dependents": profile.dependents,
        "income_source": profile.income_source,
        "housing_condition": profile.housing_condition,
        "household_notes": profile.notes,
    }
    if request.method == "POST":
        form = ApplicationCreateForm(request.POST, instance=application)
        if form.is_valid():
            try:
                with transaction.atomic():
                    form.save()
                    profile.monthly_income = form.cleaned_data["monthly_income"]
                    profile.household_members = form.cleaned_data["household_members"]
                    profile.dependents = form.cleaned_data["dependents"]
                    profile.income_source = form.cleaned_data["income_source"]
                    profile.housing_condition = form.cleaned_data["housing_condition"]
                    profile.notes = form.cleaned_data["household_notes"]
                    profile.save()
                    log_action(request.user, "application_updated", application)
                messages.success(request, "Data pengajuan berhasil diperbarui.")
                return redirect("application_detail", pk=pk)
            except IntegrityError:
                form.add_error("student", "Siswa sudah memiliki pengajuan pada tahun ajaran tersebut.")
    else:
        form = ApplicationCreateForm(instance=application, initial=initial)
    return render(request, "core/form_page.html", {"form": form, "title": "Edit pengajuan", "back_url": "application_detail", "back_pk": pk, "submit_label": "Simpan perubahan", "wide": True})


@role_required("Admin", "Operator", "Assessor", "Surveyor", "Decision Maker")
def application_detail(request, pk):
    application = get_object_or_404(
        Application.objects.select_related("student", "created_by").prefetch_related("documents"), pk=pk
    )
    document_form = DocumentForm()
    assessment_form = AssessmentReviewForm()
    survey_form = SurveyForm()
    decision_form = DecisionForm()
    return render(request, "core/application_detail.html", {
        "application": application,
        "document_form": document_form,
        "assessment_form": assessment_form,
        "survey_form": survey_form,
        "decision_form": decision_form,
        "audit_logs": application_audit_logs(application),
        "can_operate": request.user.is_superuser or request.user.groups.filter(name__in=["Admin", "Operator"]).exists(),
        "can_assess": request.user.is_superuser or request.user.groups.filter(name__in=["Admin", "Assessor"]).exists(),
        "can_survey": request.user.is_superuser or request.user.groups.filter(name__in=["Admin", "Surveyor"]).exists(),
        "can_decide": request.user.is_superuser or request.user.groups.filter(name__in=["Admin", "Decision Maker"]).exists(),
    })


def application_audit_logs(application):
    from django.db.models import Q
    from .models import AuditLog
    document_ids = application.documents.values_list("id", flat=True)
    return AuditLog.objects.filter(
        Q(target_type="Application", target_id=application.pk)
        | Q(target_type="Document", target_id__in=document_ids)
    )[:15]


@role_required("Admin", "Operator")
def application_submit(request, pk):
    if request.method != "POST":
        return redirect("application_detail", pk=pk)
    application = get_object_or_404(Application, pk=pk)
    try:
        if not application.documents.filter(document_type=Document.DocumentType.SKTM).exists():
            raise ValidationError("Dokumen SKTM harus ditambahkan sebelum pengajuan dikirim.")
        if application.status == Application.Status.DRAFT:
            transition_application(application, Application.Status.SUBMITTED, request.user, "Diajukan oleh operator")
        elif application.status == Application.Status.NEEDS_CORRECTION:
            transition_application(application, Application.Status.SUBMITTED, request.user, "Pengajuan dikirim ulang setelah perbaikan")
        else:
            raise ValidationError("Pengajuan tidak dapat dikirim pada status saat ini.")
        messages.success(request, "Pengajuan berhasil dikirim untuk verifikasi dokumen.")
    except ValidationError as error:
        handle_validation_error(request, error)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Operator")
def document_upload(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if application.status not in {Application.Status.DRAFT, Application.Status.SUBMITTED, Application.Status.NEEDS_CORRECTION}:
        messages.error(request, "Dokumen tidak dapat ditambahkan pada tahap pengajuan saat ini.")
        return redirect("application_detail", pk=pk)
    if request.method == "POST":
        form = DocumentForm(request.POST, request.FILES)
        if form.is_valid():
            document = form.save(commit=False)
            document.application = application
            document.uploaded_by = request.user
            document.save()
            log_action(request.user, "document_uploaded", document, {"type": document.document_type})
            messages.success(request, "Dokumen berhasil ditambahkan.")
        else:
            handle_validation_error(request, form.errors)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Operator")
def document_verify(request, pk, decision):
    document = get_object_or_404(Document.objects.select_related("application"), pk=pk)
    if request.method == "POST":
        if document.application.status not in {Application.Status.SUBMITTED, Application.Status.NEEDS_CORRECTION}:
            messages.error(request, "Dokumen hanya dapat diverifikasi pada tahap verifikasi.")
        elif decision not in {"verify", "reject"}:
            messages.error(request, "Aksi verifikasi tidak valid.")
        else:
            document.verification_status = Document.VerificationStatus.VERIFIED if decision == "verify" else Document.VerificationStatus.REJECTED
            document.verified_by = request.user
            document.verified_at = timezone.now()
            document.verification_note = request.POST.get("verification_note", "").strip()
            document.save(update_fields=["verification_status", "verified_by", "verified_at", "verification_note"])
            log_action(request.user, "document_verified" if decision == "verify" else "document_rejected", document, {"note": document.verification_note})
            if decision == "reject" and document.application.status == Application.Status.SUBMITTED:
                transition_application(document.application, Application.Status.NEEDS_CORRECTION, request.user, "Ada dokumen yang perlu diperbaiki")
            messages.success(request, "Status dokumen berhasil diperbarui.")
    return redirect("application_detail", pk=document.application_id)


@role_required("Admin", "Operator", "Assessor", "Surveyor", "Decision Maker")
def document_download(request, pk):
    document = get_object_or_404(Document, pk=pk)
    if not document.file:
        messages.error(request, "Dokumen ini hanya memiliki referensi simulasi, bukan file untuk diunduh.")
        return redirect("application_detail", pk=document.application_id)
    try:
        file_handle = document.file.open("rb")
    except FileNotFoundError:
        messages.error(request, "File dokumen tidak ditemukan pada penyimpanan lokal.")
        return redirect("application_detail", pk=document.application_id)
    filename = document.file.name.rsplit("/", 1)[-1]
    return FileResponse(file_handle, as_attachment=True, filename=filename)


@role_required("Admin", "Operator")
def application_verify(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if request.method == "POST":
        try:
            verify_application_documents(application, request.user)
            messages.success(request, "Dokumen lengkap. Pengajuan kini terverifikasi dan siap dinilai.")
        except ValidationError as error:
            handle_validation_error(request, error)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Assessor")
def application_assess(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if request.method == "POST":
        form = AssessmentReviewForm(request.POST)
        if form.is_valid():
            try:
                run_assessment(application, request.user, form.cleaned_data["recommendation"], form.cleaned_data["assessor_note"])
                messages.success(request, "Penilaian berhasil dihitung dan disimpan.")
            except ValidationError as error:
                handle_validation_error(request, error)
        else:
            handle_validation_error(request, form.errors)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Surveyor")
def survey_start(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if request.method == "POST":
        try:
            transition_application(application, Application.Status.SURVEY_IN_PROGRESS, request.user, "Survei rumah dimulai")
            messages.success(request, "Survei dimulai. Silakan isi hasil kunjungan.")
        except ValidationError as error:
            handle_validation_error(request, error)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Surveyor")
def survey_submit(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if request.method == "POST":
        form = SurveyForm(request.POST)
        if form.is_valid():
            if application.status != Application.Status.SURVEY_IN_PROGRESS:
                messages.error(request, "Mulai survei terlebih dahulu sebelum mengirim hasil.")
            else:
                try:
                    with transaction.atomic():
                        survey, _ = Survey.objects.update_or_create(
                            application=application,
                            defaults={
                                "surveyor": request.user,
                                **form.cleaned_data,
                                "completed_at": timezone.now(),
                            },
                        )
                        transition_application(application, Application.Status.SURVEY_COMPLETED, request.user, "Survei selesai")
                        log_action(request.user, "survey_completed", survey)
                    messages.success(request, "Hasil survei berhasil disimpan.")
                except ValidationError as error:
                    handle_validation_error(request, error)
        else:
            handle_validation_error(request, form.errors)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Decision Maker")
def decision_submit(request, pk):
    application = get_object_or_404(Application, pk=pk)
    if request.method == "POST":
        form = DecisionForm(request.POST)
        if form.is_valid():
            if application.status != Application.Status.SURVEY_COMPLETED:
                messages.error(request, "Keputusan akhir hanya dapat dibuat setelah survei selesai.")
            else:
                try:
                    with transaction.atomic():
                        decision = Decision.objects.create(
                            application=application,
                            decided_by=request.user,
                            **form.cleaned_data,
                        )
                        new_status = Application.Status.APPROVED if decision.outcome == Decision.Outcome.APPROVED else Application.Status.REJECTED
                        transition_application(application, new_status, request.user, decision.decision_reason)
                        log_action(request.user, "final_decision_created", decision, {"outcome": decision.outcome})
                    messages.success(request, "Keputusan akhir berhasil disimpan.")
                except ValidationError as error:
                    handle_validation_error(request, error)
    return redirect("application_detail", pk=pk)


@role_required("Admin", "Operator", "Decision Maker")
def report_export(request):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="student_assistance_report.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["NIS", "Nama", "Kelas", "Tahun Ajaran", "Status", "Skor", "Rekomendasi Asesor", "Keputusan"])
    queryset = Application.objects.select_related("student").prefetch_related("assessment", "decision")
    for app in queryset.iterator(chunk_size=500):
        assessment = getattr(app, "assessment", None)
        decision = getattr(app, "decision", None)
        writer.writerow([
            app.student.nis, app.student.full_name, app.student.class_name,
            app.academic_year, app.get_status_display(),
            getattr(assessment, "total_score", ""),
            assessment.get_recommendation_display() if assessment else "",
            decision.get_outcome_display() if decision else "",
        ])
    return response

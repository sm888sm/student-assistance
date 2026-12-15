import csv
import random
from pathlib import Path
from decimal import Decimal
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import (
    Application, Assessment, AuditLog, Decision, Document,
    HouseholdProfile, Student, Survey,
)
from core.services import calculate_assessment


class Command(BaseCommand):
    help = "Create synthetic students, applications, documents, assessments and demo users."

    def add_arguments(self, parser):
        parser.add_argument("--students", type=int, default=1200)
        parser.add_argument("--applications", type=int, default=200)

    @transaction.atomic
    def handle(self, *args, **options):
        randomizer = random.Random(20261214)
        role_names = ["Admin", "Operator", "Assessor", "Surveyor", "Decision Maker"]
        groups = {name: Group.objects.get_or_create(name=name)[0] for name in role_names}
        demo_accounts = {
            "admin": ("Admin", "admin-demo-123"),
            "operator": ("Operator", "operator-demo-123"),
            "assessor": ("Assessor", "assessor-demo-123"),
            "surveyor": ("Surveyor", "surveyor-demo-123"),
            "decisionmaker": ("Decision Maker", "decision-demo-123"),
        }
        users = {}
        for username, (role, password) in demo_accounts.items():
            user, created = User.objects.get_or_create(username=username, defaults={"is_staff": False})
            if created:
                user.set_password(password)
                user.save()
            user.groups.add(groups[role])
            users[role] = user

        fixture_path = Path(__file__).resolve().parents[3] / "fixtures" / "sample_households.csv"
        with fixture_path.open(newline="", encoding="utf-8") as fixture_file:
            fixture_rows = list(csv.DictReader(fixture_file))
        fixture_by_nis = {row["nis"]: row for row in fixture_rows}

        first_names = ["Aditya", "Ayu", "Bima", "Citra", "Dewi", "Fajar", "Galih", "Intan", "Joko", "Kartika", "Laras", "Maya", "Nadia", "Putra", "Rizky", "Salsa", "Tegar", "Vina", "Wahyu", "Yuni"]
        last_names = ["Pratama", "Saputra", "Lestari", "Permana", "Putri", "Ramadhan", "Wulandari", "Hidayat", "Kusuma", "Utami"]
        classes = ["7A", "7B", "8A", "8B", "9A", "9B", "10 IPA 1", "10 IPS 1", "11 IPA 1", "11 IPS 1", "12 IPA 1", "12 IPS 1"]
        existing_students = Student.objects.count()
        for index in range(existing_students + 1, options["students"] + 1):
            nis = f"DEMO{index:05d}"
            fixture = fixture_by_nis.get(nis)
            name = fixture["full_name"] if fixture else f"{randomizer.choice(first_names)} {randomizer.choice(last_names)}"
            Student.objects.create(
                nis=nis,
                full_name=name,
                class_name=fixture["class_name"] if fixture else randomizer.choice(classes),
                grade=fixture["grade"] if fixture else randomizer.choice(["7", "8", "9", "10", "11", "12"]),
            )

        status_plan = (
            [Application.Status.DRAFT] * 10
            + [Application.Status.SUBMITTED] * 20
            + [Application.Status.NEEDS_CORRECTION] * 8
            + [Application.Status.VERIFIED] * 20
            + [Application.Status.SURVEY_PENDING] * 35
            + [Application.Status.SURVEY_IN_PROGRESS] * 10
            + [Application.Status.SURVEY_COMPLETED] * 20
            + [Application.Status.APPROVED] * 40
            + [Application.Status.REJECTED] * 27
            + [Application.Status.NOT_RECOMMENDED] * 10
        )
        randomizer.shuffle(status_plan)
        students = list(Student.objects.order_by("nis")[: options["students"]])
        current_apps = Application.objects.filter(academic_year="2026/2027").count()
        target_apps = options["applications"]
        created_apps = 0
        for student in students:
            if created_apps >= max(0, target_apps - current_apps):
                break
            if Application.objects.filter(student=student, academic_year="2026/2027").exists():
                continue
            status = status_plan[(current_apps + created_apps) % len(status_plan)]
            operator = users["Operator"]
            application = Application.objects.create(
                student=student,
                academic_year="2026/2027",
                status=status,
                created_by=operator,
                submitted_at=timezone.now() if status != Application.Status.DRAFT else None,
            )
            fixture = fixture_by_nis.get(student.nis)
            members = int(fixture["household_members"]) if fixture else randomizer.randint(3, 7)
            profile = HouseholdProfile.objects.create(
                application=application,
                monthly_income=Decimal(fixture["monthly_income"]) if fixture else Decimal(randomizer.choice([1200000, 1800000, 2400000, 3000000, 4200000, 5500000])),
                household_members=members,
                dependents=int(fixture["dependents"]) if fixture else randomizer.randint(0, members),
                income_source=fixture["income_source"] if fixture else randomizer.choice(HouseholdProfile.IncomeSource.values),
                housing_condition=fixture["housing_condition"] if fixture else randomizer.choice(HouseholdProfile.HousingCondition.values),
                notes="Data keluarga sintetis untuk demonstrasi.",
            )
            document_status = Document.VerificationStatus.PENDING
            if status in {
                Application.Status.VERIFIED, Application.Status.SURVEY_PENDING,
                Application.Status.SURVEY_IN_PROGRESS, Application.Status.SURVEY_COMPLETED,
                Application.Status.APPROVED, Application.Status.REJECTED,
                Application.Status.NOT_RECOMMENDED,
            }:
                document_status = Document.VerificationStatus.VERIFIED
            elif status == Application.Status.NEEDS_CORRECTION:
                document_status = Document.VerificationStatus.REJECTED
            Document.objects.create(
                application=application,
                document_type=Document.DocumentType.SKTM,
                simulated_reference=f"DEMO-SKTM-{application.pk:05d}",
                verification_status=document_status,
                verification_note="Dokumen sintetis; tidak ada verifikasi eksternal.",
                uploaded_by=operator,
                verified_by=operator if document_status != Document.VerificationStatus.PENDING else None,
                verified_at=timezone.now() if document_status != Document.VerificationStatus.PENDING else None,
            )
            if randomizer.random() < 0.65:
                Document.objects.create(
                    application=application,
                    document_type=Document.DocumentType.FAMILY_CARD,
                    simulated_reference=f"DEMO-KK-{application.pk:05d}",
                    verification_status=document_status,
                    verification_note="Dokumen sintetis.",
                    uploaded_by=operator,
                    verified_by=operator if document_status != Document.VerificationStatus.PENDING else None,
                    verified_at=timezone.now() if document_status != Document.VerificationStatus.PENDING else None,
                )

            if status in {
                Application.Status.SURVEY_PENDING, Application.Status.SURVEY_IN_PROGRESS,
                Application.Status.SURVEY_COMPLETED, Application.Status.APPROVED,
                Application.Status.REJECTED, Application.Status.NOT_RECOMMENDED,
            }:
                result = calculate_assessment(profile)
                recommendation = Assessment.Recommendation.NOT_RECOMMENDED if status == Application.Status.NOT_RECOMMENDED else Assessment.Recommendation.RECOMMENDED
                Assessment.objects.create(
                    application=application,
                    assessor=users["Assessor"],
                    total_score=result["total_score"],
                    scoring_version=result["version"],
                    score_breakdown={"criteria": result["breakdown"], "income_per_capita": result["income_per_capita"]},
                    recommendation=recommendation,
                    assessor_note="Penilaian sintetis untuk keperluan demo.",
                )
            if status in {Application.Status.SURVEY_COMPLETED, Application.Status.APPROVED, Application.Status.REJECTED}:
                Survey.objects.create(
                    application=application,
                    surveyor=users["Surveyor"],
                    housing_observation=profile.housing_condition,
                    income_observation=profile.income_source,
                    recommendation=Survey.Recommendation.SUPPORTIVE if status != Application.Status.REJECTED else Survey.Recommendation.NOT_SUPPORTIVE,
                    survey_notes="Hasil survei sintetis untuk demonstrasi. Tidak menggambarkan rumah atau keluarga nyata.",
                )
            if status in {Application.Status.APPROVED, Application.Status.REJECTED}:
                outcome = Decision.Outcome.APPROVED if status == Application.Status.APPROVED else Decision.Outcome.REJECTED
                Decision.objects.create(
                    application=application,
                    decided_by=users["Decision Maker"],
                    outcome=outcome,
                    decision_reason="Keputusan sintetis untuk demonstrasi aplikasi.",
                )
            AuditLog.objects.create(
                actor=operator,
                action="demo_application_seeded",
                target_type="Application",
                target_id=application.pk,
                details={"status": status, "source": "seed_demo_data"},
            )
            created_apps += 1

        self.stdout.write(self.style.SUCCESS(
            f"Seed selesai. Siswa: {Student.objects.count()}, pengajuan tahun 2026/2027: {Application.objects.filter(academic_year='2026/2027').count()}."
        ))
        self.stdout.write("Akun demo: admin, operator, assessor, surveyor, decisionmaker. Password masing-masing tercantum di README.")

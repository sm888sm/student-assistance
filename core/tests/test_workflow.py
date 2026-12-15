from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase

from core.models import Application, Document, HouseholdProfile, Student, Assessment
from core.services import calculate_assessment, transition_application, verify_application_documents, run_assessment


class ScoringTests(TestCase):
    def setUp(self):
        self.student = Student.objects.create(nis="T001", full_name="Siswa Test", class_name="8A")
        self.user = User.objects.create_user(username="operator", password="test-pass")
        self.application = Application.objects.create(student=self.student, academic_year="2026/2027", created_by=self.user)
        self.profile = HouseholdProfile.objects.create(
            application=self.application,
            monthly_income=Decimal("2000000"),
            household_members=4,
            dependents=3,
            income_source=HouseholdProfile.IncomeSource.UNSTABLE,
            housing_condition=HouseholdProfile.HousingCondition.POOR,
        )

    def test_weighted_score_is_between_zero_and_one_hundred(self):
        result = calculate_assessment(self.profile)
        self.assertEqual(result["total_score"], Decimal("96.00"))
        self.assertGreaterEqual(result["total_score"], Decimal("0"))
        self.assertLessEqual(result["total_score"], Decimal("100"))
        self.assertEqual(result["breakdown"]["income_per_capita"]["score"], 100)

    def test_invalid_household_size_rejected(self):
        self.profile.household_members = 0
        with self.assertRaises(ValidationError):
            calculate_assessment(self.profile)

    def test_dependents_cannot_exceed_household_members(self):
        self.profile.dependents = 5
        with self.assertRaises(ValidationError):
            calculate_assessment(self.profile)


class WorkflowTests(TestCase):
    def setUp(self):
        self.operator = User.objects.create_user(username="operator", password="test-pass")
        self.assessor = User.objects.create_user(username="assessor", password="test-pass")
        self.student = Student.objects.create(nis="T002", full_name="Siswa Workflow", class_name="9A")
        self.application = Application.objects.create(student=self.student, academic_year="2026/2027", created_by=self.operator)
        HouseholdProfile.objects.create(
            application=self.application, monthly_income=1500000, household_members=3,
            dependents=2, income_source="unstable", housing_condition="basic",
        )

    def test_cannot_skip_workflow_steps(self):
        with self.assertRaises(ValidationError):
            transition_application(self.application, Application.Status.APPROVED, self.operator)

    def test_sktm_must_be_verified_before_application_verification(self):
        transition_application(self.application, Application.Status.SUBMITTED, self.operator)
        Document.objects.create(
            application=self.application, document_type=Document.DocumentType.SKTM,
            simulated_reference="DEMO-001", uploaded_by=self.operator,
        )
        with self.assertRaises(ValidationError):
            verify_application_documents(self.application, self.operator)

    def test_assessment_only_after_document_verification(self):
        with self.assertRaises(ValidationError):
            run_assessment(self.application, self.assessor, Assessment.Recommendation.RECOMMENDED)

    def test_verified_application_can_be_assessed_and_recommended_for_survey(self):
        transition_application(self.application, Application.Status.SUBMITTED, self.operator)
        Document.objects.create(
            application=self.application,
            document_type=Document.DocumentType.SKTM,
            simulated_reference="DEMO-VERIFIED-002",
            verification_status=Document.VerificationStatus.VERIFIED,
            uploaded_by=self.operator,
            verified_by=self.operator,
        )
        verify_application_documents(self.application, self.operator)
        assessment = run_assessment(
            self.application,
            self.assessor,
            Assessment.Recommendation.RECOMMENDED,
            "Layak dilanjutkan ke survei untuk demo.",
        )
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SURVEY_PENDING)
        self.assertEqual(assessment.application_id, self.application.pk)
        self.assertGreaterEqual(assessment.total_score, Decimal("0"))

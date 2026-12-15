from django.contrib import admin
from .models import Application, Assessment, AuditLog, Decision, Document, HouseholdProfile, Student, Survey


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("nis", "full_name", "class_name", "grade", "is_active")
    search_fields = ("nis", "full_name", "class_name")
    list_filter = ("is_active", "grade")


class HouseholdProfileInline(admin.StackedInline):
    model = HouseholdProfile
    extra = 0


class DocumentInline(admin.TabularInline):
    model = Document
    extra = 0


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("student", "academic_year", "status", "created_at")
    list_filter = ("status", "academic_year")
    search_fields = ("student__nis", "student__full_name")
    inlines = (HouseholdProfileInline, DocumentInline)


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("application", "total_score", "recommendation", "assessor", "assessed_at")


@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    list_display = ("application", "survey_date", "recommendation", "surveyor")


@admin.register(Decision)
class DecisionAdmin(admin.ModelAdmin):
    list_display = ("application", "outcome", "decided_by", "decided_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("actor", "action", "target_type", "target_id", "created_at")
    readonly_fields = ("actor", "action", "target_type", "target_id", "details", "created_at")

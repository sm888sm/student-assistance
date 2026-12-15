import re
from django import forms
from django.core.exceptions import ValidationError
from .models import (
    Application, Assessment, Decision, Document, HouseholdProfile,
    Student, Survey,
)

INPUT_CLASS = "form-control"


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} {INPUT_CLASS}".strip()
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs.setdefault("rows", 3)


class StudentForm(StyledModelForm):
    class Meta:
        model = Student
        fields = ["nis", "full_name", "class_name", "grade", "is_active"]
        widgets = {"is_active": forms.CheckboxInput(attrs={"class": "form-check-input"})}


class ApplicationCreateForm(StyledModelForm):
    monthly_income = forms.DecimalField(min_value=0, max_digits=14, decimal_places=0, label="Pendapatan keluarga per bulan (Rp)")
    household_members = forms.IntegerField(min_value=1, label="Jumlah anggota keluarga")
    dependents = forms.IntegerField(min_value=0, label="Jumlah tanggungan")
    income_source = forms.ChoiceField(choices=HouseholdProfile.IncomeSource.choices, label="Sumber penghasilan")
    housing_condition = forms.ChoiceField(choices=HouseholdProfile.HousingCondition.choices, label="Kondisi tempat tinggal")
    household_notes = forms.CharField(required=False, widget=forms.Textarea, label="Catatan kondisi keluarga")

    class Meta:
        model = Application
        fields = ["student", "academic_year"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student"].queryset = Student.objects.filter(is_active=True)

    def clean_academic_year(self):
        value = self.cleaned_data["academic_year"].strip()
        match = re.fullmatch(r"(\d{4})/(\d{4})", value)
        if not match or int(match.group(2)) != int(match.group(1)) + 1:
            raise forms.ValidationError("Gunakan format tahun ajaran berurutan, misalnya 2026/2027.")
        return value

    def clean(self):
        cleaned = super().clean()
        members = cleaned.get("household_members")
        dependents = cleaned.get("dependents")
        if members is not None and dependents is not None and dependents > members:
            self.add_error("dependents", "Jumlah tanggungan tidak boleh melebihi jumlah anggota keluarga.")
        return cleaned


class DocumentForm(StyledModelForm):
    class Meta:
        model = Document
        fields = ["document_type", "file", "simulated_reference"]
        widgets = {"simulated_reference": forms.TextInput(attrs={"placeholder": "Contoh: DEMO-SKTM-0001"})}

    def clean(self):
        cleaned = super().clean()
        uploaded = cleaned.get("file")
        reference = cleaned.get("simulated_reference", "").strip()
        if not uploaded and not reference:
            raise ValidationError("Unggah file atau isi referensi dokumen simulasi.")
        if uploaded:
            ext = uploaded.name.rsplit(".", 1)[-1].lower() if "." in uploaded.name else ""
            if ext not in {"pdf", "jpg", "jpeg", "png"}:
                self.add_error("file", "Format yang diizinkan: PDF, JPG, JPEG, PNG.")
            if uploaded.size > 5 * 1024 * 1024:
                self.add_error("file", "Ukuran file maksimum 5 MB.")
        return cleaned


class AssessmentReviewForm(StyledModelForm):
    class Meta:
        model = Assessment
        fields = ["recommendation", "assessor_note"]
        widgets = {"assessor_note": forms.Textarea(attrs={"rows": 4})}


class SurveyForm(StyledModelForm):
    class Meta:
        model = Survey
        fields = ["survey_date", "housing_observation", "income_observation", "recommendation", "survey_notes"]
        widgets = {
            "survey_date": forms.DateInput(attrs={"type": "date"}),
            "survey_notes": forms.Textarea(attrs={"rows": 5}),
        }


class DecisionForm(StyledModelForm):
    class Meta:
        model = Decision
        fields = ["outcome", "decision_reason"]
        widgets = {"decision_reason": forms.Textarea(attrs={"rows": 4})}

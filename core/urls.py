from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("students/", views.student_list, name="student_list"),
    path("students/create/", views.student_create, name="student_create"),
    path("applications/", views.application_list, name="application_list"),
    path("applications/create/", views.application_create, name="application_create"),
    path("applications/<int:pk>/", views.application_detail, name="application_detail"),
    path("applications/<int:pk>/edit/", views.application_edit, name="application_edit"),
    path("applications/<int:pk>/submit/", views.application_submit, name="application_submit"),
    path("applications/<int:pk>/documents/upload/", views.document_upload, name="document_upload"),
    path("documents/<int:pk>/<str:decision>/", views.document_verify, name="document_verify"),
    path("documents/<int:pk>/download/", views.document_download, name="document_download"),
    path("applications/<int:pk>/verify/", views.application_verify, name="application_verify"),
    path("applications/<int:pk>/assess/", views.application_assess, name="application_assess"),
    path("applications/<int:pk>/survey/start/", views.survey_start, name="survey_start"),
    path("applications/<int:pk>/survey/submit/", views.survey_submit, name="survey_submit"),
    path("applications/<int:pk>/decision/", views.decision_submit, name="decision_submit"),
    path("reports/export.csv", views.report_export, name="report_export"),
]

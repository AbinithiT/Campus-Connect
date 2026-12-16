from django.urls import path

from campus_modules.views import (
    AdministrationOverviewView,
    AnonymousFeedbackOverviewView,
    CampusNavigationOverviewView,
    IncidentReportingOverviewView,
    LostAndFoundOverviewView,
)

urlpatterns = [
    path("administration/", AdministrationOverviewView.as_view(), name="module-administration"),
    path("lost-and-found/", LostAndFoundOverviewView.as_view(), name="module-lost-and-found"),
    path("incidents/", IncidentReportingOverviewView.as_view(), name="module-incidents"),
    path("navigation/", CampusNavigationOverviewView.as_view(), name="module-navigation"),
    path("feedback/", AnonymousFeedbackOverviewView.as_view(), name="module-feedback"),
]

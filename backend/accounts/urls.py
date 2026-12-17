from django.urls import path

from accounts.views import (
    AccountActivateView,
    AdminPortalLoginView,
    CSRFTokenView,
    CampusLoginView,
    CampusSignupView,
    CanteenPortalLoginView,
    CurrentUserView,
    LogoutView,
    StaffPortalLoginView,
    StaffSelfRegisterView,
    StudentPortalLoginView,
)

urlpatterns = [
    path("csrf/", CSRFTokenView.as_view(), name="auth-csrf"),
    path("signup/", CampusSignupView.as_view(), name="auth-signup"),
    path("staff-register/", StaffSelfRegisterView.as_view(), name="auth-staff-register"),
    path("activate/", AccountActivateView.as_view(), name="auth-activate"),
    path("login/", CampusLoginView.as_view(), name="auth-login"),
    path("student-login/", StudentPortalLoginView.as_view(), name="auth-student-login"),
    path("staff-login/", StaffPortalLoginView.as_view(), name="auth-staff-login"),
    path("canteen-login/", CanteenPortalLoginView.as_view(), name="auth-canteen-login"),
    path("admin-login/", AdminPortalLoginView.as_view(), name="auth-admin-login"),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path("me/", CurrentUserView.as_view(), name="auth-me"),
]

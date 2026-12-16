"""Root URL configuration for CampusConnect."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path


def _admin_has_permission(request):
    user = request.user
    if not user or not user.is_active or not user.is_staff:
        return False
    # Strict RBAC: Canteen and Mini-Canteen operators must never access Django admin.
    if getattr(user, "is_any_canteen_operator", False):
        return False
    return True


admin.site.has_permission = _admin_has_permission


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/rbac/", include("rbac.urls")),
    path("api/canteen/", include("canteen.urls")),
    path("api/lost-found/", include("lost_found.urls")),
    path("api/routes/", include("routes.urls")),
    path("api/modules/", include("campus_modules.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

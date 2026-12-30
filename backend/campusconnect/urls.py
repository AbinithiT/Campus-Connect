"""Root URL configuration for CampusConnect."""

from pathlib import Path

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path, re_path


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

def _serve_frontend(request, resource_path=""):
    dist_dir = Path(settings.FRONTEND_DIST_DIR).resolve()
    if not dist_dir.is_dir():
        raise Http404("Frontend build not found.")

    if resource_path:
        candidate = (dist_dir / resource_path).resolve()
        if str(candidate).startswith(str(dist_dir)) and candidate.is_file():
            return FileResponse(candidate.open("rb"))

    index_file = dist_dir / "index.html"
    if index_file.is_file():
        return FileResponse(index_file.open("rb"), content_type="text/html")
    raise Http404("Frontend index.html not found.")


if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

if Path(settings.FRONTEND_DIST_DIR).is_dir():
    urlpatterns += [
        re_path(r"^(?!admin/|api/|static/|media/)(?P<resource_path>.*)$", _serve_frontend),
    ]

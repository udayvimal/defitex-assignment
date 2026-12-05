from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core import views as core_views
from recruiting import views as recruiting_views

router = DefaultRouter()
router.register("jobs", recruiting_views.JobViewSet, basename="job")
router.register("candidates", recruiting_views.CandidateViewSet, basename="candidate")
router.register("imports", recruiting_views.ImportViewSet, basename="import")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", core_views.health),
    path("api/health/", core_views.health),
    path("api/auth/login/", core_views.login),
    path("api/auth/me/", core_views.me),
    path("api/auth/demo-users/", core_views.demo_users),
    path("api/", include(router.urls)),
]

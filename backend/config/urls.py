from django.contrib import admin
from django.urls import include, path, re_path
from rest_framework.routers import DefaultRouter

from actions import views as action_views
from agent import views as agent_views
from core import views as core_views
from policies import views as policy_views
from recruiting import views as recruiting_views

router = DefaultRouter()
router.register("jobs", recruiting_views.JobViewSet, basename="job")
router.register("candidates", recruiting_views.CandidateViewSet, basename="candidate")
router.register("imports", recruiting_views.ImportViewSet, basename="import")
router.register("policies", policy_views.PolicyViewSet, basename="policy")
router.register("actions", action_views.PendingActionViewSet, basename="action")
router.register("audit", action_views.AuditLogViewSet, basename="audit")

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health", core_views.health),
    path("api/health/", core_views.health),
    path("api/auth/login/", core_views.login),
    path("api/auth/me/", core_views.me),
    path("api/auth/demo-users/", core_views.demo_users),
    path("api/agent/chat/", agent_views.chat),
    path("api/agent/chat/stream/", agent_views.chat_stream),
    path("api/", include(router.urls)),
    re_path(r"^(?!api/|admin/|static/).*$", core_views.spa),
]

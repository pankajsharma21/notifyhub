from django.urls import path

from .views import (
    AdminNotificationLogsView,
    AdminRunInactivityCheckView,
    AdminTemplateSyncView,
    AdminTemplateTestSendView,
    AdminTemplateToggleView,
    AdminTemplateUpsertView,
    AdminTriggerDetailView,
    AdminTriggerListCreateView,
    UserNotificationLogsView,
    UserPushSubscriptionView,
)

urlpatterns = [
    path("admin/triggers/", AdminTriggerListCreateView.as_view(), name="admin-triggers"),
    path("admin/triggers/run-inactivity/", AdminRunInactivityCheckView.as_view(), name="admin-run-inactivity"),
    path("admin/triggers/<int:pk>/", AdminTriggerDetailView.as_view(), name="admin-trigger-detail"),
    path("admin/templates/", AdminTemplateUpsertView.as_view(), name="admin-template-upsert"),
    path("admin/templates/<int:pk>/toggle/", AdminTemplateToggleView.as_view(), name="admin-template-toggle"),
    path("admin/templates/<int:pk>/sync/", AdminTemplateSyncView.as_view(), name="admin-template-sync"),
    path("admin/templates/<int:pk>/test/", AdminTemplateTestSendView.as_view(), name="admin-template-test"),
    path("admin/logs/", AdminNotificationLogsView.as_view(), name="admin-logs"),
    path("push-subscriptions/", UserPushSubscriptionView.as_view(), name="push-subscriptions"),
    path("my-notifications/", UserNotificationLogsView.as_view(), name="my-notifications"),
]

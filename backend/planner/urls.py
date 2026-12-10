from django.urls import path

from . import views

app_name = "planner"

urlpatterns = [
    path("", views.home, name="home"),
    path("planner/", views.upcoming, name="upcoming"),
    path("app/", views.home, name="app_home"),
    path("app/import/", views.import_page, name="import"),
    path("app/edit/", views.edit_page, name="edit"),
    path("app/view/", views.view_page, name="view"),
    path("account/", views.account, name="account"),
    path("account/canvas/", views.canvas_settings, name="canvas_settings"),
    path("account/canvas/sync/", views.canvas_sync, name="canvas_sync"),
    path("signup/", views.signup, name="signup"),
    path("api/assignments/", views.assignments_api, name="assignments_api"),
    path("api/assignments/<int:assignment_id>/", views.assignment_detail_api, name="assignment_detail_api"),
    path("api/events/", views.events_api, name="events_api"),
    path("api/syllabi/", views.syllabi_api, name="syllabi_api"),
    path("api/documents/", views.documents_api, name="documents_api"),
    path("api/documents/<int:document_id>/reread/", views.reread_document_api, name="reread_document_api"),
    path("api/documents/<int:document_id>/preview/", views.document_preview, name="document_preview"),
    path("documents/<int:document_id>/preview/", views.document_preview, name="document_preview"),
    path("documents/<int:document_id>/download/", views.document_download, name="document_download"),
    path("settings/calendar/", views.calendar_settings, name="calendar_settings"),
    path("settings/calendar/reset/", views.reset_calendar_link, name="reset_calendar_link"),
    path("calendar/<str:token>.ics", views.calendar_feed, name="calendar_feed"),
]

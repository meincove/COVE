from django.urls import path
from .views import sync_user, MediaUploadView
from tools.views_color import suggest_color_name

urlpatterns = [
    path("sync-user/", sync_user, name="sync_user"),
    path("media/upload/", MediaUploadView.as_view(), name="media_upload"),
    path("tools/color-name/", suggest_color_name, name="suggest_color_name"),
]

# backend/ai_profiles/urls.py
from django.urls import path
from utils.clerk import owner_only
from . import views

urlpatterns = [
    path("profile.get", owner_only(views.ai_profile_get), name="ai_profile_get"),
    path("profile.update", owner_only(views.ai_profile_update), name="ai_profile_update"),
    path("history/", owner_only(views.conversation_history_get), name="ai_conversation_history"),
    path("history/log/", owner_only(views.conversation_event_log), name="ai_conversation_event_log"),
    # Phase 1: Context Management - Fact storage
    path("session/facts/", owner_only(views.update_session_facts), name="update_session_facts"),
    path("session/facts/get/", owner_only(views.get_session_facts), name="get_session_facts"),
]

from django.urls import path
from . import views

urlpatterns = [
    path("", views.submit_ticket, name="submit_ticket"),
    path("success/<int:ticket_id>/", views.ticket_success, name="ticket_success"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("ticket/<int:ticket_id>/", views.ticket_detail, name="ticket_detail"),
    path("evaluation/", views.evaluation, name="evaluation"),
]

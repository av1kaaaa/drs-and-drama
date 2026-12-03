from django.urls import path

from . import views

app_name = "f1"

urlpatterns = [
    path("", views.home, name="home"),
    path("races/", views.races, name="races"),
    path("races/<int:race_id>/", views.race_detail, name="race_detail"),
    path("drivers/", views.drivers, name="drivers"),
    path("drivers/<int:driver_id>/", views.driver_detail, name="driver_detail"),
    path("teams/", views.teams, name="teams"),
    path("teams/<int:constructor_id>/", views.team_detail, name="team_detail"),
    path("circuits/", views.circuits, name="circuits"),
    path("circuits/<int:circuit_id>/", views.circuit_detail, name="circuit_detail"),
    path("compare/", views.compare, name="compare"),
    path("records/", views.records, name="records"),
    path("drama/", views.drama, name="drama"),
    path("learn/", views.learn, name="learn"),
]

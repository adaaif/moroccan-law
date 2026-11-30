from django.urls import path

from apps.notes import views

# Every address under /notes/<slug> reaches the view, which says noindex on each answer, a 404 included; the slug and
# the path are checked there (services/pages.py).
urlpatterns = [
    path('<str:slug>', views.note),
    path('<str:slug>/', views.note),
    path('<str:slug>/<path:name>', views.note),
]

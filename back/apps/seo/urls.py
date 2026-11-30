from django.urls import path

from apps.seo import views

urlpatterns = [
    path('robots.txt', views.robots),
    path('sitemap.xml', views.sitemap_index),
    path('sitemaps/<str:name>', views.sitemap),
    path('indexnow.txt', views.indexnow_key),
    path('.well-known/security.txt', views.security_txt),
    # The phone app «الإرث المغربي»: what it reads once a day, and the two files that let it open the calculator's links.
    path('app/irth.json', views.phone_update),
    path('.well-known/assetlinks.json', views.asset_links),
    path('.well-known/apple-app-site-association', views.site_association),
    # Its update check, which only the Play builds make (expo-updates; services/app_updates.py). The files themselves are
    # nginx's, at /app/updates/.
    path('api/app/updates/manifest', views.app_update_manifest),
]

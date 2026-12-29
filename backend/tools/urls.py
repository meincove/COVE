# backend/tools/urls.py
from django.urls import path
from .views import health, ping
from utils.clerk import owner_only
from . import catalog_views, cart_views

urlpatterns = [
    path("health", health),                 # GET
    path("ping", ping),                     # POST (sanity check)
    path("catalog.search",  catalog_views.catalog_search,  name="catalog_search"),   # POST
    path("catalog.details", catalog_views.catalog_details, name="catalog_details"),  # GET
    path("cart.get",        owner_only(cart_views.cart_get),           name="cart_get"),         # GET
    path("cart.add",        owner_only(cart_views.cart_add),           name="cart_add"),         # POST
    path("cart.update",     owner_only(cart_views.cart_update),        name="cart_update"),      # POST
    path("cart.clear",      owner_only(cart_views.cart_clear),         name="cart_clear"),       # POST - Week 4
]
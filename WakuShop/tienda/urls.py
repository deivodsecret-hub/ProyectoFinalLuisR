from django.urls import path
from django.http import JsonResponse
from django.db import connection
from catalogo import mongo
from carrito import redis_client
from . import api

def health(request):
    est = {}
    try: mongo.db.command("ping"); est["mongo"] = "ok"
    except Exception: est["mongo"] = "error"
    try: redis_client.r.ping(); est["redis"] = "ok"
    except Exception: est["redis"] = "error"
    try: connection.ensure_connection(); est["postgres"] = "ok"
    except Exception: est["postgres"] = "error"
    return JsonResponse(est, status=200 if all(v == "ok" for v in est.values()) else 503)

urlpatterns = [
    path("health", health),
    path("", api.index),
    path("api/productos", api.productos),
    path("api/carrito", api.carrito),
    path("api/ordenes", api.ordenes),
    path("api/usuario", api.usuario),
    path("api/resenas", api.resenas),
    path("api/comprar", api.comprar),
]

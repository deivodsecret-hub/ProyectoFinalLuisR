import json

def carrito(request):
    """Pone {{ cart_count }} en todas las plantillas (0 si Redis falla)."""
    try:
        from .views import ckey
        from .redis_client import r
        return {"cart_count": sum(json.loads(v)["cantidad"] for v in r.hvals(ckey(request)))}
    except Exception:
        return {"cart_count": 0}

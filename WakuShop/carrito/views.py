import json, uuid
from datetime import datetime, timezone
from decimal import Decimal
from django.shortcuts import render, redirect
from catalogo.views import obtener_producto
from .redis_client import r

TTL = 604800  # 7 días, igual que el seed de Redis

def uid(request):
    if "usuario" not in request.session:
        request.session["usuario"] = "usr_" + uuid.uuid4().hex[:6]
    return request.session["usuario"]

def ckey(request): return f"carrito:{uid(request)}"

def leer(request):
    """Devuelve (filas, subtotal) desde carrito:{usuario}. Cada campo del hash es un producto_id."""
    filas = []
    for pid, v in r.hgetall(ckey(request)).items():
        it = json.loads(v)
        it["pid"] = pid; it["sub"] = Decimal(str(it["precio_unitario"])) * it["cantidad"]
        filas.append(it)
    return filas, sum((f["sub"] for f in filas), Decimal("0"))

def usuario(request):
    u = request.POST.get("usuario", "").strip()[:50]
    if u: request.session["usuario"] = u
    return redirect(request.POST.get("next") or "/")

def ver(request):
    try: filas, total = leer(request)
    except Exception:
        return render(request, "error.html", {"msg": "El carrito no está disponible por ahora. Intenta de nuevo."}, status=503)
    return render(request, "carrito.html", {"filas": filas, "total": total})

def _op(request, fn):
    try:
        k = ckey(request); fn(k)
        r.expire(k, TTL)
        r.hset(k + ":meta", mapping={"moneda": "MXN", "estado": "ACTIVO", "actualizado_en": datetime.now(timezone.utc).isoformat()})
        r.expire(k + ":meta", TTL)
    except Exception:
        return render(request, "error.html", {"msg": "No pudimos actualizar el carrito. Intenta de nuevo."}, status=503)
    return redirect("carrito")

def agregar(request):
    def f(k):
        pid, n = request.POST["pid"], max(1, int(request.POST.get("cantidad", 1)))
        actual = r.hget(k, pid)
        if actual:
            it = json.loads(actual); it["cantidad"] += n
        else:
            p = obtener_producto(pid)
            it = {"sku": p["sku"], "nombre": p["nombre"], "precio_unitario": p["precio"], "cantidad": n}
        r.hset(k, pid, json.dumps(it))
    return _op(request, f)

def cambiar(request):
    def f(k):
        pid, q = request.POST["pid"], int(request.POST["cantidad"])
        it = json.loads(r.hget(k, pid) or "null")
        if not it: return
        if q > 0: it["cantidad"] = q; r.hset(k, pid, json.dumps(it))
        else: r.hdel(k, pid)
    return _op(request, f)

def quitar(request): return _op(request, lambda k: r.hdel(k, request.POST["pid"]))

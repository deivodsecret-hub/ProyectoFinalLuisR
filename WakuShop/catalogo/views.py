import json
from datetime import datetime, timezone
from django.conf import settings
from django.shortcuts import render, redirect
from pymongo.errors import PyMongoError
from carrito.redis_client import r
from ordenes.models import Inventario
from .mongo import db, limpio

TTL = 300

def error(request, msg, status=503):
    return render(request, "error.html", {"msg": msg}, status=status)

def estado(p, stock):
    if stock is not None and stock <= 0: return "agotado"
    return "preventa" if "preventa" in p.get("etiquetas", []) else ""

def lista(request):
    slug = request.GET.get("categoria", ""); q = request.GET.get("q", "")
    pmin, pmax = request.GET.get("precio_min", ""), request.GET.get("precio_max", "")
    f = {"activo": True}
    try:
        cats = list(db.categorias.find({"activa": True}))
        if slug:
            c = db.categorias.find_one({"slug": slug})
            f["categoria_id"] = c["_id"] if c else "-"
        if q:
            if settings.MODO_LOCAL: f["nombre"] = {"$regex": q, "$options": "i"}
            else: f["$text"] = {"$search": q}
        rango = {}
        if pmin: rango["$gte"] = float(pmin)
        if pmax: rango["$lte"] = float(pmax)
        if rango: f["precio"] = rango
        prods = [limpio(p) for p in db.productos.find(f).sort("precio", 1)]
    except PyMongoError:
        return error(request, "El catálogo no está disponible. Intenta de nuevo en un momento.")
    try:
        st = dict(Inventario.objects.filter(pk__in=[p["id"] for p in prods]).values_list("producto_id", "stock_disponible"))
    except Exception:
        st = {}
    for p in prods: p["estado"] = estado(p, st.get(p["id"]))
    return render(request, "lista.html", {"prods": prods, "cats": cats, "cat": slug, "q": q, "pmin": pmin, "pmax": pmax})

def obtener_producto(pid):
    """Cache-aside: Redis primero; si no está, Mongo y se guarda con TTL."""
    key = f"cache:producto:{pid}"
    try:
        hit = r.get(key)
        if hit: return json.loads(hit)
    except Exception:
        pass  # Redis caído: seguimos con Mongo
    p = limpio(db.productos.find_one({"_id": pid}))
    if p:
        try: r.setex(key, TTL, json.dumps(p))
        except Exception: pass
    return p

def invalidar(pid):
    """Llamar cuando un producto se actualice."""
    try: r.delete(f"cache:producto:{pid}")
    except Exception: pass

def detalle(request, pid):
    try:
        if request.method == "POST":
            db.resenas.insert_one({"producto_id": pid, "autor": request.POST["autor"][:40],
                "calificacion": int(request.POST["calificacion"]),
                "comentario": request.POST["comentario"][:500], "creado_en": datetime.now(timezone.utc)})
            return redirect("detalle", pid=pid)
        p = obtener_producto(pid)
        resenas = list(db.resenas.find({"producto_id": pid}, {"_id": 0}).sort("creado_en", -1))
        c = db.categorias.find_one({"_id": p["categoria_id"]}) if p else None
    except PyMongoError:
        return error(request, "No pudimos cargar el producto. Intenta de nuevo.")
    if not p: return error(request, "Producto no encontrado.", 404)
    inv = Inventario.objects.filter(pk=pid).first()
    stock = inv.stock_disponible if inv else 0
    p["estado"] = estado(p, stock)
    p["categoria"] = c["nombre"] if c else ""; p["categoria_slug"] = c["slug"] if c else ""
    return render(request, "detalle.html", {"p": p, "resenas": resenas, "stock": stock})

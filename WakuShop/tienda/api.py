"""API JSON de WakuShop. Cada dato vive en su base:
catálogo y reseñas -> MongoDB | carrito y caché -> Redis | órdenes e inventario -> PostgreSQL."""
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.db import transaction, DatabaseError
from django.http import JsonResponse, HttpResponse
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from catalogo.mongo import db
from carrito.redis_client import r
from carrito.views import uid, ckey, TTL
from datetime import datetime, timezone as tz
from ordenes.models import Inventario, Orden, OrdenItem, Movimiento

CACHE_KEY, CACHE_TTL = "cache:catalogo", 300
ESTADOS = {"PENDIENTE": ("PENDIENTE", "y"), "CONFIRMADA": ("CONFIRMADA", ""), "PAGADA": ("PAGADA", ""),
           "ENVIADA": ("ENVIADA", "y"), "CANCELADA": ("CANCELADA", "r")}

class SinStock(Exception): pass

def js(o): return json.dumps(o, ensure_ascii=True).replace("</", "<\\/")

def catalogo_mongo(nocache=False):
    """Cache-aside: Redis primero (TTL 5 min); si no hay, Mongo y se guarda."""
    if not nocache:
        try:
            hit = r.get(CACHE_KEY)
            if hit: return json.loads(hit), "HIT"
        except Exception: pass
    cats = {c["_id"]: c["nombre"] for c in db.categorias.find()}
    docs = [{"id": str(d["_id"]), "sku": d["sku"], "e": d.get("emoji", "🛍️"), "nom": d["nombre"], "p": d["precio"],
             "cat": cats.get(d["categoria_id"], ""), "marca": d.get("marca", ""), "desc": d.get("descripcion", ""),
             "attrs": d.get("atributos", {}), "ventas": d.get("ventas", 0), "cal": d.get("cal", 0),
             "nov": "nuevo" in d.get("etiquetas", []), "pre": "preventa" in d.get("etiquetas", [])}
            for d in db.productos.find({"activo": True})]
    try: r.setex(CACHE_KEY, CACHE_TTL, json.dumps(docs))
    except Exception: pass
    return docs, "MISS"

def armar_catalogo(nocache=False):
    docs, cache = catalogo_mongo(nocache)
    stock = dict(Inventario.objects.values_list("producto_id", "stock_disponible"))  # PostgreSQL, siempre fresco
    revs = defaultdict(list)
    for rv in db.resenas.find().sort("creado_en", -1):
        revs[rv["producto_id"]].append({"a": rv["autor"], "c": rv["calificacion"], "t": rv["comentario"]})
    for d in docs:
        d["stock"] = stock.get(d["id"], 0); d["revs"] = revs.get(d["id"], [])
        if d["revs"]: d["cal"] = round(sum(x["c"] for x in d["revs"]) / len(d["revs"]), 1)
        d["est"] = "ago" if d["stock"] <= 0 else ("pre" if d.pop("pre") else "")
        d.pop("pre", None)
    return docs, cache

def leer_carrito(request, skus):
    out = []
    for v in r.hgetall(ckey(request)).values():
        it = json.loads(v)
        if it["sku"] in skus: out.append({"sku": it["sku"], "qty": it["cantidad"]})
    return out

def guardar_carrito(request, items):
    k = ckey(request)
    docs = {d["sku"]: d for d in db.productos.find({"sku": {"$in": [i["sku"] for i in items]}})}
    p = r.pipeline(); p.delete(k)
    for i in items:
        d, q = docs.get(i["sku"]), int(i["qty"])
        if d and q > 0:
            p.hset(k, str(d["_id"]), json.dumps({"sku": d["sku"], "nombre": d["nombre"], "precio_unitario": d["precio"], "cantidad": q}))
    p.expire(k, TTL)
    p.hset(k + ":meta", mapping={"moneda": "MXN", "estado": "ACTIVO", "actualizado_en": datetime.now(tz.utc).isoformat()})
    p.expire(k + ":meta", TTL); p.execute()

def ordenes_usuario(request):
    out = []
    for o in Orden.objects.filter(usuario_id=uid(request)).prefetch_related("items").order_by("-creado_en"):
        est, tag = ESTADOS.get(o.estado, (o.estado, ""))
        out.append({"id": str(o.orden_id)[:8], "fecha": timezone.localtime(o.creado_en).strftime("%d/%m/%Y %H:%M"),
                    "est": est, "tag": tag, "total": float(o.total), "nota": "Pedido registrado · En espera de preparación",
                    "items": [{"nom": i.nombre_snapshot, "qty": i.cantidad, "sub": float(i.precio_unitario * i.cantidad)} for i in o.items.all()]})
    return out

PAGINA_ERROR = "<meta charset=utf-8><body style='font:16px sans-serif;text-align:center;padding:60px'><h1>WakuShop</h1><p>La tienda no está disponible por ahora. Intenta de nuevo en un momento.</p>"

@ensure_csrf_cookie
def index(request):
    try:
        P, _ = armar_catalogo()
        cart = leer_carrito(request, {p["sku"] for p in P}); ords = ordenes_usuario(request)
    except Exception:
        return HttpResponse(PAGINA_ERROR, status=503)
    html = (Path(settings.BASE_DIR) / "templates" / "tienda.html").read_text(encoding="utf-8")
    return HttpResponse(html.replace("__P__", js(P)).replace("__CART__", js(cart)).replace("__ORDERS__", js(ords)))

def productos(request):
    try: P, cache = armar_catalogo(request.GET.get("nocache") == "1")
    except Exception: return JsonResponse({"error": "El catálogo no está disponible."}, status=503)
    resp = JsonResponse(P, safe=False); resp["X-Cache"] = cache  # HIT / MISS, útil para la prueba de rendimiento
    return resp

@require_http_methods(["GET", "PUT"])
def carrito(request):
    try:
        if request.method == "PUT": guardar_carrito(request, json.loads(request.body)["items"])
        return JsonResponse({"items": leer_carrito(request, {d["sku"] for d in db.productos.find({}, {"sku": 1})})})
    except Exception:
        return JsonResponse({"error": "El carrito no está disponible por ahora."}, status=503)

def ordenes(request):
    try: return JsonResponse(ordenes_usuario(request), safe=False)
    except DatabaseError: return JsonResponse({"error": "No pudimos cargar tu historial."}, status=503)

@require_http_methods(["POST"])
def usuario(request):
    u = json.loads(request.body).get("usuario", "").strip()[:50]
    if u: request.session["usuario"] = u
    return JsonResponse({"usuario": uid(request)})

@require_http_methods(["POST"])
def resenas(request):
    b = json.loads(request.body)
    try:
        d = db.productos.find_one({"sku": b["sku"]}); cal = int(b["cal"])
        if not d or not 1 <= cal <= 5 or not b["autor"].strip() or not b["txt"].strip():
            return JsonResponse({"error": "Reseña inválida."}, status=400)
        rv = {"producto_id": str(d["_id"]), "autor": b["autor"][:40], "calificacion": cal, "comentario": b["txt"][:500],
              "creado_en": datetime.now(tz.utc)}
        db.resenas.insert_one(rv)
    except Exception:
        return JsonResponse({"error": "No pudimos guardar tu reseña. Intenta de nuevo."}, status=503)
    return JsonResponse({"a": rv["autor"], "c": rv["calificacion"], "t": rv["comentario"]})

@require_http_methods(["POST"])
def comprar(request):
    try:
        body = json.loads(request.body or "{}")
        if "items" in body: guardar_carrito(request, body["items"])
        filas = [{"pid": pid, **json.loads(v)} for pid, v in r.hgetall(ckey(request)).items()]
    except Exception:
        return JsonResponse({"error": "No pudimos leer tu carrito. Intenta de nuevo."}, status=503)
    if not filas: return JsonResponse({"error": "Tu carrito está vacío."}, status=400)
    sub = sum((Decimal(str(f["precio_unitario"])) * f["cantidad"] for f in filas), Decimal("0"))
    envio = Decimal("0") if sub >= 1499 else Decimal("99")
    iva = (sub * Decimal("0.16")).quantize(Decimal("0.01"))
    try:
        with transaction.atomic():  # todo o nada: orden + inventario + movimientos
            orden = Orden.objects.create(usuario_id=uid(request), subtotal=sub, impuestos=iva, total=sub + iva + envio)
            for f in sorted(filas, key=lambda f: f["pid"]):  # orden fijo evita bloqueos cruzados
                inv = Inventario.objects.select_for_update().filter(pk=f["pid"]).first()
                if not inv or inv.stock_disponible < f["cantidad"]: raise SinStock(f["nombre"])
                inv.stock_disponible -= f["cantidad"]; inv.save(update_fields=["stock_disponible", "actualizado_en"])
                OrdenItem.objects.create(orden=orden, producto_id=f["pid"], sku=f["sku"], nombre_snapshot=f["nombre"],
                                         cantidad=f["cantidad"], precio_unitario=Decimal(str(f["precio_unitario"])))
                Movimiento.objects.create(producto_id=f["pid"], orden=orden, tipo="SALIDA", cantidad=f["cantidad"])
    except SinStock as e:
        return JsonResponse({"error": f"Stock insuficiente para {e}. No se registró ninguna orden."}, status=409)
    except DatabaseError:
        return JsonResponse({"error": "No pudimos registrar la orden. Tu carrito sigue intacto."}, status=503)
    try:  # tareas secundarias: si fallan, la compra ya quedó registrada
        for f in filas: db.productos.update_one({"_id": f["pid"]}, {"$inc": {"ventas": f["cantidad"]}})
        r.delete(CACHE_KEY, ckey(request), ckey(request) + ":meta")  # invalida caché y vacía el carrito
    except Exception: pass
    return JsonResponse({"ok": True, "id": str(orden.orden_id)[:8], "total": float(sub + iva + envio)})

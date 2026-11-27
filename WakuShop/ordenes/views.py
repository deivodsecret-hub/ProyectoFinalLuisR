from decimal import Decimal
from django.db import transaction, DatabaseError
from django.shortcuts import render, redirect
from carrito.views import leer, ckey, uid
from carrito.redis_client import r
from .models import Inventario, Orden, OrdenItem, Movimiento

IVA = Decimal("0.16")
class SinStock(Exception): pass

def comprar(request):
    if request.method != "POST": return redirect("carrito")
    try: filas, sub = leer(request)
    except Exception:
        return render(request, "error.html", {"msg": "No pudimos leer tu carrito. Intenta de nuevo."}, status=503)
    if not filas: return redirect("carrito")
    imp = (sub * IVA).quantize(Decimal("0.01"))
    try:
        with transaction.atomic():
            orden = Orden.objects.create(usuario_id=uid(request), subtotal=sub, impuestos=imp, total=sub + imp)
            for f in sorted(filas, key=lambda f: f["pid"]):  # orden fijo: evita deadlocks
                inv = Inventario.objects.select_for_update().filter(pk=f["pid"]).first()
                if not inv or inv.stock_disponible < f["cantidad"]:
                    raise SinStock(f["nombre"])
                inv.stock_disponible -= f["cantidad"]; inv.save(update_fields=["stock_disponible", "actualizado_en"])
                OrdenItem.objects.create(orden=orden, producto_id=f["pid"], sku=f["sku"], nombre_snapshot=f["nombre"],
                                         cantidad=f["cantidad"], precio_unitario=Decimal(str(f["precio_unitario"])))
                Movimiento.objects.create(producto_id=f["pid"], orden=orden, tipo="SALIDA", cantidad=f["cantidad"])
    except SinStock as e:
        return render(request, "error.html", {"msg": f"No hay existencias suficientes de «{e}». No se registró ninguna orden."}, status=409)
    except DatabaseError:
        return render(request, "error.html", {"msg": "No pudimos registrar la orden. Tu carrito sigue intacto."}, status=503)
    try: r.delete(ckey(request), ckey(request) + ":meta")
    except Exception: pass
    return render(request, "gracias.html", {"orden": orden})

def historial(request):
    try:
        ordenes = list(Orden.objects.filter(usuario_id=uid(request)).prefetch_related("items").order_by("-creado_en"))
    except DatabaseError:
        return render(request, "error.html", {"msg": "No pudimos cargar tu historial. Intenta de nuevo."}, status=503)
    return render(request, "historial.html", {"ordenes": ordenes})

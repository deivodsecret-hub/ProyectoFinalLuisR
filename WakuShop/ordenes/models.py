import uuid
from django.db import models

# Modelos "unmanaged": las tablas ya las creó postgres_init.sql. Django no las crea ni las migra.
class Inventario(models.Model):
    producto_id = models.CharField(max_length=24, primary_key=True)
    sku = models.CharField(max_length=50)
    stock_disponible = models.IntegerField()
    stock_reservado = models.IntegerField(default=0)
    actualizado_en = models.DateTimeField(auto_now=True)
    class Meta: managed = False; db_table = "inventario"

class Orden(models.Model):
    orden_id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    usuario_id = models.CharField(max_length=50)
    estado = models.CharField(max_length=20, default="CONFIRMADA")
    moneda = models.CharField(max_length=3, default="MXN")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    impuestos = models.DecimalField(max_digits=12, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    class Meta: managed = False; db_table = "ordenes"

class OrdenItem(models.Model):
    item_id = models.BigAutoField(primary_key=True)
    orden = models.ForeignKey(Orden, db_column="orden_id", related_name="items", on_delete=models.CASCADE)
    producto_id = models.CharField(max_length=24)
    sku = models.CharField(max_length=50)
    nombre_snapshot = models.CharField(max_length=150)
    cantidad = models.IntegerField()
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    # "subtotal" es columna generada en PostgreSQL; no se mapea para no intentar escribirla
    class Meta: managed = False; db_table = "orden_items"

class Movimiento(models.Model):
    movimiento_id = models.BigAutoField(primary_key=True)
    producto_id = models.CharField(max_length=24)
    orden = models.ForeignKey(Orden, db_column="orden_id", null=True, on_delete=models.SET_NULL)
    tipo = models.CharField(max_length=20)
    cantidad = models.IntegerField()
    creado_en = models.DateTimeField(auto_now_add=True)
    class Meta: managed = False; db_table = "movimientos_inventario"

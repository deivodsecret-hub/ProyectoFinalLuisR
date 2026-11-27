import hashlib, json
from datetime import datetime, timezone
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand
from catalogo.mongo import db
from ordenes.models import Inventario

def val(req, props): return {"$jsonSchema": {"bsonType": "object", "required": req, "properties": props}}
PROD = val(["sku", "nombre", "categoria_id", "precio", "atributos"], {
    "precio": {"bsonType": ["double", "int"], "minimum": 0}, "atributos": {"bsonType": "object"}})
RES = val(["producto_id", "autor", "calificacion", "comentario"], {
    "calificacion": {"bsonType": "int", "minimum": 1, "maximum": 5}})

CATS = {"figuras": ("Figuras", "🎎"), "juguetes": ("Categorías de juguetes", "🧸"), "modelos": ("Modelos a escala", "🤖"),
        "personajes": ("Artículos de personajes", "🎒"), "libros": ("Libros y juegos", "📘"),
        "video-musica": ("Video y música", "🎵"), "cartas": ("Cartas coleccionables", "🃏"),
        "juguetes-y-articulos": ("Juguetes y artículos", "🎁"), "mayores-18": ("Productos +18", "🔞")}
SEED = Path(__file__).resolve().parents[2] / "data" / "productos.json"  # los 25 productos del diseño

class Command(BaseCommand):
    help = "Validación $jsonSchema, reseñas e índices. Con --anime añade categorías y productos de WakuShop (sin borrar nada)."
    def add_arguments(self, p): p.add_argument("--anime", action="store_true")
    def handle(self, *a, anime=False, **k):
        if not settings.MODO_LOCAL:  # mongomock no soporta $jsonSchema
            db.command("collMod", "productos", validator=PROD)
            if "resenas" in db.list_collection_names(): db.command("collMod", "resenas", validator=RES)
            else: db.create_collection("resenas", validator=RES)
        db.resenas.create_index("producto_id")
        self.stdout.write("Validación e índices listos")
        if not anime: return
        slug_de = {n: s for s, (n, _) in CATS.items()}
        for slug, (nombre, emoji) in CATS.items():
            db.categorias.update_one({"_id": f"cat_{slug}"}, {"$setOnInsert": {"nombre": nombre, "slug": slug,
                "emoji": emoji, "activa": True, "atributos_sugeridos": []}}, upsert=True)
        prods = json.loads(SEED.read_text(encoding="utf-8"))
        for p in prods:
            pid = hashlib.md5(p["sku"].encode()).hexdigest()[:24]
            tags = ["anime"] + (["preventa"] if p["est"] == "pre" else []) + (["nuevo"] if p["nov"] else [])
            db.productos.update_one({"_id": pid}, {"$setOnInsert": {"sku": p["sku"], "nombre": p["nom"], "descripcion": p["desc"],
                "categoria_id": "cat_" + slug_de[p["cat"]], "marca": p["marca"], "precio": float(p["p"]), "moneda": "MXN",
                "activo": True, "etiquetas": tags, "imagenes": [], "atributos": p["attrs"], "emoji": p["e"],
                "ventas": p["ventas"], "cal": p["cal"]}}, upsert=True)
            Inventario.objects.get_or_create(producto_id=pid, defaults={"sku": p["sku"], "stock_disponible": p["stock"]})
            if p["revs"] and db.resenas.count_documents({"producto_id": pid}) == 0:
                db.resenas.insert_many([{"producto_id": pid, "autor": r["a"], "calificacion": int(r["c"]), "comentario": r["t"],
                                         "creado_en": datetime.now(timezone.utc)} for r in p["revs"]])
        self.stdout.write(self.style.SUCCESS(f"{len(CATS)} categorías y {len(prods)} productos listos"))

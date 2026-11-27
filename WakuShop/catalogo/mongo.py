from django.conf import settings
if settings.MODO_LOCAL:
    import mongomock
    client = mongomock.MongoClient()
else:
    from pymongo import MongoClient
    client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=2000)
db = client[settings.MONGO_DB]
EMOJI = {"figuras": "🎎", "juguetes": "🧸", "modelos": "🤖", "personajes": "🎒", "libros": "📘",
         "video-musica": "🎵", "cartas": "🃏", "juguetes-y-articulos": "🎁", "electronica": "💻", "ropa": "👕"}

def limpio(d):
    """Deja el documento listo para plantillas y JSON (sin _id ni fechas)."""
    if not d: return d
    d["id"] = str(d.pop("_id"))
    d.pop("creado_en", None); d.pop("actualizado_en", None)
    d["emoji"] = EMOJI.get(d.get("categoria_id", "").replace("cat_", ""), "🛍️")
    d["attrs"] = [(k.replace("_", " ").capitalize(), ", ".join(map(str, v)) if isinstance(v, list) else v)
                  for k, v in d.get("atributos", {}).items()]
    d["imagen"] = (d.get("imagenes") or [""])[0]
    return d

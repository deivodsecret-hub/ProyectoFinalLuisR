# WakuShop

`templates/tienda.html` es el diseño final; Django le inyecta los datos reales y `tienda/api.py` guarda todo.

| Dato | Base |
|---|---|
| Productos, categorías y reseñas | MongoDB (`catalogo_db`) |
| Carrito (`carrito:{usuario}`, 7 días) y caché del catálogo (`cache:catalogo`, 5 min) | Redis |
| Órdenes, inventario y movimientos | PostgreSQL (transacción con `select_for_update`) |

## tutorial
```
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env_example .env      # PG_NAME, PG_USER, PG_PASSWORD
python manage.py preparar --anime
gunicorn tienda.wsgi -b 0.0.0.0:8000 --workers 2
```
Revisar `/health`. Las imágenes van en `static/img/banners` y `static/img/promo`





admin
admin_password

ordenes_db





## USAR EN CASO DE EMERGENCIA
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements-local.txt
python manage.py runlocal
```
http://127.0.0.1:8000
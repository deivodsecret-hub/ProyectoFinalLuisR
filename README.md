# Proyecto Final — Arquitectura de Microservicios y Persistencia Políglota

Proyecto de comercio electrónico que usa **Database-per-Service**. PostgreSQL guarda órdenes e inventario, MongoDB organiza el catálogo y Redis mantiene carritos temporales. Cada servicio administra sus datos y consulta a los demás por API.

Este repositorio contiene el diseño de la arquitectura, los modelos, los datos de prueba, el entorno local con Docker Compose y las evidencias de infraestructura en AWS EC2. El entorno local levanta los tres motores. El API Gateway y los flujos REST forman parte del [diseño consolidado](./diseno_arquitectura_y_datos.md).

## Arquitectura

```mermaid
flowchart LR
    Cliente -->|HTTPS| Gateway[API Gateway]
    Gateway --> Catalogo[Catálogo]
    Gateway --> Carrito[Carrito]
    Gateway --> Ordenes[Órdenes e inventario]
    Catalogo --> MongoDB[(MongoDB)]
    Carrito --> Redis[(Redis)]
    Ordenes --> PostgreSQL[(PostgreSQL)]
```

| Servicio | Motor | Datos | Motivo de la elección |
| --- | --- | --- | --- |
| Catálogo | MongoDB | Categorías y productos | Los atributos pueden variar por categoría, como procesador y RAM en electrónica o talla y color en ropa. |
| Carrito | Redis | Artículos y metadatos de cada usuario | Las consultas por clave y el TTL permiten mantener carritos que expiran automáticamente. |
| Órdenes e inventario | PostgreSQL | Órdenes, renglones, existencias y movimientos | Las restricciones y transacciones permiten actualizar el inventario junto con la orden. |

### Flujo de compra diseñado

1. Carrito consulta a Catálogo para validar que el producto esté activo y obtener su precio. Guarda el artículo en Redis y renueva el TTL.
2. Al confirmar la compra, Carrito envía los artículos a Órdenes. Órdenes revalida los productos con Catálogo y bloquea las filas del inventario con `FOR UPDATE`.
3. Si hay existencias suficientes, Órdenes registra la compra y sus renglones, descuenta el stock y registra el movimiento de inventario en una transacción. Si falta stock, revierte la operación.
4. Carrito elimina los artículos y metadatos del carrito al recibir `201 Created`.

Consulta el [diagrama completo y los flujos REST](./01-arquitectura/01_arquitectura.pdf).

## Modelos de datos

### PostgreSQL · `ordenes_db`

- `inventario` guarda existencias disponibles y reservadas por producto. El SKU es único y el stock tiene restricciones para impedir valores negativos.
- `ordenes` guarda el usuario, el estado y los importes de la compra. `orden_items` conserva el nombre y el precio unitario aplicados al comprar.
- `movimientos_inventario` registra entradas, reservas, salidas y liberaciones. Los índices cubren el historial por usuario, los renglones por orden y los movimientos por producto.

[Esquema y datos de prueba](./02-modelo-postgresql/postgres_init.sql) · [Modelo relacional](./02-modelo-postgresql/02_modelo_relacional_postgresql.pdf)

### MongoDB · `catalogo_db`

- `categorias` agrupa productos. `productos` guarda el SKU, el precio, el estado y un objeto `atributos` flexible por categoría.
- El script crea un índice único por SKU, uno compuesto por categoría, estado y precio, y uno de texto para nombre, descripción y etiquetas.

[Colecciones, datos e índices](./03-modelo-mongodb/mongo_init.js) · [Modelo documental](./03-modelo-mongodb/03_modelo_json_mongodb.pdf)

### Redis · carrito por usuario

| Clave | Tipo | TTL | Contenido |
| --- | --- | --- | --- |
| `carrito:{usuario_id}` | `HASH` | 7 días | Un campo por producto. El valor JSON incluye SKU, nombre, precio unitario y cantidad. |
| `carrito:{usuario_id}:meta` | `HASH` | 7 días | Moneda, estado y fecha de actualización. |
| `carrito:{usuario_id}:lock` | `STRING` | 30 segundos | Candado temporal de checkout previsto en el diseño. |

La semilla crea el carrito y sus metadatos para `usr_1042`. Los tres motores comparten el identificador de producto y el SKU mediante referencias lógicas. Los datos de ejemplo incluyen `TECH-LAP-001` (Laptop Pro 14) y `ROPA-SUD-002` (Sudadera Urbana Oversize).

[Semilla de Redis](./04-estructura-redis/redis_seed.redis) · [Estructura de claves](./04-estructura-redis/04_estructura_redis.pdf)

## Ejecutar las bases de datos en local

Requisitos para usar el [archivo Compose](./05-infraestructura-evidencia/docker-compose.yml) con su configuración de demostración.

- Git, Docker y Docker Compose v2.
- Puertos `5432`, `27017` y `6379` disponibles en el equipo.
- Un equipo o red local de confianza. Compose publica los puertos de los tres motores en el host.

```sh
git clone https://github.com/deivodsecret-hub/ProyectoFinalLuisR.git
cd ProyectoFinalLuisR
docker compose -f 05-infraestructura-evidencia/docker-compose.yml up -d
docker compose -f 05-infraestructura-evidencia/docker-compose.yml ps
```

| Servicio de Compose | Contenedor | Imagen | Puerto |
| --- | --- | --- | --- |
| `postgres` | `ms-postgres` | `postgres:16-alpine` | `5432` |
| `mongodb` | `ms-mongo` | `mongo:7` | `27017` |
| `redis` | `ms-redis` | `redis:7-alpine` | `6379` |

Cuando los contenedores aparezcan como `healthy`, ejecuta los siguientes comandos desde la raíz del repositorio. PostgreSQL y MongoDB cargan sus scripts automáticamente al inicializar sus datos por primera vez. Redis requiere cargar la semilla manualmente.

**Bash**

```bash
docker compose -f 05-infraestructura-evidencia/docker-compose.yml exec -T redis redis-cli < 04-estructura-redis/redis_seed.redis
```

**PowerShell**

```powershell
Get-Content -Raw -Encoding UTF8 ./04-estructura-redis/redis_seed.redis |
  docker compose -f 05-infraestructura-evidencia/docker-compose.yml exec -T redis redis-cli
```

### Comprobar los datos de prueba

```sh
docker compose -f 05-infraestructura-evidencia/docker-compose.yml exec -T postgres psql -U admin -d ordenes_db -c 'SELECT sku, stock_disponible FROM inventario ORDER BY sku;'
docker compose -f 05-infraestructura-evidencia/docker-compose.yml exec -T mongodb mongosh --quiet catalogo_db --eval 'db.productos.find({}, { _id: 0, sku: 1, nombre: 1 }).toArray()'
docker compose -f 05-infraestructura-evidencia/docker-compose.yml exec -T redis redis-cli HGETALL carrito:usr_1042
docker compose -f 05-infraestructura-evidencia/docker-compose.yml exec -T redis redis-cli TTL carrito:usr_1042
```

PostgreSQL devuelve dos registros de inventario y MongoDB devuelve los dos productos de ejemplo. Redis devuelve una Laptop Pro 14 y dos Sudaderas Urbana Oversize para `usr_1042`. El TTL comienza en `604800` segundos y disminuye con el tiempo.

Para detener el entorno de demostración, ejecuta `docker compose -f 05-infraestructura-evidencia/docker-compose.yml stop`.

## AWS EC2 y evidencias

La [guía de infraestructura](./05-infraestructura-evidencia/README.md) plantea tres instancias EC2 con Ubuntu 24.04 LTS, una por motor. Restringe SSH a la IP administrativa y el acceso a los motores al rango privado de la VPC. Conserva las credenciales y las llaves privadas fuera de Git.

| Captura | Qué muestra |
| --- | --- |
| [Instancias EC2](./05-infraestructura-evidencia/imagenes/las3Instancias.png) | Las tres instancias de PostgreSQL, MongoDB y Redis en ejecución. |
| [PostgreSQL](./05-infraestructura-evidencia/imagenes/Servicio%20de%20Postgres%20funcionando.jpeg) | Las cuatro tablas de `ordenes_db` y dos registros de inventario. |
| [Redis](./05-infraestructura-evidencia/imagenes/06_redis_evidencia.png) | Las claves del carrito, sus dos productos y un TTL restante de `604761` segundos al tomar la captura. |

## Apartados del repositorio

| Carpeta | Contenido |
| --- | --- |
| [01-arquitectura](./01-arquitectura/) | Diagrama de referencia, diseño en LaTeX/PDF y flujos REST. |
| [02-modelo-postgresql](./02-modelo-postgresql/) | Diagrama entidad-relación, esquema SQL, datos de prueba y modelo en LaTeX/PDF. |
| [03-modelo-mongodb](./03-modelo-mongodb/) | Colecciones, ejemplos con atributos variables, índices y modelo en LaTeX/PDF. |
| [04-estructura-redis](./04-estructura-redis/) | Tipos de clave, expiración, semilla y modelo en LaTeX/PDF. |
| [05-infraestructura-evidencia](./05-infraestructura-evidencia/) | Guía EC2, Compose, documentación en LaTeX/PDF y carpeta `imagenes/`. |

[Diseño consolidado](./diseno_arquitectura_y_datos.md) · [Consigna del proyecto](./instrucciones.txt)

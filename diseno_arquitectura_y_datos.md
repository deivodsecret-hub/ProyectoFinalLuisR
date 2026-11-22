# Diseño de Arquitectura y Modelos de Datos — E-Commerce con Microservicios

Basado en el diagrama de referencia [diagrama_referencia.jpeg](./01-arquitectura/diagrama_referencia.jpeg).

---

## 1. Arquitectura de Microservicios

### 1.1 Diagrama de Arquitectura

```mermaid
flowchart LR
    CLI["Cliente (Web / Móvil)"]
    GW["API Gateway (HTTPS / Enrutamiento / Auth)"]

    subgraph SG_CARRITO["Microservicio: Carrito"]
        API_CAR(("API Carrito (REST)"))
        SVC_CAR["Carrito Service"]
        DB_REDIS[("Redis (Acceso exclusivo)")]
        API_CAR --- SVC_CAR
        SVC_CAR ==>|acceso exclusivo| DB_REDIS
    end

    subgraph SG_CATALOGO["Microservicio: Catálogo"]
        API_CAT(("API Catálogo (REST)"))
        SVC_CAT["Catálogo Service"]
        DB_MONGO[("MongoDB (Acceso exclusivo)")]
        API_CAT --- SVC_CAT
        SVC_CAT ==>|acceso exclusivo| DB_MONGO
    end

    subgraph SG_ORDENES["Microservicio: Órdenes e Inventario"]
        API_ORD(("API Órdenes (REST)"))
        SVC_ORD["Órdenes e Inventario Service"]
        DB_PG[("PostgreSQL (Acceso exclusivo)")]
        API_ORD --- SVC_ORD
        SVC_ORD ==>|acceso exclusivo| DB_PG
    end

    CLI -->|HTTPS| GW
    GW -->|REST /api/carrito| API_CAR
    GW -->|REST /api/catalogo| API_CAT
    GW -->|REST /api/ordenes| API_ORD

    SVC_CAR -.->|consultar productos| API_CAT
    SVC_CAR -.->|crear orden / checkout| API_ORD
    SVC_ORD -.->|validar datos de producto| API_CAT
```

### 1.2 Componentes y Persistencia Políglota (Database-per-Service)

Cada microservicio es dueño exclusivo de su base de datos. Ningún servicio accede directamente a la base de datos de otro; toda comunicación entre dominios ocurre vía API REST.

| Componente | Responsabilidad | Motor de BD | Por qué ese motor |
|---|---|---|---|
| **API Gateway** | Punto único de entrada HTTPS, enrutamiento, autenticación JWT y rate limiting. | Ninguno | Solo orquesta tráfico de entrada. |
| **Carrito Service** | Gestionar artículos temporales por usuario, totales preliminares y disparar el checkout. | **Redis** | Datos efímeros en memoria, latencia sub-milisegundo, expiración automática con `TTL` para carritos abandonados. |
| **Catálogo Service** | Administrar productos, categorías, precios y atributos variables por tipo de artículo. | **MongoDB** | Esquema documental flexible (una laptop tiene RAM/CPU; una prenda tiene talla/color) y lecturas rápidas por categoría/búsqueda. |
| **Órdenes e Inventario Service** | Procesar compras, controlar stock y mantener historial contable de órdenes. | **PostgreSQL** | Transacciones **ACID**, integridad referencial y bloqueos de fila (`FOR UPDATE`) para impedir sobreventa de inventario. |

### 1.3 Flujos Principales

1. **Consultar catálogo**: `Cliente -> API Gateway -> API Catálogo -> Catálogo Service -> MongoDB`.
2. **Agregar artículo al carrito**:
   - `Cliente -> API Gateway -> Carrito Service`.
   - `Carrito Service` consulta a `API Catálogo` para verificar que el producto existe, está activo y obtener su precio actual.
   - Guarda el ítem en `Redis` (`HSET`) y renueva el `TTL`.
3. **Checkout (Crear orden)**:
   - `Cliente -> API Gateway -> Carrito Service`.
   - `Carrito Service` lee el carrito de `Redis` y envía el payload a `API Órdenes`.
   - `Órdenes e Inventario Service` valida los productos y precios vigentes contra `API Catálogo`.
   - En una transacción **PostgreSQL**: bloquea filas de `inventario`, verifica stock, descuenta `stock_disponible`, crea `ordenes` + `orden_items` + `movimientos_inventario` y confirma (`COMMIT`).
   - Al recibir `201 Created`, `Carrito Service` limpia el carrito en `Redis` (`DEL`).

---

## 2. Modelos de Datos

Para mantener trazabilidad entre motores sin acoplar bases de datos, el identificador de producto de MongoDB (`producto_id`, string de 24 hex) y el `sku` actúan como **referencias lógicas** en PostgreSQL y Redis.

---

### 2.1 Esquema Relacional — PostgreSQL (Órdenes e Inventario)

#### Diagrama Entidad-Relación (ER)

```mermaid
erDiagram
    INVENTARIO ||--o{ ORDEN_ITEMS : "referencia logica producto"
    INVENTARIO ||--o{ MOVIMIENTOS_INVENTARIO : "registra"
    ORDENES ||--|{ ORDEN_ITEMS : "contiene"
    ORDENES ||--o{ MOVIMIENTOS_INVENTARIO : "genera"

    INVENTARIO {
        varchar producto_id PK
        varchar sku UK
        int stock_disponible
        int stock_reservado
        timestamptz actualizado_en
    }

    ORDENES {
        uuid orden_id PK
        varchar usuario_id
        varchar estado
        char moneda
        numeric subtotal
        numeric impuestos
        numeric total
        timestamptz creado_en
        timestamptz actualizado_en
    }

    ORDEN_ITEMS {
        bigserial item_id PK
        uuid orden_id FK
        varchar producto_id FK
        varchar sku
        varchar nombre_snapshot
        int cantidad
        numeric precio_unitario
        numeric subtotal
    }

    MOVIMIENTOS_INVENTARIO {
        bigserial movimiento_id PK
        varchar producto_id FK
        uuid orden_id FK
        varchar tipo
        int cantidad
        timestamptz creado_en
    }
```

#### Definición DDL (SQL)

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Stock por producto (producto_id corresponde a _id en MongoDB)
CREATE TABLE inventario (
    producto_id      VARCHAR(24) PRIMARY KEY,
    sku              VARCHAR(50) NOT NULL UNIQUE,
    stock_disponible INTEGER NOT NULL CHECK (stock_disponible >= 0),
    stock_reservado  INTEGER NOT NULL DEFAULT 0 CHECK (stock_reservado >= 0),
    actualizado_en   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Encabezado de órdenes
CREATE TABLE ordenes (
    orden_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id     VARCHAR(50) NOT NULL,
    estado         VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE'
                   CHECK (estado IN ('PENDIENTE', 'CONFIRMADA', 'PAGADA', 'ENVIADA', 'CANCELADA')),
    moneda         CHAR(3) NOT NULL DEFAULT 'MXN',
    subtotal       NUMERIC(12, 2) NOT NULL CHECK (subtotal >= 0),
    impuestos      NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (impuestos >= 0),
    total          NUMERIC(12, 2) NOT NULL CHECK (total >= 0),
    creado_en      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actualizado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Detalle de artículos comprados (snapshot de precio y nombre al momento de compra)
CREATE TABLE orden_items (
    item_id         BIGSERIAL PRIMARY KEY,
    orden_id        UUID NOT NULL REFERENCES ordenes(orden_id) ON DELETE CASCADE,
    producto_id     VARCHAR(24) NOT NULL REFERENCES inventario(producto_id),
    sku             VARCHAR(50) NOT NULL,
    nombre_snapshot VARCHAR(150) NOT NULL,
    cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
    precio_unitario NUMERIC(12, 2) NOT NULL CHECK (precio_unitario >= 0),
    subtotal        NUMERIC(12, 2) GENERATED ALWAYS AS (cantidad * precio_unitario) STORED,
    CONSTRAINT uq_orden_producto UNIQUE (orden_id, producto_id)
);

-- 4. Auditoría de movimientos de stock (kardex)
CREATE TABLE movimientos_inventario (
    movimiento_id BIGSERIAL PRIMARY KEY,
    producto_id   VARCHAR(24) NOT NULL REFERENCES inventario(producto_id),
    orden_id      UUID REFERENCES ordenes(orden_id),
    tipo          VARCHAR(20) NOT NULL CHECK (tipo IN ('ENTRADA', 'RESERVA', 'SALIDA', 'LIBERACION')),
    cantidad      INTEGER NOT NULL CHECK (cantidad > 0),
    creado_en     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Índices recomendados
CREATE INDEX idx_ordenes_usuario_fecha ON ordenes (usuario_id, creado_en DESC);
CREATE INDEX idx_orden_items_orden     ON orden_items (orden_id);
CREATE INDEX idx_mov_inv_producto      ON movimientos_inventario (producto_id, creado_en DESC);
```

#### Control de concurrencia en Checkout (ejemplo transaccional)

```sql
BEGIN;

-- Bloqueo pesimista para evitar condiciones de carrera (sobreventa)
SELECT stock_disponible
FROM inventario
WHERE producto_id = '673c9a1f8b2e4c1a2b3c4d01'
FOR UPDATE;

UPDATE inventario
SET stock_disponible = stock_disponible - 1,
    actualizado_en = NOW()
WHERE producto_id = '673c9a1f8b2e4c1a2b3c4d01'
  AND stock_disponible >= 1;

-- Inserción de orden, orden_items y movimientos_inventario...
COMMIT;
```

---

### 2.2 Modelo Documental — Ejemplos JSON en MongoDB (Catálogo)

MongoDB almacena dos colecciones principales: `categorias` y `productos`. El subdocumento `atributos` es **polimórfico**: cambia según la categoría sin migraciones de esquema.

#### Colección `categorias`

```json
{
  "_id": "cat_electronica",
  "nombre": "Electrónica",
  "slug": "electronica",
  "activa": true,
  "atributos_sugeridos": ["procesador", "ram_gb", "almacenamiento_gb", "pantalla_pulgadas"]
}
```

#### Colección `productos` — Ejemplo 1 (Electrónica)

```json
{
  "_id": "673c9a1f8b2e4c1a2b3c4d01",
  "sku": "TECH-LAP-001",
  "nombre": "Laptop Pro 14",
  "descripcion": "Portátil ligera para desarrollo y trabajo diario.",
  "categoria_id": "cat_electronica",
  "marca": "NovaTech",
  "precio": 18500.00,
  "moneda": "MXN",
  "activo": true,
  "etiquetas": ["laptop", "portatil", "ryzen"],
  "imagenes": [
    "https://cdn.tienda.local/productos/TECH-LAP-001/front.webp",
    "https://cdn.tienda.local/productos/TECH-LAP-001/side.webp"
  ],
  "atributos": {
    "procesador": "Ryzen 7 8840U",
    "ram_gb": 16,
    "almacenamiento_gb": 512,
    "pantalla_pulgadas": 14.0
  },
  "creado_en": "2026-11-20T08:00:00Z",
  "actualizado_en": "2026-11-20T08:00:00Z"
}
```

#### Colección `productos` — Ejemplo 2 (Ropa — atributos distintos en la misma colección)

```json
{
  "_id": "673c9a1f8b2e4c1a2b3c4d02",
  "sku": "ROPA-SUD-002",
  "nombre": "Sudadera Urbana Oversize",
  "descripcion": "Sudadera de algodón peinado corte holgado.",
  "categoria_id": "cat_ropa",
  "marca": "Kova Wear",
  "precio": 890.00,
  "moneda": "MXN",
  "activo": true,
  "etiquetas": ["sudadera", "oversize", "invierno"],
  "imagenes": [
    "https://cdn.tienda.local/productos/ROPA-SUD-002/negro.webp"
  ],
  "atributos": {
    "tallas_disponibles": ["S", "M", "L", "XL"],
    "color": "Negro",
    "material": "80% Algodón, 20% Poliéster",
    "corte": "Oversize"
  },
  "creado_en": "2026-11-20T08:00:00Z",
  "actualizado_en": "2026-11-20T08:00:00Z"
}
```

#### Índices recomendados en MongoDB

```javascript
db.productos.createIndex({ sku: 1 }, { unique: true });
db.productos.createIndex({ categoria_id: 1, activo: 1, precio: 1 });
db.productos.createIndex({ nombre: "text", descripcion: "text", etiquetas: "text" });
```

---

### 2.3 Estructura de Claves — Redis (Carrito)

Convención de nombrado: `<dominio>:<entidad_id>[:<subrecurso>]`. Todas las claves del carrito llevan `TTL` para evitar crecimiento infinito de memoria por carritos abandonados.

#### Catálogo de Claves

| Patrón de clave | Tipo Redis | TTL | Propósito |
|---|---|---|---|
| `carrito:{usuario_id}` | `HASH` | `604800s` (7 días) | Ítems del carrito. Cada campo (`field`) es un `producto_id` y su valor es un JSON ligero con cantidad y snapshot de precio. |
| `carrito:{usuario_id}:meta` | `HASH` | `604800s` (7 días) | Metadatos del carrito (`moneda`, `estado`, `actualizado_en`). |
| `carrito:{usuario_id}:lock` | `STRING` | `30s` | Candado distribuido temporal (`SET ... NX EX 30`) durante el checkout para evitar doble cobro/orden. |

#### Ejemplo de contenido para el usuario `usr_1042`

- **Clave `carrito:usr_1042` (`HASH`)**:
  - Field `673c9a1f8b2e4c1a2b3c4d01`:
    ```json
    {"sku":"TECH-LAP-001","nombre":"Laptop Pro 14","precio_unitario":18500.00,"cantidad":1}
    ```
  - Field `673c9a1f8b2e4c1a2b3c4d02`:
    ```json
    {"sku":"ROPA-SUD-002","nombre":"Sudadera Urbana Oversize","precio_unitario":890.00,"cantidad":2}
    ```
- **Clave `carrito:usr_1042:meta` (`HASH`)**:
  - `moneda`: `"MXN"`
  - `estado`: `"ACTIVO"`
  - `actualizado_en`: `"2026-11-20T08:05:00Z"`

#### Operaciones Redis típicas

```redis
# Agregar o actualizar producto en el carrito (O(1))
HSET carrito:usr_1042 673c9a1f8b2e4c1a2b3c4d01 '{"sku":"TECH-LAP-001","nombre":"Laptop Pro 14","precio_unitario":18500.00,"cantidad":1}'
HSET carrito:usr_1042 673c9a1f8b2e4c1a2b3c4d02 '{"sku":"ROPA-SUD-002","nombre":"Sudadera Urbana Oversize","precio_unitario":890.00,"cantidad":2}'
EXPIRE carrito:usr_1042 604800

# Guardar metadatos
HSET carrito:usr_1042:meta moneda MXN estado ACTIVO actualizado_en 2026-11-20T08:05:00Z
EXPIRE carrito:usr_1042:meta 604800

# Leer carrito completo
HGETALL carrito:usr_1042
TTL carrito:usr_1042

# Bloquear durante checkout
SET carrito:usr_1042:lock checkout_req_001 NX EX 30

# Eliminar un producto o vaciar carrito tras confirmar orden
HDEL carrito:usr_1042 673c9a1f8b2e4c1a2b3c4d02
DEL carrito:usr_1042 carrito:usr_1042:meta carrito:usr_1042:lock
```

---

## 3. Infraestructura y Comandos para Evidencia

En este repositorio se incluyen los archivos listos para levantar las 3 bases de datos con Docker Compose o AWS EC2:
- [05-infraestructura-evidencia/docker-compose.yml](./05-infraestructura-evidencia/docker-compose.yml)
- [02-modelo-postgresql/postgres_init.sql](./02-modelo-postgresql/postgres_init.sql)
- [03-modelo-mongodb/mongo_init.js](./03-modelo-mongodb/mongo_init.js)
- [04-estructura-redis/redis_seed.redis](./04-estructura-redis/redis_seed.redis)

### Comandos para levantar y capturar evidencia

```powershell
# 1. Levantar los 3 contenedores
docker compose up -d
docker compose ps

# 2. Evidencia PostgreSQL (tablas y datos sembrados)
docker exec -it ms-postgres psql -U admin -d ordenes_db -c "\dt" -c "SELECT * FROM inventario;" -c "SELECT * FROM ordenes;"

# 3. Evidencia MongoDB (colecciones y documentos JSON)
docker exec -it ms-mongo mongosh catalogo_db --eval "db.productos.find().pretty()"

# 4. Evidencia Redis (cargar claves de ejemplo y consultar)
Get-Content infra/redis_seed.redis | docker exec -i ms-redis redis-cli
docker exec -it ms-redis redis-cli KEYS "carrito:*"
docker exec -it ms-redis redis-cli HGETALL carrito:usr_1042
docker exec -it ms-redis redis-cli TTL carrito:usr_1042
```

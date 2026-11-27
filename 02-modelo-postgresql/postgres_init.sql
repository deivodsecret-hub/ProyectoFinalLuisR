CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE inventario (
    producto_id      VARCHAR(24) PRIMARY KEY,
    sku              VARCHAR(50) NOT NULL UNIQUE,
    stock_disponible INTEGER NOT NULL CHECK (stock_disponible >= 0),
    stock_reservado  INTEGER NOT NULL DEFAULT 0 CHECK (stock_reservado >= 0),
    actualizado_en   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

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

CREATE TABLE movimientos_inventario (
    movimiento_id BIGSERIAL PRIMARY KEY,
    producto_id   VARCHAR(24) NOT NULL REFERENCES inventario(producto_id),
    orden_id      UUID REFERENCES ordenes(orden_id),
    tipo          VARCHAR(20) NOT NULL CHECK (tipo IN ('ENTRADA', 'RESERVA', 'SALIDA', 'LIBERACION')),
    cantidad      INTEGER NOT NULL CHECK (cantidad > 0),
    creado_en     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ordenes_usuario_fecha ON ordenes (usuario_id, creado_en DESC);
CREATE INDEX idx_orden_items_orden     ON orden_items (orden_id);
CREATE INDEX idx_mov_inv_producto      ON movimientos_inventario (producto_id, creado_en DESC);

-- Datos de prueba coherentes con MongoDB y Redis
INSERT INTO inventario (producto_id, sku, stock_disponible, stock_reservado) VALUES
('673c9a1f8b2e4c1a2b3c4d01', 'TECH-LAP-001', 15, 0),
('673c9a1f8b2e4c1a2b3c4d02', 'ROPA-SUD-002', 40, 0);

WITH nueva_orden AS (
    INSERT INTO ordenes (usuario_id, estado, moneda, subtotal, impuestos, total)
    VALUES ('usr_1042', 'CONFIRMADA', 'MXN', 20280.00, 3244.80, 23524.80)
    RETURNING orden_id
)
INSERT INTO orden_items (orden_id, producto_id, sku, nombre_snapshot, cantidad, precio_unitario)
SELECT orden_id, '673c9a1f8b2e4c1a2b3c4d01', 'TECH-LAP-001', 'Laptop Pro 14', 1, 18500.00 FROM nueva_orden
UNION ALL
SELECT orden_id, '673c9a1f8b2e4c1a2b3c4d02', 'ROPA-SUD-002', 'Sudadera Urbana Oversize', 2, 890.00 FROM nueva_orden;

INSERT INTO movimientos_inventario (producto_id, orden_id, tipo, cantidad)
SELECT '673c9a1f8b2e4c1a2b3c4d01', orden_id, 'SALIDA', 1 FROM ordenes LIMIT 1;

INSERT INTO movimientos_inventario (producto_id, orden_id, tipo, cantidad)
SELECT '673c9a1f8b2e4c1a2b3c4d02', orden_id, 'SALIDA', 2 FROM ordenes LIMIT 1;

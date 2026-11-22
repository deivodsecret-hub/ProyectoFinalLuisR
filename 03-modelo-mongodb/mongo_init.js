db = db.getSiblingDB("catalogo_db");

db.categorias.insertMany([
  {
    _id: "cat_electronica",
    nombre: "Electrónica",
    slug: "electronica",
    activa: true,
    atributos_sugeridos: ["procesador", "ram_gb", "almacenamiento_gb", "pantalla_pulgadas"]
  },
  {
    _id: "cat_ropa",
    nombre: "Ropa",
    slug: "ropa",
    activa: true,
    atributos_sugeridos: ["tallas_disponibles", "color", "material", "corte"]
  }
]);

db.productos.insertMany([
  {
    _id: "673c9a1f8b2e4c1a2b3c4d01",
    sku: "TECH-LAP-001",
    nombre: "Laptop Pro 14",
    descripcion: "Portátil ligera para desarrollo y trabajo diario.",
    categoria_id: "cat_electronica",
    marca: "NovaTech",
    precio: 18500.00,
    moneda: "MXN",
    activo: true,
    etiquetas: ["laptop", "portatil", "ryzen"],
    imagenes: [
      "https://cdn.tienda.local/productos/TECH-LAP-001/front.webp",
      "https://cdn.tienda.local/productos/TECH-LAP-001/side.webp"
    ],
    atributos: {
      procesador: "Ryzen 7 8840U",
      ram_gb: 16,
      almacenamiento_gb: 512,
      pantalla_pulgadas: 14.0
    },
    creado_en: ISODate("2026-11-20T08:00:00Z"),
    actualizado_en: ISODate("2026-11-20T08:00:00Z")
  },
  {
    _id: "673c9a1f8b2e4c1a2b3c4d02",
    sku: "ROPA-SUD-002",
    nombre: "Sudadera Urbana Oversize",
    descripcion: "Sudadera de algodón peinado corte holgado.",
    categoria_id: "cat_ropa",
    marca: "Kova Wear",
    precio: 890.00,
    moneda: "MXN",
    activo: true,
    etiquetas: ["sudadera", "oversize", "invierno"],
    imagenes: [
      "https://cdn.tienda.local/productos/ROPA-SUD-002/negro.webp"
    ],
    atributos: {
      tallas_disponibles: ["S", "M", "L", "XL"],
      color: "Negro",
      material: "80% Algodón, 20% Poliéster",
      corte: "Oversize"
    },
    creado_en: ISODate("2026-11-20T08:00:00Z"),
    actualizado_en: ISODate("2026-11-20T08:00:00Z")
  }
]);

db.productos.createIndex({ sku: 1 }, { unique: true });
db.productos.createIndex({ categoria_id: 1, activo: 1, precio: 1 });
db.productos.createIndex({ nombre: "text", descripcion: "text", etiquetas: "text" });

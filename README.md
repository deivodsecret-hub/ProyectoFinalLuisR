# Proyecto Final — Arquitectura de Microservicios y Persistencia Políglota

Diseño de arquitectura de microservicios para e-commerce con patrón **Database-per-Service** (PostgreSQL, MongoDB y Redis), modelos de datos coherentes entre motores e infraestructura lista para despliegue en AWS EC2 o Docker Compose.

## Apartados del repositorio

| Apartado | Carpeta | Contenido |
|---|---|---|
| **1. Arquitectura** | [01-arquitectura/](./01-arquitectura/) | Diagrama de arquitectura (referencia + TikZ/LaTeX + PDF), tabla de persistencia políglota y flujos REST. |
| **2. Modelo Relacional (PostgreSQL)** | [02-modelo-postgresql/](./02-modelo-postgresql/) | Diagrama ER, script DDL + datos de prueba (`postgres_init.sql`), LaTeX y PDF. |
| **3. Modelo Documental (MongoDB)** | [03-modelo-mongodb/](./03-modelo-mongodb/) | Colecciones `categorias` y `productos`, JSON polimórfico, índices (`mongo_init.js`), LaTeX y PDF. |
| **4. Estructura de Claves (Redis)** | [04-estructura-redis/](./04-estructura-redis/) | Patrones de claves, tipos `HASH`/`STRING`, políticas `TTL`, comandos (`redis_seed.redis`), LaTeX y PDF. |
| **5. Infraestructura y Evidencia** | [05-infraestructura-evidencia/](./05-infraestructura-evidencia/) | Guía de despliegue en AWS (3 instancias EC2), `docker-compose.yml`, plantilla LaTeX/PDF y carpeta `evidencias/`. |

- Documento consolidado en Markdown: [diseno_arquitectura_y_datos.md](./diseno_arquitectura_y_datos.md)

> **Seguridad:** Todas las llaves privadas (`*.pem`, `*.key`) y archivos `.env` están excluidos en `.gitignore`.

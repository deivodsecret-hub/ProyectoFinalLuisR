# 05 — Infraestructura y Evidencia de Funcionamiento

- [05_infraestructura_evidencia.pdf](./05_infraestructura_evidencia.pdf) — Documento compilado y espacios para capturas.
- [05_infraestructura_evidencia.tex](./05_infraestructura_evidencia.tex) — Fuente LaTeX.
- [docker-compose.yml](./docker-compose.yml) — Orquestación local de PostgreSQL, MongoDB y Redis.
- `evidencias/` — Carpeta destinada a las capturas de funcionamiento (EC2 / `psql` / `mongosh` / `redis-cli`).

## Despliegue en AWS (3 instancias EC2 Ubuntu 24.04 LTS)

| Instancia | Motor | Puerto interno (VPC) | Script de carga |
|---|---|---|---|
| `ec2-postgres-ordenes` | PostgreSQL 16 | `5432/TCP` | `../02-modelo-postgresql/postgres_init.sql` |
| `ec2-mongo-catalogo` | MongoDB 8.0 | `27017/TCP` | `../03-modelo-mongodb/mongo_init.js` |
| `ec2-redis-carrito` | Redis 7 | `6379/TCP` | `../04-estructura-redis/redis_seed.redis` |

> Restringe `22/TCP` a tu IP y los puertos de base de datos al CIDR privado de tu VPC (`172.31.0.0/16`).

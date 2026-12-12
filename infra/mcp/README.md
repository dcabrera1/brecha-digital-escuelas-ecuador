# Servidor MCP de Postgres (solo lectura) · opcional +4

Permite que un asistente consulte `oro` (la copia en Postgres) sin poder modificarla. Esto es un ejemplo: **no** se instala
nada ni se escribe en `.claude/` ni en la configuración MCP del usuario. Quien lo adopte copia el bloque de `mcp.example.json`
a su propia configuración (por ejemplo, un `.mcp.json` local sin versionar).

## Servidor elegido
`@modelcontextprotocol/server-postgres` (servidor de referencia del proyecto Model Context Protocol; se lanza con `npx`).
Abre cada consulta en una transacción de solo lectura y expone el esquema de las tablas.
**Pendiente de verificar al instalar:** ese paquete figura como archivado/obsoleto; confirmar en npm que sigue disponible
y, si no, elegir otro servidor de Postgres. No se adivina otro nombre aquí.

## Seguridad en dos capas
1. El rol `lector` solo tiene `SELECT` sobre el esquema `oro` y `default_transaction_read_only = on`
   (`infra/postgres/init/sql/01_lector.sql`). Aunque el servidor MCP permitiera escribir, Postgres lo rechazaría.
2. La URL de conexión no se escribe en el JSON: va en la variable de entorno `PF_MCP_POSTGRES_URL`.

```powershell
# Con la contraseña del lector de infra/.env (no pegarla en ningún archivo versionado)
$env:PF_MCP_POSTGRES_URL = "postgresql://lector:<contrasena-del-lector>@localhost:25433/brecha"
```
El cliente MCP debe expandir `${PF_MCP_POSTGRES_URL}` (Claude Code lo hace en `.mcp.json`).

## Prueba (con el stack arriba y oro publicado)
Pedir al asistente `SELECT count(*) FROM oro.hecho_escuela_anio` (debe responder) y luego `DELETE FROM oro.dim_canton`
(debe fallar). Anotar ambos resultados en el reporte de verificación.

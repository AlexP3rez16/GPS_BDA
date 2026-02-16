# Mini GPS Demo (Flask + Postgres)

Sistema mínimo para ingestar puntos GPS, guardarlos en Postgres con columnas normalizadas + payload crudo (`JSONB`), y consultarlos por dispositivo.

## Requisitos

- Python 3.11+
- PostgreSQL 13+

## 1) Crear y activar venv

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 2) Instalar dependencias

```bash
pip install -r requirements.txt
```

## 3) Configurar variables de entorno

```bash
cp .env.example .env
# Edita .env con tu DATABASE_URL y API_TOKEN
```

Variables importantes:

- `DATABASE_URL`
- `API_TOKEN`
- `PORT` (default: `5000`)

## 4) Crear base y ejecutar schema

Ejemplo con psql:

```bash
createdb gps_demo
psql "$DATABASE_URL" -f schema.sql
```

Si `createdb` falla, crea la base manualmente y luego ejecuta el `schema.sql`.

## 5) Correr API Flask

```bash
python app.py
```

Health check:

```bash
curl http://127.0.0.1:5000/health
```

Vista web de consulta (latest/range):

```bash
open http://127.0.0.1:5000/demo
```

## 6) Correr simulador GPS

En otra terminal (con el mismo venv activo):

```bash
python gps_client.py
```

Por defecto envía un punto cada 2 segundos a:

- `API_URL=http://127.0.0.1:5000/api/v1/gps/ingest`

y genera variaciones cerca de Monterrey (`25.6866`, `-100.3161`).

## Ejemplos curl

### Ingest manual

```bash
curl -X POST "http://127.0.0.1:5000/api/v1/gps/ingest" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $API_TOKEN" \
  -d '{
    "device_id": "iphone-01",
    "sent_at": "2026-02-16T20:00:00Z",
    "location": {
      "lat": 25.6866,
      "lon": -100.3161,
      "hacc_m": 5.2,
      "alt_m": 521.0,
      "vacc_m": 8.0,
      "speed_mps": 0.5,
      "course_deg": 180.0,
      "loc_ts": "2026-02-16T20:00:00Z"
    },
    "meta": {
      "battery": 92,
      "os": "iOS"
    }
  }'
```

### Latest por device_id

```bash
curl "http://127.0.0.1:5000/api/v1/gps/latest?device_id=iphone-01" \
  -H "Authorization: Bearer $API_TOKEN"
```

### Range por ventana de tiempo

```bash
curl "http://127.0.0.1:5000/api/v1/gps/range?device_id=iphone-01&from=2026-02-16T19:00:00Z&to=2026-02-16T21:00:00Z&limit=100" \
  -H "Authorization: Bearer $API_TOKEN"
```

## Endpoints

- `GET /health` -> `{ "ok": true }`
- `POST /api/v1/gps/ingest` (Bearer token)
- `GET /api/v1/gps/latest?device_id=...` (Bearer token)
- `GET /api/v1/gps/range?device_id=...&from=...&to=...&limit=...` (Bearer token)

## Notas de validación / errores

- Retorna `401` si falta token o token incorrecto.
- Retorna `400` si el JSON es inválido o faltan campos requeridos.
- Retorna `404` si no hay datos para el `device_id` en `/latest`.
- Acepta timestamps ISO-8601 y el sufijo `Z`.
# GPS_BDA

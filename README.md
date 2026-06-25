# GMB Lead Finder

Herramienta para clasificar fichas de Google My Business y generar leads. Clasifica negocios en 🔴 mal optimizados, 🟡 mejorables y 🟢 bien optimizados usando datos de Apify.

## Requisitos

- Python 3.12+
- Ubuntu/Debian: `sudo apt install python3.12-venv` (solo la primera vez)

## Instalación

```bash
# 1. Clonar el repo
git clone https://github.com/Jsoriano99/gmb-lead-finder.git
cd gmb-lead-finder

# 2. Crear entorno virtual
python3 -m venv .venv
source .venv/bin/activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar
streamlit run src/ui/main.py
```

## Uso

1. Sacá datos de Apify con el actor **Web Harvester — Google Maps Scraper**
   - URL: https://apify.com/web.harvester/google-maps-scraper
   - IMPORTANTE: activá `enableEmails: true` en el input JSON
   - Exportá el resultado como JSON

2. Cargá el JSON en la app
3. Seleccioná el rubro (Inmigración / Genérico)
4. Explorá los resultados en el dashboard
5. Exportá a CSV o Excel

## Estructura

| Archivo | Función |
|---------|---------|
| `src/models.py` | Modelos de datos |
| `src/parser.py` | Parseo JSON de Apify |
| `src/classifier.py` | Nivel 1: filtros eliminatorios 🔴 |
| `src/scorer.py` | Nivel 2: scoring acumulativo 🟡🟢 |
| `src/rules/` | Reglas por rubro (abogados extranjería) |
| `src/ui/main.py` | Dashboard Streamlit |
| `src/export.py` | Export CSV / Excel |
| `data/sample/` | Datos de ejemplo para probar |

## Probar sin Apify

Cargá `data/sample/sample_listings.json` en la app para ver cómo funciona.

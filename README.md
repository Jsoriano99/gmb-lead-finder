# GMB Lead Finder

Panel en Python que analiza fichas de Google My Business y señala qué negocios necesitan mejorar la suya. Parte de un JSON exportado de Apify, valida los datos, descarta las fichas que no cumplen los requisitos y puntúa el resto de 0 a 100.

![Resumen del panel con los datos de ejemplo](docs/panel.png)

## Cómo clasifica

1. **Validación.** Aparta las fichas con datos incompletos o incorrectos y explica el motivo.
2. **Filtros.** El sector genérico tiene dos filtros eliminatorios y el de abogados de extranjería, cuatro. Si una ficha no pasa alguno, queda como descartada (🔴).
3. **Puntuación.** Siete criterios que suman 100 puntos. Con 40 o más, la ficha está optimizada (🟢). Con menos, es mejorable (🟡).

| Criterio | Puntos |
|---|---|
| Reseñas | 25 |
| Respuestas del propietario | 20 |
| Fotos | 15 |
| Datos estructurados | 15 |
| Dirección | 10 |
| CMS y analítica | 10 |
| Redes sociales | 5 |

Los pesos y los umbrales están en `src/config.py`. El panel muestra el desglose de cada ficha, para que cualquier puntuación se pueda revisar.

## Probarlo

Necesitas Python 3.12 o superior.

```bash
git clone https://github.com/Jsoriano99/gmb-lead-finder.git
cd gmb-lead-finder
python3 -m venv .venv
source .venv/bin/activate   # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run src/ui/main.py
```

Carga `data/sample/sample_listings.json` en la barra lateral. Son 15 negocios inventados. Después puedes filtrar la tabla, ver el detalle de cada ficha y exportar el resultado a CSV o Excel.

Para usar datos propios, exporta en JSON el resultado del actor [Google Maps Scraper de Web Harvester](https://apify.com/web.harvester/google-maps-scraper) de Apify.

## Tests

```bash
pytest
```

## Estructura

| Ruta | Función |
|---|---|
| `src/parser.py` | Lee y limpia el JSON |
| `src/validator.py` | Comprueba la calidad de cada ficha |
| `src/classifier.py` | Aplica los filtros eliminatorios |
| `src/scorer.py` | Calcula la puntuación |
| `src/rules/` | Reglas por sector: genérico y abogados de extranjería |
| `src/export.py` | Prepara la tabla y la exportación |
| `src/ui/` | Panel en Streamlit |

## Limitaciones

- `src/enricher.py` completa los datos de una ficha visitando su web. Tiene tests, pero todavía no está conectado al panel.
- Solo se ha preparado para el formato de exportación de Web Harvester.

# scraper

> Armá un dataset **fall / not_fall** en dos pasos: descargás fotos de personas en distintas situaciones y **vos** las etiquetás en una interfaz web.

Sin GPU, sin modelos de IA. Solo APIs de stock (Pexels, Pixabay, Shutterstock) y tu criterio al etiquetar.

**Meta por defecto:** 200 imágenes en `inbox` (sin clase asignada).

---

## ¿Cómo funciona?

La idea es simple:

1. **Scrape** — el script baja fotos de personas (caminando, caídas, hospital, calle, etc.) y las guarda en `dataset/inbox/` **sin etiqueta**.
2. **Etiquetar** — abrís una página en el navegador y marcás cada foto como `fall` o `not_fall`.
3. **Listo** — las imágenes etiquetadas quedan en `dataset/fall/` y `dataset/not_fall/` con metadata de trazabilidad.

```mermaid
flowchart LR
    A[queries/people.txt] --> B[scrape.py]
    B --> C[dataset/inbox]
    C --> D[label.py]
    D --> E[dataset/fall]
    D --> F[dataset/not_fall]
```

---

## Empezar en 5 minutos

### 1. Instalar

```bash
git clone https://github.com/guallinton/scraper.git
cd scraper
pip install -r requirements.txt
```

### 2. Configurar API keys

```bash
copy .env.example .env    # Windows
# cp .env.example .env    # Linux / Mac
```

Editá `.env` con al menos **una** key (Pexels alcanza para probar):

| Variable | Dónde obtenerla |
| -------- | --------------- |
| `PEXELS_API_KEY` | [pexels.com/api](https://www.pexels.com/api/) |
| `PIXABAY_API_KEY` | [pixabay.com/api/docs](https://pixabay.com/api/docs/) |
| `SHUTTERSTOCK_KEY` + `SECRET` | [developers.shutterstock.com](https://www.shutterstock.com/account/developers/apps) (pago) |

### 3. Descargar imágenes

```bash
python scrape.py
```

Esto baja **200 fotos** a `dataset/inbox/`. Las búsquedas salen de `queries/people.txt` en **orden aleatorio** para mezclar caídas, gente caminando y otras situaciones.

### 4. Etiquetar

```bash
python label.py
```

Se abre **http://127.0.0.1:8765/** en el navegador.

| Tecla | Acción |
| ----- | ------ |
| **F** | **Fall** — persona caída o en el piso |
| **N** | **Not fall** — de pie, caminando, postura normal |
| **S** | **Saltar** — dejar en inbox para después |
| **D** | **Borrar** — descartar la imagen |

### 5. Ver progreso

```bash
python stats.py
```

---

## Comandos útiles

### Todo en uno (`run.py`)

```bash
python run.py check
python run.py scrape
python run.py label
python run.py package
python run.py stats
python run.py all          # scrape + guia para etiquetar
```

### Descargar (`scrape.py`)

```bash
python scrape.py                        # 200 imgs → inbox (default)
python scrape.py --target 100           # otra cantidad
python scrape.py --provider pexels      # solo un proveedor
python scrape.py --no-shuffle           # orden fijo del archivo
python scrape.py --query "person walking"   # una búsqueda puntual
```

Usa todos los proveedores que tengas configurados en `.env`. Si solo tenés Pexels, funciona igual.

### Etiquetar (`label.py`)

```bash
python label.py                 # puerto 8765, abre el navegador
python label.py --port 9000     # otro puerto
python label.py --no-browser    # no abrir navegador automáticamente
```

### Revisar y corregir (`review.py`)

Por si querés ajustar algo después de etiquetar:

```bash
python review.py open fall              # abrir carpeta en el explorador
python review.py move fall not_fall img.jpg   # corregir etiqueta
python review.py delete fall img.jpg          # borrar
python review.py sync                         # actualizar metadata.csv
```

### Empaquetar backup

```bash
python package.py
# o
python run.py package
```

Genera `dataset.rar` con `fall/`, `not_fall/`, `metadata.csv` y hashes MD5. Requiere WinRAR instalado.

---

## Personalizar búsquedas

Editá **`queries/people.txt`** — una búsqueda por línea. Incluí de todo: caídas, gente caminando, hospital, calle, etc. El scrape **no etiqueta**; solo juntás variedad y clasificás vos.

```text
# Caidas
elderly man fell on floor
person unconscious on pavement

# Normal
people walking street
person standing office
```

Las líneas con `#` son comentarios. Por defecto el orden se **mezcla al azar** en cada ejecución.

---

## Estructura del proyecto

```
scraper/
├── run.py              # CLI unificado (check, scrape, label, package)
├── scrape.py           # Descarga -> dataset/inbox/
├── label.py            # Interfaz web de etiquetado
├── labeling.py         # Logica fall / not_fall / skip / delete
├── providers.py        # Credenciales de APIs
├── image_sources.py    # Pexels, Pixabay, Shutterstock
├── download.py         # Validacion y guardado
├── storage.py          # metadata.csv + hashes MD5
├── review.py           # Correcciones posteriores
├── stats.py            # Conteos
├── package.py          # dataset/ -> dataset.rar
├── config.py           # SCRAPE_TARGET, rutas, etc.
├── queries/
│   └── people.txt      # Busquedas (sin etiqueta previa)
└── dataset/
    ├── inbox/
    ├── fall/
    ├── not_fall/
    ├── metadata.csv
    └── .hashes.json
```

---

## Metadata y trazabilidad

Cada imagen queda registrada en `metadata.csv`:

| Campo | Descripción |
| ----- | ----------- |
| `filename` | Nombre del archivo |
| `label` | `pending`, `fall` o `not_fall` |
| `source` | `pexels`, `pixabay` o `shutterstock` |
| `query` | Búsqueda que la encontró |
| `url` | URL original en el proveedor |
| `date` | Fecha UTC de descarga |

Los hashes en `.hashes.json` evitan duplicados si volvés a scrapear.

---

## Configuración (`config.py`)

| Parámetro | Default | Descripción |
| --------- | ------- | ----------- |
| `SCRAPE_TARGET` | 200 | Imágenes a juntar en inbox |
| `SCRAPE_MAX_PER_QUERY` | 30 | Máximo por búsqueda por vuelta |
| `JPEG_QUALITY` | 85 | Calidad al guardar |

En `.env`:

```env
SCRAPE_VERIFY_SSL=false   # usar si falla SSL en Windows
```

---

## Consejos

1. **Mezclá búsquedas variadas** en `people.txt` — caídas y postura normal — y dejá que el orden aleatorio reparta bien.
2. **Etiquetá con calma** — una foto mal clasificada afecta más que tener pocas fotos.
3. **Usá S (saltar)** si no estás seguro; podés volver después.
4. **Más de un proveedor** en `.env` da más variedad (Pexels + Pixabay es buen combo gratis).
5. **Antes de entrenar**, corré `python stats.py` y revisá que `fall` y `not_fall` estén balanceados.

---

## Requisitos

- Python 3.10+
- WinRAR (opcional, solo para `dataset.rar`)

```bash
pip install -r requirements.txt
```

Dependencias: `Pillow`, `tqdm`, `requests`, `python-dotenv`.

---

## Licencia

Proyecto de uso personal/educacional para construcción de datasets de detección de caídas.

Las imágenes de **Pexels**, **Pixabay** y **Shutterstock** siguen las licencias de cada proveedor.

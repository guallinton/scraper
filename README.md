# Fall Detection Dataset

Herramienta liviana para construir un dataset de clasificación binaria de caídas a partir de **frames de video CCTV** (YouTube, streams o archivos locales).

- **Clase `fall`** — persona caída o acostada en el piso
- **Clase `not_fall`** — persona de pie, caminando o en postura normal

**Objetivo por defecto:** 300 imágenes (150 por clase).

Sin GPU ni modelos de IA en la captura: solo OpenCV + yt-dlp.

---

## Requisitos

- Python 3.10+
- CPU normal (~200 MB RAM por video)
- **WinRAR** (solo para generar `dataset.rar` al terminar el modo interactivo)

```bash
pip install -r requirements.txt
```

Dependencias Python: `opencv-python`, `yt-dlp`, `Pillow`, `tqdm`.

WinRAR se detecta automáticamente en `C:\Program Files\WinRAR\Rar.exe` o en el `PATH`.

---

## Uso — captura CCTV

### 1. Modo interactivo (recomendado para compilaciones)

Un mismo video puede tener caídas **y** tramos normales. En modo auto con `--label fall` todo se guarda como caída — por eso falla en compilaciones.

Abrís el video y etiquetás **frame a frame**:

```bash
python capture.py --interactive --video "https://www.youtube.com/watch?v=fpQ2iHnHRxQ"
```


| Tecla       | Acción                               |
| ----------- | ------------------------------------ |
| **F**       | Guardar frame en `dataset/fall/`     |
| **N**       | Guardar frame en `dataset/not_fall/` |
| **D / A**   | Avanzar / retroceder 1 s             |
| **Espacio** | Saltar 2 s (sin guardar)             |
| **Q**       | Salir                                |


Solo se guarda lo que etiquetás con **F** o **N**. Ideal para compilaciones CCTV.

Al salir con **Q** (o al llegar al final del video), el pipeline guarda metadata y genera `dataset.rar` automáticamente. Ver [Empaquetado (`dataset.rar`)](#empaquetado-datasetrar).

### 2. Modo automático (solo con segmentos de tiempo)

**No uses auto en el video completo** si mezcla caídas y gente caminando.

Definí tramos en `videos/fall.txt` y `videos/not_fall.txt`:

```text
# URL inicio_seg fin_seg
https://www.youtube.com/watch?v=fpQ2iHnHRxQ 120 150
https://www.youtube.com/watch?v=fpQ2iHnHRxQ 0 119
```

```bash
python capture.py --label fall --auto --target 50 --interval 2
python capture.py --label not_fall --auto --target 50 --interval 2
```

### 3. Un solo video con recorte CLI

```bash
python capture.py --label fall --video "https://www.youtube.com/watch?v=..." --start 120 --end 150 --interval 1
python capture.py --label not_fall --video "https://www.youtube.com/watch?v=..." --start 0 --end 119 --interval 2
```

---

## Dónde conseguir videos


| Clase        | Qué buscar en YouTube                                                       |
| ------------ | --------------------------------------------------------------------------- |
| **fall**     | `cctv fall detection`, `surveillance fall compilation`, `elderly fall cctv` |
| **not_fall** | `cctv people walking`, `surveillance hallway`, `office camera live`         |


También podés usar archivos `.mp4` locales (datasets UR Fall, Le2i, etc.) apuntando la ruta en `videos/fall.txt`.

Los videos de YouTube se cachean en `videos/cache/` para no volver a descargarlos.

---

## Revisar y limpiar

```bash
python review.py open fall       # abrir carpeta en el explorador
# borrá las incorrectas, o movelas a la otra clase:
python review.py move fall not_fall fall_0010.jpg fall_0011.jpg
python review.py sync            # actualizar metadata.csv y hashes
python stats.py                  # contar imágenes
```

Para volver a capturar lo que falte:

```bash
python capture.py --label fall --auto
```

---

## Empaquetado (`dataset.rar`)

Cada vez que **termina una sesión de etiquetado interactivo**, se crea (o reemplaza) `dataset.rar` en la raíz del proyecto. Sirve como backup portable del dataset completo con trazabilidad.

### Cuándo se genera

| Modo | ¿Genera `dataset.rar`? |
| ---- | ---------------------- |
| `--interactive` | **Sí** — al salir con **Q** o al final del video |
| `--auto` / `--video` | No |

### Empaquetar manualmente

```bash
python -c "from package import package_dataset; print(package_dataset())"
```

Útil después de `review.py sync` o `review.py move` si querés un RAR actualizado sin volver a etiquetar.

### Contenido del archivo

Dentro del RAR la estructura es:

```
dataset/
├── fall/              # imágenes clase caída
├── not_fall/          # imágenes clase normal
├── metadata.csv       # trazabilidad por imagen
├── .hashes.json       # MD5 de cada imagen (deduplicación)
└── pack_info.json     # resumen de este empaquetado
```

### Trazabilidad

Con estos archivos podés rastrear cada imagen hasta su origen:

| Archivo | Qué aporta |
| ------- | ---------- |
| `metadata.csv` | Por imagen: clase, fuente (`cctv`), URL del video, ruta del mp4 cacheado, fecha UTC de captura |
| `.hashes.json` | Lista de MD5 — detectar duplicados o verificar integridad tras copiar/descomprimir |
| `pack_info.json` | Snapshot del empaquetado: timestamp UTC, conteo por clase, total de filas CSV y hashes |

Ejemplo de `pack_info.json`:

```json
{
  "packaged_at": "2026-06-14T21:11:00+00:00",
  "images": { "fall": 430, "not_fall": 554 },
  "total_images": 984,
  "metadata_rows": 984,
  "hash_count": 984
}
```

### Comportamiento

- **Sobrescribe** el `dataset.rar` anterior en cada empaquetado (siempre refleja el estado actual de `dataset/`).
- Si WinRAR no está instalado, la captura interactiva **igual funciona**; solo verás una advertencia y no se crea el RAR.
- El RAR **no incluye** videos de `videos/cache/` — solo el dataset etiquetado y su metadata.

---

## Estructura

```
scraper/
├── capture.py       # Captura frames CCTV
├── config.py        # Objetivo, intervalo, resolución máx.
├── download.py      # Validación y guardado de imágenes
├── storage.py       # Hashes MD5 + metadata.csv
├── review.py        # Limpiar / sincronizar dataset
├── stats.py         # Estadísticas
├── package.py       # Empaqueta dataset/ → dataset.rar
├── dataset.rar      # Generado al terminar modo interactivo
├── videos/
│   ├── fall.txt     # URLs o rutas .mp4 para caídas
│   ├── not_fall.txt # URLs o rutas para postura normal
│   └── cache/       # Videos descargados (YouTube)
└── dataset/
    ├── fall/
    ├── not_fall/
    ├── metadata.csv
    ├── .hashes.json
    └── pack_info.json
```

---

## metadata.csv


| Campo    | Descripción         |
| -------- | ------------------- |
| filename | Nombre del archivo  |
| label    | `fall` o `not_fall` |
| source   | `cctv` o `manual`   |
| query    | URL del video usado |
| url      | URL original        |
| date     | Fecha UTC           |


---

## Configuración (`config.py`)


| Parámetro            | Default | Descripción                       |
| -------------------- | ------- | --------------------------------- |
| `TARGET`             | 150     | Imágenes por clase                |
| `FRAME_INTERVAL`     | 2.0     | Segundos entre frames (modo auto) |
| `CAPTURE_MAX_WIDTH`  | 1280    | Ancho máximo al guardar           |
| `CAPTURE_MAX_HEIGHT` | 720     | Alto máximo al guardar            |


---

## Tips

1. **Compilaciones CCTV:** usá `--interactive` (F/N por frame). No `--label fall` en auto sin `--start`/`--end`.
2. **`fall` auto:** solo en tramos donde ya viste la caída (`URL 120 150` en `videos/fall.txt`).
3. **`not_fall` auto:** tramos de gente caminando/de pie del mismo u otro video.
4. Si ya guardaste mal: `python review.py move fall not_fall archivo.jpg` o borrá y empezá de cero.
5. Revisá con `review.py open fall` antes de entrenar.
6. Después de limpiar el dataset con `review.py`, empaquetá de nuevo con `python -c "from package import package_dataset; package_dataset()"` para actualizar `dataset.rar`.


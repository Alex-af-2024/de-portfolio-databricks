## Cómo generar los datos sintéticos

Requisitos: Python 3.10+

    cd 01-lakehouse-creditos-auto
    python -m venv ..\.venv
    ..\.venv\Scripts\activate
    pip install faker
    cd generador
    python generar_datos.py --lote 1
    python generar_datos.py --lote 2

Los archivos quedan en `data/` (excluida de Git). La semilla es fija por lote:
el mismo comando genera siempre los mismos datos.
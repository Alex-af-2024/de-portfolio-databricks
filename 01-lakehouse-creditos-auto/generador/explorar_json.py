"""
explorar_json.py — Semana 1, Día 2
Explora cotizaciones_loteNN.json (JSON Lines) SIN Spark, solo con Python estándar.

Objetivos:
  1. Ver que el archivo es JSON Lines (1 objeto por línea).
  2. Ver la estructura anidada de `detalle` (cliente, vehiculo, financiamiento, seguros).
  3. "Aplanar" una cotización (lo que en silver haremos con columnas detalle.x.y).
  4. "Explotar" la lista `seguros` (lo que en silver haremos con explode()).
  5. Detectar los 5 errores que inyectó ensuciar() -> borrador de las reglas de silver.

Uso (desde la carpeta generador\\, con el .venv activo):
  python explorar_json.py --lote 1
"""

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

from generar_datos import calcular_dv   # reutilizamos el algoritmo módulo 11

CARPETA_DATA = Path(__file__).resolve().parent.parent / "data"


def titulo(texto: str) -> None:
    print("\n" + "=" * 70 + f"\n{texto}\n" + "=" * 70)


# ---------------------------------------------------------------------------
# 1. JSON Lines: cada línea es un JSON completo e independiente
# ---------------------------------------------------------------------------
def leer_json_lines(ruta: Path) -> list[dict]:
    registros = []
    with ruta.open(encoding="utf-8") as f:
        for n_linea, linea in enumerate(f, start=1):
            linea = linea.strip()
            if not linea:
                continue
            try:
                registros.append(json.loads(linea))     # se parsea LÍNEA a LÍNEA
            except json.JSONDecodeError as e:
                # Una línea mala no rompe el archivo: se reporta y se sigue
                print(f"  Línea {n_linea} corrupta: {e}")
    return registros


# ---------------------------------------------------------------------------
# 3. Aplanar: detalle.vehiculo.marca -> columna "vehiculo_marca"
#    Equivale en T-SQL a JSON_VALUE(detalle, '$.vehiculo.marca')
# ---------------------------------------------------------------------------
def aplanar(cot: dict) -> dict:
    d = cot["detalle"]
    return {
        "id_cotizacion": cot["id_cotizacion"],
        "fecha_cotizacion": cot["fecha_cotizacion"],
        "canal": cot["canal"],
        "cliente_rut": d["cliente"]["rut"],
        "vehiculo_marca": d["vehiculo"]["marca"],
        "vehiculo_modelo": d["vehiculo"]["modelo"],
        "vehiculo_precio": d["vehiculo"]["precio"],
        "fin_pie": d["financiamiento"]["pie"],
        "fin_monto_solicitado": d["financiamiento"]["monto_solicitado"],
        "fin_plazo_meses": d["financiamiento"]["plazo_meses"],
        "cant_seguros": len(d["seguros"]),
    }


# ---------------------------------------------------------------------------
# 4. Explotar: 1 cotización con N seguros -> N filas (cotización, seguro)
#    Equivale en T-SQL a CROSS APPLY OPENJSON(detalle, '$.seguros')
# ---------------------------------------------------------------------------
def explotar_seguros(cotizaciones: list[dict]) -> list[dict]:
    filas = []
    for c in cotizaciones:
        for s in c["detalle"]["seguros"]:            # 0 seguros -> 0 filas (se "pierde")
            filas.append({"id_cotizacion": c["id_cotizacion"],
                          "tipo": s["tipo"], "prima_mensual": s["prima_mensual"]})
    return filas


# ---------------------------------------------------------------------------
# 5. Reglas de calidad (borrador de lo que irá a silver.rechazos)
# ---------------------------------------------------------------------------
def rut_valido(rut: str) -> bool:
    numero, dv = rut.split("-")
    return calcular_dv(int(numero)) == dv.upper()


def fecha_valida(texto: str) -> bool:
    try:
        date.fromisoformat(texto)        # solo acepta yyyy-mm-dd real
        return True
    except ValueError:
        return False


def validar(cotizaciones: list[dict]) -> Counter:
    errores = Counter()
    ejemplos = {}
    conteo_ids = Counter(c["id_cotizacion"] for c in cotizaciones)

    for c in cotizaciones:
        d = c["detalle"]
        reglas = {
            "RUT_INVALIDO": not rut_valido(d["cliente"]["rut"]),
            "MONTO_NEGATIVO": d["financiamiento"]["monto_solicitado"] < 0,
            "FECHA_INVALIDA": not fecha_valida(c["fecha_cotizacion"]),
            "MARCA_NULA": d["vehiculo"]["marca"] is None,
        }
        for nombre, falla in reglas.items():
            if falla:
                errores[nombre] += 1
                ejemplos.setdefault(nombre, c)

    # Duplicados: ids que aparecen más de una vez (como GROUP BY ... HAVING COUNT(*) > 1)
    ids_dup = [i for i, n in conteo_ids.items() if n > 1]
    errores["DUPLICADO (ids repetidos)"] = len(ids_dup)

    titulo("5. Errores detectados")
    for nombre, n in errores.items():
        print(f"  {nombre:<28} {n}")

    titulo("   Un ejemplo de cada error")
    print(f"  RUT_INVALIDO   -> {ejemplos['RUT_INVALIDO']['detalle']['cliente']['rut']}")
    print(f"  MONTO_NEGATIVO -> {ejemplos['MONTO_NEGATIVO']['detalle']['financiamiento']['monto_solicitado']:,}")
    fechas_malas = sorted({c['fecha_cotizacion'] for c in cotizaciones
                           if not fecha_valida(c['fecha_cotizacion'])})
    con_barra = [f for f in fechas_malas if "/" in f][:2]      # formato dd/mm/yyyy
    mes_13 = [f for f in fechas_malas if "-13-" in f][:2]      # fecha imposible
    print(f"  FECHA_INVALIDA -> {con_barra + mes_13}")
    print(f"  MARCA_NULA     -> {ejemplos['MARCA_NULA']['detalle']['vehiculo']}")
    print(f"  DUPLICADO      -> {ids_dup[:3]}")

    # Matiz: un duplicado puede ser copia de un registro que YA estaba sucio
    sucios_y_dup = sum(1 for i in ids_dup
                       if any(c["id_cotizacion"] == i and (
                           not rut_valido(c["detalle"]["cliente"]["rut"])
                           or c["detalle"]["financiamiento"]["monto_solicitado"] < 0
                           or not fecha_valida(c["fecha_cotizacion"])
                           or c["detalle"]["vehiculo"]["marca"] is None)
                           for c in cotizaciones))
    print(f"\n  Duplicados que además traen otro error: {sucios_y_dup}")
    return errores


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lote", type=int, default=1)
    args = parser.parse_args()
    ruta = CARPETA_DATA / f"cotizaciones_lote{args.lote:02d}.json"

    titulo(f"1. JSON Lines: primeras 2 líneas CRUDAS de {ruta.name}")
    with ruta.open(encoding="utf-8") as f:
        for _ in range(2):
            print("  " + f.readline()[:150] + "...")

    cotizaciones = leer_json_lines(ruta)
    print(f"\n  Total de líneas leídas: {len(cotizaciones)}")

    titulo("2. Estructura anidada de UNA cotización (indentada)")
    ejemplo = next(c for c in cotizaciones if len(c["detalle"]["seguros"]) >= 2)
    print(json.dumps(ejemplo, indent=2, ensure_ascii=False))

    titulo("3. La misma cotización APLANADA (1 fila, columnas)")
    for k, v in aplanar(ejemplo).items():
        print(f"  {k:<22} {v}")

    titulo("4. Lista `seguros` EXPLOTADA")
    filas = explotar_seguros(cotizaciones)
    print(f"  {len(cotizaciones)} cotizaciones -> {len(filas)} filas de seguros")
    dist = Counter(len(c["detalle"]["seguros"]) for c in cotizaciones)
    print(f"  Cotizaciones por cantidad de seguros: {dict(sorted(dist.items()))}")
    print(f"  Seguros por tipo: {dict(Counter(f['tipo'] for f in filas))}")

    validar(cotizaciones)


if __name__ == "__main__":
    main()
"""
generar_datos.py — Generador de datos SINTÉTICOS para el proyecto
"Lakehouse de créditos automotrices" (Databricks, arquitectura medallion).

Genera por lote:
  - data/cotizaciones_loteNN.json  -> JSON Lines (1 objeto JSON por línea), con campo `detalle` anidado
  - data/creditos_loteNN.csv       -> CSV plano

Inyecta 5 tipos de error a propósito (función ensuciar()) para que la capa
silver tenga algo que validar:
  1. DUPLICADO          -> la misma cotización aparece dos veces
  2. RUT_INVALIDO       -> dígito verificador incorrecto
  3. MONTO_NEGATIVO     -> monto solicitado < 0
  4. FECHA_INVALIDA     -> fecha con formato distinto (dd/mm/yyyy) o imposible
  5. MARCA_NULA         -> campo obligatorio detalle.vehiculo.marca en null

Uso:
  python generar_datos.py --lote 1
  python generar_datos.py --lote 2 --cantidad 800

Todo es inventado: no representa datos ni estructuras reales de ninguna empresa.
"""

import argparse
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker

# ---------------------------------------------------------------------------
# Configuración
# ---------------------------------------------------------------------------
CARPETA_DATA = Path(__file__).resolve().parent.parent / "data"   # ../data
PORC_ERROR = 0.04          # 4 % de registros por cada tipo de error
CANTIDAD_DEFECTO = 1000    # cotizaciones por lote

VEHICULOS = {
    "Toyota":    [("Yaris", 14_000_000), ("Corolla", 20_000_000), ("RAV4", 30_000_000)],
    "Chevrolet": [("Sail", 11_000_000), ("Tracker", 19_000_000), ("Silverado", 38_000_000)],
    "Hyundai":   [("Accent", 13_000_000), ("Tucson", 25_000_000), ("Santa Fe", 33_000_000)],
    "Kia":       [("Morning", 9_500_000), ("Rio", 12_500_000), ("Sportage", 24_000_000)],
    "Suzuki":    [("Swift", 11_500_000), ("Vitara", 18_000_000), ("Jimny", 21_000_000)],
    "Nissan":    [("Versa", 13_500_000), ("Kicks", 17_500_000), ("Navara", 29_000_000)],
    "MG":        [("ZS", 14_500_000), ("HS", 21_500_000)],
    "Peugeot":   [("208", 15_000_000), ("2008", 19_500_000), ("3008", 27_000_000)],
}
CANALES = ["DEALER", "WEB", "EJECUTIVO", "APP"]
TIPOS_SEGURO = [("DESGRAVAMEN", 0.0008), ("CESANTIA", 0.0010), ("AUTOMOTRIZ", 0.0030)]
ESTADOS_CREDITO = ["APROBADO", "RECHAZADO", "PENDIENTE"]

fake = Faker("es_CL")


# ---------------------------------------------------------------------------
# RUT chileno (sintético) con dígito verificador módulo 11
# ---------------------------------------------------------------------------
def calcular_dv(numero: int) -> str:
    """Calcula el dígito verificador de un RUT con el algoritmo módulo 11."""
    suma, factor = 0, 2
    for digito in reversed(str(numero)):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    return {11: "0", 10: "K"}.get(resto, str(resto))


def generar_rut() -> str:
    numero = random.randint(5_000_000, 25_000_000)
    return f"{numero}-{calcular_dv(numero)}"


def rut_con_dv_malo(rut: str) -> str:
    """Devuelve el mismo número con un DV distinto al correcto."""
    numero, dv = rut.split("-")
    opciones = [d for d in "0123456789K" if d != dv]
    return f"{numero}-{random.choice(opciones)}"


# ---------------------------------------------------------------------------
# Generación de una cotización (registro anidado)
# ---------------------------------------------------------------------------
def generar_cotizacion(id_num: int, lote: int) -> dict:
    marca = random.choice(list(VEHICULOS))
    modelo, precio_base = random.choice(VEHICULOS[marca])
    precio = int(precio_base * random.uniform(0.95, 1.10))
    pie = int(precio * random.choice([0.2, 0.3, 0.4, 0.5]))
    monto_solicitado = precio - pie
    plazo = random.choice([12, 24, 36, 48, 60])

    # Fechas: cada lote cubre un mes distinto (lote 1 = oct-2026, lote 2 = nov-2026, ...)
    inicio_mes = date(2026, 9, 1) + timedelta(days=31 * lote)
    inicio_mes = inicio_mes.replace(day=1)
    fecha = inicio_mes + timedelta(days=random.randint(0, 27))

    # Lista de seguros (0 a 3) -> luego se usará explode en silver
    seguros = [
        {"tipo": tipo, "prima_mensual": int(monto_solicitado * factor)}
        for tipo, factor in random.sample(TIPOS_SEGURO, k=random.randint(0, 3))
    ]

    return {
        "id_cotizacion": f"COT-{id_num:07d}",
        "fecha_cotizacion": fecha.isoformat(),          # formato correcto: yyyy-mm-dd
        "canal": random.choice(CANALES),
        "detalle": {
            "cliente": {
                "rut": generar_rut(),
                "nombre": fake.name(),
                "comuna": fake.city(),
            },
            "vehiculo": {
                "marca": marca,
                "modelo": modelo,
                "anio": random.choice([2025, 2026, 2027]),
                "precio": precio,
            },
            "financiamiento": {
                "pie": pie,
                "monto_solicitado": monto_solicitado,
                "plazo_meses": plazo,
                "tasa_mensual": round(random.uniform(1.2, 2.4), 2),
            },
            "seguros": seguros,
        },
    }


def generar_credito(cot: dict, id_num: int) -> dict:
    """Crea el crédito asociado a una cotización (no todas las cotizaciones generan crédito)."""
    fin = cot["detalle"]["financiamiento"]
    estado = random.choices(ESTADOS_CREDITO, weights=[65, 20, 15])[0]
    fecha = date.fromisoformat(cot["fecha_cotizacion"]) + timedelta(days=random.randint(1, 5))
    return {
        "id_credito": f"CRE-{id_num:07d}",
        "id_cotizacion": cot["id_cotizacion"],
        "fecha_evaluacion": fecha.isoformat(),
        "estado": estado,
        "monto_aprobado": fin["monto_solicitado"] if estado == "APROBADO" else 0,
        "plazo_meses": fin["plazo_meses"],
        "tasa_mensual": fin["tasa_mensual"],
    }


# ---------------------------------------------------------------------------
# ensuciar(): inyecta los 5 tipos de error a propósito
# ---------------------------------------------------------------------------
def ensuciar(cotizaciones: list[dict]) -> tuple[list[dict], dict]:
    """Modifica una muestra de registros con errores conocidos y devuelve un resumen."""
    n = len(cotizaciones)
    k = max(1, int(n * PORC_ERROR))
    # Elegimos índices distintos para cada error (sin solaparse)
    indices = random.sample(range(n), k * 4)
    idx_rut, idx_monto, idx_fecha, idx_marca = (indices[i * k:(i + 1) * k] for i in range(4))

    for i in idx_rut:      # 2. RUT con DV incorrecto
        cli = cotizaciones[i]["detalle"]["cliente"]
        cli["rut"] = rut_con_dv_malo(cli["rut"])
    for i in idx_monto:    # 3. Monto negativo
        fin = cotizaciones[i]["detalle"]["financiamiento"]
        fin["monto_solicitado"] = -abs(fin["monto_solicitado"])
    for i in idx_fecha:    # 4. Fecha con formato distinto o imposible
        f = date.fromisoformat(cotizaciones[i]["fecha_cotizacion"])
        cotizaciones[i]["fecha_cotizacion"] = random.choice(
            [f.strftime("%d/%m/%Y"), f"{f.year}-13-{f.day:02d}"]
        )
    for i in idx_marca:    # 5. Campo obligatorio nulo
        cotizaciones[i]["detalle"]["vehiculo"]["marca"] = None

    # 1. Duplicados exactos: copiamos k registros al final del archivo
    duplicados = [json.loads(json.dumps(cotizaciones[i])) for i in random.sample(range(n), k)]
    cotizaciones.extend(duplicados)
    random.shuffle(cotizaciones)

    resumen = {"DUPLICADO": k, "RUT_INVALIDO": k, "MONTO_NEGATIVO": k,
               "FECHA_INVALIDA": k, "MARCA_NULA": k}
    return cotizaciones, resumen


# ---------------------------------------------------------------------------
# Escritura de archivos
# ---------------------------------------------------------------------------
def escribir_json_lines(registros: list[dict], ruta: Path) -> None:
    with ruta.open("w", encoding="utf-8") as f:
        for r in registros:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")   # 1 objeto por línea


def escribir_csv(registros: list[dict], ruta: Path) -> None:
    with ruta.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(registros[0].keys()))
        writer.writeheader()
        writer.writerows(registros)


def generar_lote_limpio(lote: int, cantidad: int) -> tuple[list[dict], list[dict]]:
    """Genera cotizaciones y créditos SIN errores. La semilla por lote hace que
    ejecutar dos veces dé exactamente los mismos datos (reproducibilidad)."""
    random.seed(lote)
    Faker.seed(lote)
    # IDs que no se pisan entre lotes: lote 1 = 1..1000, lote 2 = 100001.., etc.
    base_id = (lote - 1) * 100_000
    cotizaciones = [generar_cotizacion(base_id + i + 1, lote) for i in range(cantidad)]
    # ~70 % de las cotizaciones generan un crédito
    con_credito = [c for c in cotizaciones if random.random() < 0.70]
    creditos = [generar_credito(c, base_id + j + 1) for j, c in enumerate(con_credito)]
    return cotizaciones, creditos


# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="Genera un lote de datos sintéticos.")
    parser.add_argument("--lote", type=int, required=True, help="Número de lote (1, 2, 3...)")
    parser.add_argument("--cantidad", type=int, default=CANTIDAD_DEFECTO, help="Cotizaciones del lote")
    args = parser.parse_args()

    cotizaciones, creditos = generar_lote_limpio(args.lote, args.cantidad)

    # Desde el lote 2: reenviamos los créditos PENDIENTES del lote anterior con su
    # estado final (mismo id_credito) -> en la semana 3 el MERGE hará UPDATE de esas filas.
    actualizados = 0
    if args.lote > 1:
        cot_ant, cred_ant = generar_lote_limpio(args.lote - 1, args.cantidad)
        montos = {c["id_cotizacion"]: c["detalle"]["financiamiento"]["monto_solicitado"] for c in cot_ant}
        rng = random.Random(args.lote * 1000)
        for cr in cred_ant:
            if cr["estado"] == "PENDIENTE":
                cr["estado"] = rng.choice(["APROBADO", "RECHAZADO"])
                cr["monto_aprobado"] = montos[cr["id_cotizacion"]] if cr["estado"] == "APROBADO" else 0
                creditos.append(cr)
                actualizados += 1

    random.seed(args.lote + 500)   # semilla fija también para los errores
    cotizaciones, resumen = ensuciar(cotizaciones)

    CARPETA_DATA.mkdir(parents=True, exist_ok=True)
    ruta_json = CARPETA_DATA / f"cotizaciones_lote{args.lote:02d}.json"
    ruta_csv = CARPETA_DATA / f"creditos_lote{args.lote:02d}.csv"
    escribir_json_lines(cotizaciones, ruta_json)
    escribir_csv(creditos, ruta_csv)

    print(f"Lote {args.lote:02d} generado en {CARPETA_DATA}")
    print(f"  {ruta_json.name}: {len(cotizaciones)} líneas")
    print(f"  {ruta_csv.name}: {len(creditos)} filas ({actualizados} actualizaciones del lote anterior)")
    print("  Errores inyectados:", resumen)


if __name__ == "__main__":
    main()
    
    
#Generar datos posicionandose en directorio C:\de-portfolio-databricks\01-lakehouse-creditos-auto\generador\
#python generar_datos.py --lote 1
#python generar_datos.py --lote 2

#Datos generados se guardan en ruta de CARPETA_DATA que es carpeta data

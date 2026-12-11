-- =====================================================
-- Semana 1, Día 4: consultar el lote 1 directo desde el volume
-- =====================================================

-- 1) Ver qué hay en el volume (≈ dir de una carpeta)
LIST '/Volumes/credito_auto/landing/archivos/';

-- 2) JSON Lines: Spark infiere el esquema, incluido el struct anidado `detalle`
SELECT *
FROM json.`/Volumes/credito_auto/landing/archivos/cotizaciones_lote01.json`
LIMIT 10;

-- 3) Conteo: debe dar 1040 (1000 + 40 duplicados)
SELECT COUNT(*) AS total_lineas
FROM json.`/Volumes/credito_auto/landing/archivos/cotizaciones_lote01.json`;

-- 4) Navegar el anidado con punto (≈ JSON_VALUE(detalle,'$.vehiculo.marca'))
SELECT id_cotizacion,
       fecha_cotizacion,
       detalle.cliente.rut,
       detalle.vehiculo.marca,
       detalle.financiamiento.monto_solicitado,
       size(detalle.seguros) AS cant_seguros      -- largo del arreglo de seguros
FROM json.`/Volumes/credito_auto/landing/archivos/cotizaciones_lote01.json`
LIMIT 20;

-- 5) CSV: con csv.`...` el encabezado se lee como una fila más y las columnas
--    quedan como _c0, _c1... Por eso usamos read_files con header => true
SELECT *
FROM read_files(
  '/Volumes/credito_auto/landing/archivos/creditos_lote01.csv',
  format => 'csv',
  header => true
)
LIMIT 10;

-- 6) Conteo de créditos: debe dar 694
SELECT COUNT(*) AS total_creditos
FROM read_files(
  '/Volumes/credito_auto/landing/archivos/creditos_lote01.csv',
  format => 'csv',
  header => true
);
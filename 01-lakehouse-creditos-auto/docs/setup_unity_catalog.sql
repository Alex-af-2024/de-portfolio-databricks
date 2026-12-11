-- =====================================================
-- Setup Unity Catalog - Lakehouse de créditos automotrices
-- Semana 1, Día 3. Idempotente: se puede ejecutar varias veces.
-- =====================================================

-- 1) Catálogo (≈ CREATE DATABASE en SQL Server)
CREATE CATALOG IF NOT EXISTS credito_auto
COMMENT 'Lakehouse de créditos automotrices - datos sintéticos (proyecto portfolio)';

-- Fijar el catálogo activo (≈ USE credito_auto en T-SQL)
USE CATALOG credito_auto;

-- 2) Un esquema por capa del medallion
CREATE SCHEMA IF NOT EXISTS landing
COMMENT 'Zona de aterrizaje: archivos crudos tal como llegan del origen';

CREATE SCHEMA IF NOT EXISTS bronze
COMMENT 'Dato crudo en Delta + columnas de auditoría. No se modifica';

CREATE SCHEMA IF NOT EXISTS silver
COMMENT 'Dato limpio, tipado, deduplicado y validado. Incluye rechazos';

CREATE SCHEMA IF NOT EXISTS gold
COMMENT 'Tablas de negocio listas para el dashboard';

-- 3) Volume managed para los archivos JSON y CSV
CREATE VOLUME IF NOT EXISTS credito_auto.landing.archivos
COMMENT 'Archivos de origen: cotizaciones_loteNN.json y creditos_loteNN.csv';

-- 4) Verificación
SHOW SCHEMAS IN credito_auto;                   -- debe listar landing, bronze, silver, gold (+ default e information_schema)
SHOW VOLUMES IN credito_auto.landing;           -- debe listar archivos
DESCRIBE VOLUME credito_auto.landing.archivos;  -- muestra tipo MANAGED y su ruta


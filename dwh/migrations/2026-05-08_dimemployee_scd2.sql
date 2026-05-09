-- ============================================================
-- Migratie: SCD Type 2 op DimEmployee (DepartementKey)
-- Datum  : 2026-05-08
-- Risico : laag — enkel ALTER TABLE ADD COLUMN met defaults +
--          twee nieuwe indexen. Bestaande 433 rijen + 59705
--          FactEmployeeTravel-rijen blijven onaangeroerd.
-- ============================================================

USE DWH;
GO

SET XACT_ABORT ON;
BEGIN TRANSACTION;

-- 1. Kolommen toevoegen (idempotent)
IF COL_LENGTH('dbo.DimEmployee', 'ValidFrom') IS NULL
    ALTER TABLE dbo.DimEmployee
        ADD ValidFrom DATETIME2 NOT NULL
            CONSTRAINT DF_DimEmployee_ValidFrom DEFAULT ('1900-01-01');

IF COL_LENGTH('dbo.DimEmployee', 'ValidTo') IS NULL
    ALTER TABLE dbo.DimEmployee
        ADD ValidTo DATETIME2 NULL;

IF COL_LENGTH('dbo.DimEmployee', 'IsCurrent') IS NULL
    ALTER TABLE dbo.DimEmployee
        ADD IsCurrent BIT NOT NULL
            CONSTRAINT DF_DimEmployee_IsCurrent DEFAULT (1);

-- 2. Bestaande rijen markeren als geldig vanaf "altijd", nu actief.
--    DEFAULT vult dit al in voor nieuwe rijen; bestaande rijen kregen
--    de default-waarde bij ADD COLUMN ook al, dus deze UPDATE is een no-op
--    maar maakt de bedoeling expliciet.
UPDATE dbo.DimEmployee
   SET ValidFrom = ISNULL(ValidFrom, '1900-01-01'),
       ValidTo   = NULL,
       IsCurrent = 1
 WHERE IsCurrent IS NULL OR ValidFrom IS NULL;

-- 3. Filtered unique index: één "current" rij per EmployeeID
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'UX_DimEmployee_EmployeeID_Current'
                 AND object_id = OBJECT_ID('dbo.DimEmployee'))
    CREATE UNIQUE INDEX UX_DimEmployee_EmployeeID_Current
        ON dbo.DimEmployee(EmployeeID)
        WHERE IsCurrent = 1;

-- 4. Hulpindex voor SCD-lookup op fact-datum
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_DimEmployee_EmployeeID_Validity'
                 AND object_id = OBJECT_ID('dbo.DimEmployee'))
    CREATE INDEX IX_DimEmployee_EmployeeID_Validity
        ON dbo.DimEmployee(EmployeeID, ValidFrom, ValidTo)
        INCLUDE (EmployeeKey, DepartementKey);

-- 5. Sanity check — moet 433 + 0 + 433 + 0 (rij-aantallen, dupes) opleveren
DECLARE @total INT, @without_current INT, @current INT, @dupes INT;
SELECT @total = COUNT(*) FROM dbo.DimEmployee;
SELECT @without_current = COUNT(*) FROM dbo.DimEmployee WHERE IsCurrent = 0;
SELECT @current = COUNT(*) FROM dbo.DimEmployee WHERE IsCurrent = 1;
SELECT @dupes = COUNT(*) FROM (
    SELECT EmployeeID FROM dbo.DimEmployee WHERE IsCurrent = 1
    GROUP BY EmployeeID HAVING COUNT(*) > 1) x;

PRINT CONCAT('Totaal: ',          @total);
PRINT CONCAT('Niet-actief: ',     @without_current);
PRINT CONCAT('Actief: ',          @current);
PRINT CONCAT('Dubbele actieve: ', @dupes);

IF @total <> @current OR @dupes <> 0
BEGIN
    RAISERROR('SCD2 migratie mislukt: rij-aantallen kloppen niet.', 16, 1);
    ROLLBACK TRANSACTION;
    RETURN;
END

COMMIT TRANSACTION;
GO

PRINT 'Migratie geslaagd.';

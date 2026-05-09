-- ============================================================
-- Migratie: SCD Type 2 op DimEmployee (DepartementKey)
-- Datum  : 2026-05-08
-- Risico : laag — enkel ALTER TABLE ADD COLUMN met defaults +
--          twee nieuwe indexen. Bestaande 433 rijen + 59705
--          FactEmployeeTravel-rijen blijven onaangeroerd.
--
-- NB: nieuwe kolommen in latere statements worden via dynamic
--     SQL aangesproken — anders faalt batch-compile (deferred
--     name resolution geldt enkel voor objects, niet voor
--     kolommen van bestaande tabellen).
-- ============================================================

USE DWH;
GO

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
SET XACT_ABORT ON;
SET NOCOUNT ON;
GO

BEGIN TRANSACTION;
GO

-- 1. Kolommen toevoegen (idempotent)
IF COL_LENGTH('dbo.DimEmployee', 'ValidFrom') IS NULL
    ALTER TABLE dbo.DimEmployee
        ADD ValidFrom DATETIME2 NOT NULL
            CONSTRAINT DF_DimEmployee_ValidFrom DEFAULT ('1900-01-01');
GO

IF COL_LENGTH('dbo.DimEmployee', 'ValidTo') IS NULL
    ALTER TABLE dbo.DimEmployee
        ADD ValidTo DATETIME2 NULL;
GO

IF COL_LENGTH('dbo.DimEmployee', 'IsCurrent') IS NULL
    ALTER TABLE dbo.DimEmployee
        ADD IsCurrent BIT NOT NULL
            CONSTRAINT DF_DimEmployee_IsCurrent DEFAULT (1);
GO

-- 2. Defaults expliciet zetten op bestaande rijen (no-op na ADD met DEFAULT,
--    maar veilig idempotent). Dynamic SQL want batch-compiler kent kolommen
--    nog niet als migratie in 1 sessie loopt.
EXEC sp_executesql N'
    UPDATE dbo.DimEmployee
       SET ValidFrom = ISNULL(ValidFrom, ''1900-01-01''),
           ValidTo   = NULL,
           IsCurrent = 1
     WHERE IsCurrent IS NULL OR ValidFrom IS NULL;';
GO

-- 3. Filtered unique index: één "current" rij per EmployeeID
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'UX_DimEmployee_EmployeeID_Current'
                 AND object_id = OBJECT_ID('dbo.DimEmployee'))
    CREATE UNIQUE INDEX UX_DimEmployee_EmployeeID_Current
        ON dbo.DimEmployee(EmployeeID)
        WHERE IsCurrent = 1;
GO

-- 4. Hulpindex voor SCD-lookup op fact-datum
IF NOT EXISTS (SELECT 1 FROM sys.indexes
               WHERE name = 'IX_DimEmployee_EmployeeID_Validity'
                 AND object_id = OBJECT_ID('dbo.DimEmployee'))
    CREATE INDEX IX_DimEmployee_EmployeeID_Validity
        ON dbo.DimEmployee(EmployeeID, ValidFrom, ValidTo)
        INCLUDE (EmployeeKey, DepartementKey);
GO

-- 5. Sanity check via dynamic SQL (zelfde reden als step 2)
EXEC sp_executesql N'
    DECLARE @total INT, @without_current INT, @current INT, @dupes INT;
    SELECT @total           = COUNT(*) FROM dbo.DimEmployee;
    SELECT @without_current = COUNT(*) FROM dbo.DimEmployee WHERE IsCurrent = 0;
    SELECT @current         = COUNT(*) FROM dbo.DimEmployee WHERE IsCurrent = 1;
    SELECT @dupes = COUNT(*) FROM (
        SELECT EmployeeID FROM dbo.DimEmployee WHERE IsCurrent = 1
        GROUP BY EmployeeID HAVING COUNT(*) > 1) x;

    PRINT CONCAT(''Totaal: '',          @total);
    PRINT CONCAT(''Niet-actief: '',     @without_current);
    PRINT CONCAT(''Actief: '',          @current);
    PRINT CONCAT(''Dubbele actieve: '', @dupes);

    IF @total <> @current OR @dupes <> 0
        THROW 50001, ''SCD2 migratie mislukt: rij-aantallen kloppen niet.'', 1;';
GO

COMMIT TRANSACTION;
GO

PRINT 'Migratie geslaagd.';
GO

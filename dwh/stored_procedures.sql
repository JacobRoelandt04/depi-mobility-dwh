-- ============================================================
-- Stored procedures voor de DEPI REST API
-- ------------------------------------------------------------
-- Conventies:
--   * Prefix: usp_ (user stored procedure; sp_ is gereserveerd)
--   * Inputs validatieklaar (DATE, INT, VARCHAR met checks)
--   * Result-sets met sprekende kolomnamen
--   * SET DATEFIRST 1 -> ma=1 .. zo=7 (ISO 8601, EU)
--   * Gebruikt fullDate_alternate_key uit DimDate i.p.v. raw int conversies
-- ============================================================

USE DWH;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO


-- ============================================================
-- DROPS (idempotent re-deploy)
-- ============================================================
DROP PROCEDURE IF EXISTS usp_GetCountsByPeriod;
DROP PROCEDURE IF EXISTS usp_GetCountsByDate;
DROP PROCEDURE IF EXISTS usp_GetCountsRange;
DROP PROCEDURE IF EXISTS usp_GetWeatherByDay;
DROP PROCEDURE IF EXISTS usp_GetWeatherRange;
DROP PROCEDURE IF EXISTS usp_GetBlueBikeExtremes7Days;
DROP PROCEDURE IF EXISTS usp_ListCountingPoints;
DROP PROCEDURE IF EXISTS usp_ListWeatherStations;
DROP PROCEDURE IF EXISTS usp_ListBlueBikeStations;
DROP PROCEDURE IF EXISTS usp_ListNMBSStations;
DROP PROCEDURE IF EXISTS usp_GetNMBSArrivalsByDay;
DROP PROCEDURE IF EXISTS usp_GetDwhStats;
DROP PROCEDURE IF EXISTS usp_ListCo2Stations;
DROP PROCEDURE IF EXISTS usp_GetCo2StationDetail;
DROP PROCEDURE IF EXISTS usp_GetCo2MeasurementsByDay;
GO


-- ============================================================
-- 1. usp_GetCountsByPeriod
--    Som van fietstellingen voor een telpaal sinds het begin van
--    de huidige dag, week, maand of jaar (t.e.m. nu).
-- ============================================================
CREATE PROCEDURE usp_GetCountsByPeriod
    @counting_point_id  VARCHAR(50),
    @period             VARCHAR(10)        -- 'day' | 'week' | 'month' | 'year'
AS
BEGIN
    SET NOCOUNT ON;
    SET DATEFIRST 1;

    DECLARE @today      DATE = CAST(GETDATE() AS DATE);
    DECLARE @start_date DATE = CASE LOWER(@period)
        WHEN 'day'   THEN @today
        WHEN 'week'  THEN DATEADD(day, 1 - DATEPART(weekday, @today), @today)
        WHEN 'month' THEN DATEFROMPARTS(YEAR(@today), MONTH(@today), 1)
        WHEN 'year'  THEN DATEFROMPARTS(YEAR(@today), 1, 1)
    END;

    SELECT
        CP.counting_point_id                                         AS counting_point_id,
        CP.counting_point_name                                       AS counting_point_name,
        LOWER(@period)                                               AS period,
        @start_date                                                  AS period_start,
        @today                                                       AS period_end,
        ISNULL(SUM(FC.Total_counts),         0)                      AS total_counts,
        ISNULL(SUM(FC.Direction_in_counts),  0)                      AS direction_in_counts,
        ISNULL(SUM(FC.Direction_out_counts), 0)                      AS direction_out_counts
    FROM DimCountingPoint  AS CP
    LEFT JOIN FactCountings AS FC
        ON FC.Counting_point_key = CP.Counting_point_key
    LEFT JOIN DimDate       AS DD
        ON DD.DateKey = FC.DateKey
        AND DD.fullDate_alternate_key BETWEEN @start_date AND @today
    WHERE CP.counting_point_id = @counting_point_id
    GROUP BY CP.counting_point_id, CP.counting_point_name;
END;
GO


-- ============================================================
-- 2. usp_GetCountsByDate
--    Tellingen voor een telpaal op een specifieke dag.
-- ============================================================
CREATE PROCEDURE usp_GetCountsByDate
    @counting_point_id  VARCHAR(50),
    @date               DATE
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        CP.counting_point_id                                         AS counting_point_id,
        CP.counting_point_name                                       AS counting_point_name,
        @date                                                        AS [date],
        ISNULL(SUM(FC.Total_counts),         0)                      AS total_counts,
        ISNULL(SUM(FC.Direction_in_counts),  0)                      AS direction_in_counts,
        ISNULL(SUM(FC.Direction_out_counts), 0)                      AS direction_out_counts
    FROM DimCountingPoint  AS CP
    LEFT JOIN DimDate       AS DD
        ON DD.fullDate_alternate_key = @date
    LEFT JOIN FactCountings AS FC
        ON FC.Counting_point_key = CP.Counting_point_key
        AND FC.DateKey           = DD.DateKey
    WHERE CP.counting_point_id = @counting_point_id
    GROUP BY CP.counting_point_id, CP.counting_point_name;
END;
GO


-- ============================================================
-- 3. usp_GetCountsRange  (bonus: vrije datumrange)
-- ============================================================
CREATE PROCEDURE usp_GetCountsRange
    @counting_point_id  VARCHAR(50),
    @from_date          DATE,
    @to_date            DATE
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        CP.counting_point_id                                         AS counting_point_id,
        DD.fullDate_alternate_key                                    AS [date],
        ISNULL(FC.Total_counts,         0)                           AS total_counts,
        ISNULL(FC.Direction_in_counts,  0)                           AS direction_in_counts,
        ISNULL(FC.Direction_out_counts, 0)                           AS direction_out_counts
    FROM DimCountingPoint  AS CP
    INNER JOIN FactCountings AS FC
        ON FC.Counting_point_key = CP.Counting_point_key
    INNER JOIN DimDate       AS DD
        ON DD.DateKey = FC.DateKey
    WHERE CP.counting_point_id = @counting_point_id
      AND DD.fullDate_alternate_key BETWEEN @from_date AND @to_date
    ORDER BY DD.fullDate_alternate_key;
END;
GO


-- ============================================================
-- 4. usp_GetWeatherByDay
--    Gemiddelde windsnelheid op 10m hoogte + de snelste windvlaag
--    voor een weerstation op een specifieke dag.
--    NB: FactMeteo bevat reeds dag-aggregaten -> we lezen ze direct.
-- ============================================================
CREATE PROCEDURE usp_GetWeatherByDay
    @weather_station_id VARCHAR(50),
    @date               DATE
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        WS.WeatherStationID                                          AS weather_station_id,
        WS.Name                                                      AS weather_station_name,
        @date                                                        AS [date],
        FM.WindSpeed10m                                              AS wind_speed_avg_10m,
        FM.WindGustsSpeed                                            AS wind_gusts_speed
    FROM DimWeatherStation AS WS
    LEFT JOIN DimDate      AS DD ON DD.fullDate_alternate_key = @date
    LEFT JOIN FactMeteo    AS FM
        ON FM.WeatherStationKey = WS.WeatherStationKey
        AND FM.DateKey          = DD.DateKey
    WHERE WS.WeatherStationID = @weather_station_id;
END;
GO


-- ============================================================
-- 5. usp_GetWeatherRange  (bonus: meer kolommen, vrije range)
-- ============================================================
CREATE PROCEDURE usp_GetWeatherRange
    @weather_station_id VARCHAR(50),
    @from_date          DATE,
    @to_date            DATE
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        WS.WeatherStationID                                          AS weather_station_id,
        DD.fullDate_alternate_key                                    AS [date],
        FM.TempAVG                                                   AS temp_avg,
        FM.TempMin                                                   AS temp_min,
        FM.TempMax                                                   AS temp_max,
        FM.WindSpeed10m                                              AS wind_speed_avg_10m,
        FM.WindGustsSpeed                                            AS wind_gusts_speed,
        FM.PrecipQuantity                                            AS precip_quantity,
        FM.HumidityRelShelterAvg                                     AS humidity_rel_avg,
        FM.Pressure                                                  AS pressure,
        FM.SunDuration                                               AS sun_duration
    FROM DimWeatherStation AS WS
    INNER JOIN FactMeteo   AS FM ON FM.WeatherStationKey = WS.WeatherStationKey
    INNER JOIN DimDate     AS DD ON DD.DateKey           = FM.DateKey
    WHERE WS.WeatherStationID            = @weather_station_id
      AND DD.fullDate_alternate_key BETWEEN @from_date AND @to_date
    ORDER BY DD.fullDate_alternate_key;
END;
GO


-- ============================================================
-- 6. usp_GetBlueBikeExtremes7Days
--    Voor *iedere* Blue Bike-locatie het hoogste en laagste aantal
--    beschikbare fietsen tijdens de afgelopen 7 dagen.
--    Window: NU - 7 dagen .. NU  (rolling, niet per kalenderdag).
-- ============================================================
CREATE PROCEDURE usp_GetBlueBikeExtremes7Days
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @end_dt   DATETIME = GETDATE();
    DECLARE @start_dt DATETIME = DATEADD(day, -7, @end_dt);

    DECLARE @start_key INT = CAST(FORMAT(@start_dt, 'yyyyMMdd') AS INT);
    DECLARE @end_key   INT = CAST(FORMAT(@end_dt,   'yyyyMMdd') AS INT);

    -- Ranges minimaliseren door eerst op DateKey te filteren (sargable),
    -- daarna pas de exacte datetime samenstellen voor de randdagen.
    ;WITH window_data AS (
        SELECT
            FB.BlueBikeStationKey,
            FB.AvailableBikes,
            FB.AvailableEBikes,
            -- exacte datetime via Dim-koppels:
            DATEADD(SECOND,
                DATEDIFF(SECOND, '00:00:00', DT.fullTime),
                CAST(DD.fullDate_alternate_key AS DATETIME)
            ) AS observed_at
        FROM FactBlueBikeAvailability FB
        INNER JOIN DimDate DD ON DD.DateKey   = FB.DateKey
        INNER JOIN DimTime DT ON DT.time_key  = FB.TimeKey
        WHERE FB.DateKey BETWEEN @start_key AND @end_key
    )
    SELECT
        BS.BlueBikeStationKey                                        AS bluebike_station_key,
        BS.Name                                                      AS station_name,
        BS.Address                                                   AS station_address,
        BS.Capacity                                                  AS capacity,
        @start_dt                                                    AS window_start,
        @end_dt                                                      AS window_end,
        MIN(W.AvailableBikes)                                        AS min_available_bikes,
        MAX(W.AvailableBikes)                                        AS max_available_bikes,
        MIN(W.AvailableEBikes)                                       AS min_available_ebikes,
        MAX(W.AvailableEBikes)                                       AS max_available_ebikes,
        COUNT(W.AvailableBikes)                                      AS sample_count
    FROM DimBlueBikeStation BS
    LEFT JOIN window_data W
        ON W.BlueBikeStationKey = BS.BlueBikeStationKey
        AND W.observed_at BETWEEN @start_dt AND @end_dt
    GROUP BY BS.BlueBikeStationKey, BS.Name, BS.Address, BS.Capacity
    ORDER BY BS.Name;
END;
GO


-- ============================================================
-- 6b. usp_ListCo2Stations
--     Air-quality / CO2 meetstations.
-- ============================================================
CREATE PROCEDURE usp_ListCo2Stations
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        S.station_id              AS station_id,
        S.name                    AS station_name,
        S.is_mobile               AS is_mobile,
        S.is_monitor              AS is_monitor,
        S.owner_name              AS owner_name,
        S.provider_name           AS provider_name,
        S.last_seen               AS last_seen,
        S.is_active               AS is_active,
        L.Municipality            AS municipality,
        L.Province                AS province
    FROM DimCo2Stations S
    LEFT JOIN DimLocation L ON L.LocationKey = S.LocationKey
    ORDER BY S.name;
END;
GO


-- ============================================================
-- 6c. usp_GetCo2StationDetail
--     Volledige station record incl. raw sensors-JSON. De API
--     parseert die JSON tot een gestructureerde sensor-lijst.
-- ============================================================
CREATE PROCEDURE usp_GetCo2StationDetail
    @station_id INT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        S.station_id              AS station_id,
        S.name                    AS station_name,
        S.is_mobile               AS is_mobile,
        S.is_monitor              AS is_monitor,
        S.owner_name              AS owner_name,
        S.provider_name           AS provider_name,
        S.last_seen               AS last_seen,
        S.is_active               AS is_active,
        S.sensors                 AS sensors_json,
        L.Municipality            AS municipality,
        L.Province                AS province
    FROM DimCo2Stations S
    LEFT JOIN DimLocation L ON L.LocationKey = S.LocationKey
    WHERE S.station_id = @station_id;
END;
GO


-- ============================================================
-- 6d. usp_GetCo2MeasurementsByDay
--     Aggregaten per sensor voor een station op één dag, joined
--     met parameter-metadata uit de sensors-JSON van het station.
-- ============================================================
CREATE PROCEDURE usp_GetCo2MeasurementsByDay
    @station_id INT,
    @date       DATE
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @sensors NVARCHAR(MAX);
    SELECT @sensors = sensors FROM DimCo2Stations WHERE station_id = @station_id;

    ;WITH parsed AS (
        SELECT
            CAST(JSON_VALUE(s.value, '$.id') AS INT)        AS sensor_id,
            JSON_VALUE(s.value, '$.parameter.name')         AS parameter_name,
            JSON_VALUE(s.value, '$.parameter.units')        AS parameter_units,
            JSON_VALUE(s.value, '$.parameter.displayName')  AS parameter_display_name
        FROM OPENJSON(ISNULL(@sensors, N'[]')) s
    )
    SELECT
        FM.sensor_id                                      AS sensor_id,
        P.parameter_name                                  AS parameter_name,
        P.parameter_units                                 AS parameter_units,
        P.parameter_display_name                          AS parameter_display_name,
        AVG(FM.summary_avg)                               AS avg_value,
        MIN(FM.summary_min)                               AS min_value,
        MAX(FM.summary_max)                               AS max_value,
        SUM(FM.observed_count)                            AS total_observations
    FROM FactCo2Measurements FM
    LEFT JOIN parsed P ON P.sensor_id = FM.sensor_id
    WHERE FM.station_id = @station_id
      AND CAST(FM.period_datetime_from AS DATE) = @date
    GROUP BY FM.sensor_id, P.parameter_name, P.parameter_units, P.parameter_display_name
    ORDER BY P.parameter_name, FM.sensor_id;
END;
GO


-- ============================================================
-- 7. usp_ListCountingPoints
-- ============================================================
CREATE PROCEDURE usp_ListCountingPoints
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        CP.counting_point_id      AS counting_point_id,
        CP.counting_point_name    AS counting_point_name,
        CP.Latitude               AS latitude,
        CP.Longitude              AS longitude,
        CP.First_data             AS first_data,
        CP.Granularity            AS granularity,
        CP.Directional            AS directional,
        CP.Direction_name_in      AS direction_name_in,
        CP.Direction_name_out     AS direction_name_out,
        L.Municipality            AS municipality,
        L.Province                AS province
    FROM DimCountingPoint CP
    LEFT JOIN DimLocation L ON L.LocationKey = CP.LocationKey
    ORDER BY CP.counting_point_name;
END;
GO


-- ============================================================
-- 8. usp_ListWeatherStations
-- ============================================================
CREATE PROCEDURE usp_ListWeatherStations
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        WS.WeatherStationID       AS weather_station_id,
        WS.Name                   AS weather_station_name,
        WS.Latitude               AS latitude,
        WS.Longitude              AS longitude,
        WS.Altitude               AS altitude,
        L.Municipality            AS municipality,
        L.Province                AS province
    FROM DimWeatherStation WS
    LEFT JOIN DimLocation L ON L.LocationKey = WS.LocationKey
    ORDER BY WS.Name;
END;
GO


-- ============================================================
-- 9. usp_ListBlueBikeStations
-- ============================================================
CREATE PROCEDURE usp_ListBlueBikeStations
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        BS.BlueBikeStationKey     AS bluebike_station_key,
        BS.Name                   AS station_name,
        BS.Address                AS address,
        BS.Latitude               AS latitude,
        BS.Longitude              AS longitude,
        BS.Capacity               AS capacity,
        BS.MinRate                AS min_rate,
        BS.MinRateEbike           AS min_rate_ebike,
        L.Municipality            AS municipality,
        L.Province                AS province
    FROM DimBlueBikeStation BS
    LEFT JOIN DimLocation L ON L.LocationKey = BS.LocationKey
    ORDER BY BS.Name;
END;
GO


-- ============================================================
-- 10. usp_ListNMBSStations  (bonus)
-- ============================================================
CREATE PROCEDURE usp_ListNMBSStations
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        NS.NMBSStationKey         AS nmbs_station_key,
        NS.StationName            AS station_name,
        NS.Latitude               AS latitude,
        NS.Longitude              AS longitude,
        L.Municipality            AS municipality,
        L.Province                AS province
    FROM DimNMBSStation NS
    LEFT JOIN DimLocation L ON L.LocationKey = NS.LocationKey
    ORDER BY NS.StationName;
END;
GO


-- ============================================================
-- 11. usp_GetNMBSArrivalsByDay  (bonus)
-- ============================================================
CREATE PROCEDURE usp_GetNMBSArrivalsByDay
    @nmbs_station_key INT,
    @date             DATE
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        NS.NMBSStationKey                                            AS nmbs_station_key,
        NS.StationName                                               AS station_name,
        @date                                                        AS [date],
        ISNULL(SUM(FA.ArrivalCount), 0)                              AS total_arrivals,
        COUNT(FA.ArrivalCount)                                       AS sample_count
    FROM DimNMBSStation NS
    LEFT JOIN DimDate DD          ON DD.fullDate_alternate_key = @date
    LEFT JOIN FactNMBSArrivals FA
        ON FA.NMBSStationKey = NS.NMBSStationKey
       AND FA.DateKey        = DD.DateKey
    WHERE NS.NMBSStationKey = @nmbs_station_key
    GROUP BY NS.NMBSStationKey, NS.StationName;
END;
GO


-- ============================================================
-- 12. usp_GetDwhStats  (bonus: korte status van het DWH)
--     Levert rij-aantallen voor alle dim/fact tabellen.
--     Sortering: dims eerst, dan facts; binnen elke groep alfabetisch.
-- ============================================================
CREATE PROCEDURE usp_GetDwhStats
AS
BEGIN
    SET NOCOUNT ON;

    WITH counts AS (
        SELECT 'DimBlueBikeStation'         AS table_name, COUNT(*) AS row_count FROM DimBlueBikeStation
        UNION ALL SELECT 'DimCo2Stations',          COUNT(*) FROM DimCo2Stations
        UNION ALL SELECT 'DimCountingPoint',        COUNT(*) FROM DimCountingPoint
        UNION ALL SELECT 'DimDate',                 COUNT(*) FROM DimDate
        UNION ALL SELECT 'DimDepartment',           COUNT(*) FROM DimDepartment
        UNION ALL SELECT 'DimEmployee',             COUNT(*) FROM DimEmployee
        UNION ALL SELECT 'DimLocation',             COUNT(*) FROM DimLocation
        UNION ALL SELECT 'DimNMBSStation',          COUNT(*) FROM DimNMBSStation
        UNION ALL SELECT 'DimStudent',              COUNT(*) FROM DimStudent
        UNION ALL SELECT 'DimTime',                 COUNT(*) FROM DimTime
        UNION ALL SELECT 'DimTransport',            COUNT(*) FROM DimTransport
        UNION ALL SELECT 'DimWeatherStation',       COUNT(*) FROM DimWeatherStation
        UNION ALL SELECT 'FactBlueBikeAvailability', COUNT(*) FROM FactBlueBikeAvailability
        UNION ALL SELECT 'FactCo2Measurements',     COUNT(*) FROM FactCo2Measurements
        UNION ALL SELECT 'FactCountings',           COUNT(*) FROM FactCountings
        UNION ALL SELECT 'FactDepartment',          COUNT(*) FROM FactDepartment
        UNION ALL SELECT 'FactEmployeeTravel',      COUNT(*) FROM FactEmployeeTravel
        UNION ALL SELECT 'FactMeteo',               COUNT(*) FROM FactMeteo
        UNION ALL SELECT 'FactNMBSArrivals',        COUNT(*) FROM FactNMBSArrivals
        UNION ALL SELECT 'FactStudentMobility',     COUNT(*) FROM FactStudentMobility
    )
    SELECT table_name, row_count
    FROM counts
    ORDER BY
        CASE WHEN table_name LIKE 'Dim%' THEN 0 ELSE 1 END,
        table_name;
END;
GO

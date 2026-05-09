IF DB_ID('DWH') IS NULL
    CREATE DATABASE DWH;
GO

USE DWH;
GO

-- ==========================================
-- DROP TABLES
-- ==========================================
DROP TABLE IF EXISTS FactNMBSArrivals;
DROP TABLE IF EXISTS FactDepartment;
DROP TABLE IF EXISTS FactMeteo;
DROP TABLE IF EXISTS FactCountings;
DROP TABLE IF EXISTS FactBlueBikeAvailability;
DROP TABLE IF EXISTS FactStudentMobility;
DROP TABLE IF EXISTS FactEmployeeTravel;

DROP TABLE IF EXISTS DimNMBSStation;
DROP TABLE IF EXISTS DimBlueBikeStation;
DROP TABLE IF EXISTS DimStudent;
DROP TABLE IF EXISTS DimEmployee;
DROP TABLE IF EXISTS DimCountingPoint;
DROP TABLE IF EXISTS DimWeatherStation;

DROP TABLE IF EXISTS DimLocation;
DROP TABLE IF EXISTS DimDate;
DROP TABLE IF EXISTS DimTime;
DROP TABLE IF EXISTS DimTransport;
DROP TABLE IF EXISTS DimDepartment;
GO

-- ==========================================
-- DIMENSIES - Algemeen
-- ==========================================

CREATE TABLE DimLocation (
    LocationKey BIGINT PRIMARY KEY,
    Zipcode VARCHAR(20),
    Province VARCHAR(100),
    MainMunicipality VARCHAR(100),
    Municipality VARCHAR(100)
);

CREATE TABLE DimDate (
    DateKey INT PRIMARY KEY,
    fullDate_alternate_key DATE,
    day_of_month INT,
    english_dayname_of_week VARCHAR(50),
    dutch_dayname_of_week VARCHAR(50),
    day_of_week INT,
    day_of_week_in_month INT,
    day_of_week_in_year INT,
    day_of_quarter INT,
    day_of_year INT,
    week_of_month INT,
    week_of_quarter INT,
    week_of_year INT,
    month INT,
    english_month_name VARCHAR(50),
    dutch_month_name VARCHAR(50),
    month_of_quarter INT,
    quarter INT,
    quarter_name VARCHAR(10),
    Year INT,
    month_year VARCHAR(20),
    MMYYYY VARCHAR(10),
    is_holiday BIT
);

CREATE TABLE DimTime (
    time_key INT PRIMARY KEY,
    fullTime TIME,
    hour INT,
    minute INT,
    second INT,
    AM_PM VARCHAR(2),
    hour12 INT
);

CREATE TABLE DimTransport (
    transportKey INT IDENTITY(1,1) PRIMARY KEY,
    name VARCHAR(100),
    CO2perKm DECIMAL(10, 4)
);

CREATE TABLE DimDepartment (
    DepartmentKey INT IDENTITY(1,1) PRIMARY KEY,
    DepartmentName VARCHAR(255)
);

-- ==========================================
-- DIMENSIES - Foreign Keys
-- ==========================================

CREATE TABLE DimWeatherStation (
    WeatherStationKey INT IDENTITY(1,1) PRIMARY KEY,
    WeatherStationID VARCHAR(50),
    Name VARCHAR(255),
    Point VARCHAR(100),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    Altitude DECIMAL(8, 2),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimNMBSStation (
    NMBSStationKey INT PRIMARY KEY,
    StationName VARCHAR(255),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimBlueBikeStation (
    BlueBikeStationKey INT PRIMARY KEY,
    Name VARCHAR(255),
    Address VARCHAR(255),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    Capacity INT,
    MinRate DECIMAL(10, 2),
    MinRateEbike DECIMAL(10, 2),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimEmployee (
    EmployeeKey INT IDENTITY(1,1) PRIMARY KEY,
    EmployeeID VARCHAR(50),
    DepartementKey INT FOREIGN KEY REFERENCES DimDepartment(DepartmentKey),
    [Main Campus] VARCHAR(255),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey),
    -- SCD Type 2 op DepartementKey (Main Campus + LocationKey blijven Type 1, in-place update)
    ValidFrom DATETIME2 NOT NULL CONSTRAINT DF_DimEmployee_ValidFrom DEFAULT ('1900-01-01'),
    ValidTo   DATETIME2 NULL,
    IsCurrent BIT NOT NULL CONSTRAINT DF_DimEmployee_IsCurrent DEFAULT (1)
);
GO

-- Eén "current" rij per EmployeeID — voorkomt dubbele actieve versies
CREATE UNIQUE INDEX UX_DimEmployee_EmployeeID_Current
    ON DimEmployee(EmployeeID)
    WHERE IsCurrent = 1;
GO

-- Snel rij-versie ophalen voor een fact-datum (dekkingsindex op EmployeeID + range)
CREATE INDEX IX_DimEmployee_EmployeeID_Validity
    ON DimEmployee(EmployeeID, ValidFrom, ValidTo)
    INCLUDE (EmployeeKey, DepartementKey);

CREATE TABLE DimStudent (
    studentKey INT IDENTITY(1,1) PRIMARY KEY,
    [RecordDate (datekey)] INT,
    ResponseID VARCHAR(100),
    Workplace VARCHAR(255),
    travelType VARCHAR(100),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimCountingPoint (
    Counting_point_key INT IDENTITY(1,1) PRIMARY KEY,
    counting_point_id VARCHAR(50) NOT NULL,
    custom_id VARCHAR(50),
    counting_point_name VARCHAR(255),
    Latitude DECIMAL(9, 6),
    Longitude DECIMAL(9, 6),
    First_data DATE,
    Granularity VARCHAR(50),
    Directional BIT,
    Direction_name_in VARCHAR(100),
    Direction_name_out VARCHAR(100),
    Domain_id VARCHAR(50),
    Domain_name VARCHAR(255),
    Description VARCHAR(MAX),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey)
);

CREATE TABLE DimCo2Stations (
    station_id       INT PRIMARY KEY,
    name             NVARCHAR(255),
    is_mobile        BIT,
    is_monitor       BIT,
    LocationKey      BIGINT,

    -- Eigendom & Provider
    owner_id         INT,
    owner_name       NVARCHAR(255),
    provider_id      INT,
    provider_name    NVARCHAR(255),

    -- Technische details
    instruments      NVARCHAR(MAX),
    sensors          NVARCHAR(MAX),
    licenses         NVARCHAR(MAX),

    last_seen        DATETIME2 DEFAULT GETDATE(),
    is_active        BIT DEFAULT 1,

    CONSTRAINT FK_Station_Location FOREIGN KEY (LocationKey) 
        REFERENCES DimLocation(LocationKey)
);

-- ==========================================
-- FEITENTABELLEN
-- ==========================================

CREATE TABLE FactEmployeeTravel (
    EmployeeKey INT FOREIGN KEY REFERENCES DimEmployee(EmployeeKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    transportKey INT FOREIGN KEY REFERENCES DimTransport(transportKey),
    KmAmount DECIMAL(10, 2),
    PRIMARY KEY (EmployeeKey, DateKey, transportKey)
);

CREATE TABLE FactStudentMobility (
    StudentKey INT FOREIGN KEY REFERENCES DimStudent(studentKey),
    transportKey INT FOREIGN KEY REFERENCES DimTransport(transportKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DimTime(time_key),
    travelDistance DECIMAL(10, 2),
    travelTime DECIMAL(10, 2),
    PRIMARY KEY (StudentKey, transportKey, DateKey, TimeKey)
);

CREATE TABLE FactBlueBikeAvailability (
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DimBlueBikeStation(BlueBikeStationKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DimTime(time_key),
    AvailableBikes INT,
    AvailableEBikes INT,
    RentedBikes INT,
    PRIMARY KEY (BlueBikeStationKey, DateKey, TimeKey)
);

CREATE TABLE FactCountings (
    Counting_point_key INT FOREIGN KEY REFERENCES DimCountingPoint(Counting_point_key),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT,
    PRIMARY KEY (Counting_point_key, DateKey)
);

CREATE TABLE FactMeteo (
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    WeatherStationKey INT FOREIGN KEY REFERENCES DimWeatherStation(WeatherStationKey),
    PrecipQuantity DECIMAL(8, 2),
    TempAVG DECIMAL(5, 2),
    TempMax DECIMAL(5, 2),
    TempMin DECIMAL(5, 2),
    TempGrassPt100AVG DECIMAL(5, 2),
    TempSoilAVG DECIMAL(5, 2),
    TempSoilAVG5cm DECIMAL(5, 2),
    TempSoilAVG10cm DECIMAL(5, 2),
    TempSoilAVG20cm DECIMAL(5, 2),
    TempSoilAVG50cm DECIMAL(5, 2),
    WindSpeed10m DECIMAL(8, 2),
    WindSpeed30m DECIMAL(8, 2),
    WindGustsSpeed DECIMAL(8, 2),
    HumidityRelShelterAvg DECIMAL(5, 2),
    Pressure DECIMAL(8, 2),
    SunDuration DECIMAL(8, 2),
    ShortWaveFromSkyAVG DECIMAL(8, 2),
    SunIntAVG DECIMAL(8, 2),
    PRIMARY KEY (DateKey, WeatherStationKey)
);

CREATE TABLE FactDepartment (
    DepartmentKey INT FOREIGN KEY REFERENCES DimDepartment(DepartmentKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    NumberOfEmployees INT,
    PRIMARY KEY (DepartmentKey, DateKey)
);

CREATE TABLE FactNMBSArrivals (
    NMBSStationKey INT FOREIGN KEY REFERENCES DimNMBSStation(NMBSStationKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DimTime(time_key),
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DimBlueBikeStation(BlueBikeStationKey),
    ArrivalCount INT,
    PRIMARY KEY (NMBSStationKey, DateKey, TimeKey)
);
CREATE TABLE FactCo2Measurements (
    measurement_id          BIGINT IDENTITY(1,1) PRIMARY KEY,
    sensor_id               INT NOT NULL,
    station_id              INT,

    -- Waarden
    value                   FLOAT,
    parameter_name          NVARCHAR(100),
    parameter_units         NVARCHAR(100),

    -- Tijd
    period_datetime_from    DATETIME2,
    period_datetime_to      DATETIME2,

    -- Kwaliteit
    coverage_percent        FLOAT,
    expected_count          INT,
    observed_count          INT,
    has_flags               BIT,

    -- Statistieken
    summary_min             FLOAT,
    summary_max             FLOAT,
    summary_avg             FLOAT,
    summary_median          FLOAT,

    CONSTRAINT FK_Measurement_Station FOREIGN KEY (station_id)
        REFERENCES dimCo2Stations(station_id)
);

GO

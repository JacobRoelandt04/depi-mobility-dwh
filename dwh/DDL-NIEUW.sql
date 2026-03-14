-- 1. Creëer de database en gebruik deze
IF DB_ID('DWH') IS NULL
    CREATE DATABASE DWH;
GO

USE DWH;
GO

-- ==========================================
-- DROP TABLES (Omgekeerde volgorde ivm Foreign Keys)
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
-- DIMENSIES (Basis)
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
    AM_PM VARCHAR(2),
    hour12 INT
);

CREATE TABLE DimTransport (
    transportKey INT IDENTITY(1,1) PRIMARY KEY,
    name VARCHAR(100),
    CO2perKm DECIMAL(10, 4)
);

CREATE TABLE DimDepartment (
    departmentKey INT IDENTITY(1,1) PRIMARY KEY,
    departmentName VARCHAR(255)
);

-- ==========================================
-- DIMENSIES (Met Foreign Keys)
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
    [Faculty/Departement] VARCHAR(255),
    [Main Campus] VARCHAR(255),
    LocationKey BIGINT FOREIGN KEY REFERENCES DimLocation(LocationKey)
);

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

-- ==========================================
-- FEITENTABELLEN (Met Composite Primary Keys)
-- ==========================================

CREATE TABLE FactEmployeeTravel (
    EmployeeKey INT FOREIGN KEY REFERENCES DimEmployee(EmployeeKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    transportKey INT FOREIGN KEY REFERENCES DimTransport(transportKey),
    KmAmount DECIMAL(10, 2),
    PRIMARY KEY (EmployeeKey, DateKey, transportKey) -- Composite Key
);

CREATE TABLE FactStudentMobility (
    StudentKey INT FOREIGN KEY REFERENCES DimStudent(studentKey),
    transportKey INT FOREIGN KEY REFERENCES DimTransport(transportKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DimTime(time_key),
    travelDistance DECIMAL(10, 2),
    travelTime DECIMAL(10, 2),
    PRIMARY KEY (StudentKey, transportKey, DateKey, TimeKey) -- Composite Key
);

CREATE TABLE FactBlueBikeAvailability (
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DimBlueBikeStation(BlueBikeStationKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DimTime(time_key),
    AvailableBikes INT,
    AvailableEBikes INT,
    RentedBikes INT,
    PRIMARY KEY (BlueBikeStationKey, DateKey, TimeKey) -- Composite Key
);

CREATE TABLE FactCountings (
    Counting_point_key INT FOREIGN KEY REFERENCES DimCountingPoint(Counting_point_key),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    Direction_in_counts INT,
    Direction_out_counts INT,
    Total_counts INT,
    PRIMARY KEY (Counting_point_key, DateKey) -- Composite Key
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
    PRIMARY KEY (DateKey, WeatherStationKey) -- Composite Key
);

CREATE TABLE FactDepartment (
    departmentKey INT FOREIGN KEY REFERENCES DimDepartment(departmentKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    NumberOfEmployees INT,
    PRIMARY KEY (departmentKey, DateKey) -- Composite Key
);

CREATE TABLE FactNMBSArrivals (
    NMBSStationKey INT FOREIGN KEY REFERENCES DimNMBSStation(NMBSStationKey),
    DateKey INT FOREIGN KEY REFERENCES DimDate(DateKey),
    TimeKey INT FOREIGN KEY REFERENCES DimTime(time_key),
    BlueBikeStationKey INT FOREIGN KEY REFERENCES DimBlueBikeStation(BlueBikeStationKey),
    ArrivalCount INT,
    PRIMARY KEY (NMBSStationKey, DateKey, TimeKey) -- Composite Key
);
GO
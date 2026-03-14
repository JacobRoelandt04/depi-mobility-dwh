SELECT 
    t.NAME AS 'Tabel',
    s.Name AS 'Schema',
    p.rows AS 'Aantal Rijen',
    SUM(a.total_pages) * 8 AS 'Totaal Ruimte (KB)', 
    SUM(a.used_pages) * 8 AS 'Gebruikte Ruimte (KB)', 
    (SUM(a.total_pages) - SUM(a.used_pages)) * 8 AS 'Ongebruikte Ruimte (KB)'
FROM sys.tables t
INNER JOIN sys.indexes i ON t.object_id = i.object_id
INNER JOIN sys.partitions p ON i.object_id = p.object_id AND i.index_id = p.index_id
INNER JOIN sys.allocation_units a ON p.partition_id = a.container_id
LEFT OUTER JOIN sys.schemas s ON t.schema_id = s.schema_id
GROUP BY t.Name, s.Name, p.Rows
ORDER BY [Totaal Ruimte (KB)] DESC;
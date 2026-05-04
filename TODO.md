# TODO's voor eindevaluatie

## Varia

### Kleine taken

- Vermeld bij individuele analyses pandas, PowerBI en machine learning je voor- en familienaam in de bestandsnaam van je script.

### Middelgrote taken

- Migreren naar docker compose en docker compose file in repo zetten

Belangrijk dat eerst volumes en backups werken zodat data zeker niet verloren gaat

## VM en databank

### Kleine taken

- 1.07 - Er werd aandacht besteed aan backups en/of een recovery-procedure. Deze wordt beschreven in de documentatie op GitHub.

.bak file

- 1.08 - Er wordt correct gebruikgemaakt van een .gitignore-bestand om o.a. data in bulk, .env- en .vscode-bestanden uit de repository te houden.

Controleren of hier niets redundant in staat.

### Middelgrote taken

- 1.05 - De databank werd op een productiewaardige manier opgezet (primary en foreign Keys voorzien, consistente naamgeving, nullable fields ...)

Hier moeten we nog die slowly changing  dimension toevoegen voor DimEmployee en modelijks nog iets. Deze aanpassing in SQL CLI doen en ook DDL.sql aanpassen zodat moest die opnieuw worden uitgevoerd alles hetzelfde is.

Kijk ook in general da de DDL.sql volledig overeenkomt met de up to date state van de DWH

- 1.06 - Bij gebruik van Docker maak je gebruik van volumes om de data persistent te maken.

Belangrijk om hier voorzichtig te zijn. Misschien copy maken van lopende container om veilig te experimenteren.

Onderzoeken welke van de twee volume types het beste is voor onse uc.

## Automatisatie en Data-Pipeline

### Kleine taken

- 2.01 - Er wordt gebruikgemaakt van uvof een andere virtual environment voor het uitvoeren van Python-scripts.

Kijken of dit zou werken op nieuwe omgeving. Is requirements.txt volledig/overbodig?

- 2.02 - De data rond weer, Blue-Bike en fietstelpalen wordt automatisch toegevoegd en/of bijgewerkt op de databank op de VM. Zie studiewijzer.

Main.py moet nog op cronjob

### Optionele taken

- 2.03 - Er wordt extra data automatisch toegevoegd aan de databank.

Ideeen:
    - parkeerdata gent ophalen
    - spoorwerken data
    - Andere fietsverhuurbedrijven bekijken: data.stad.gent deelfietsen

- 2.06 - Er zijn extra's voorzien (bovenop het normale functioneren van de pipeline) qua automatisatie in het ophalen van data, het verwerken ervan of het inladen in de databank. Deze extra's worden toegelicht in de documentatie en tijdens de eindevaluatie.

Ideeen:
    - Discord bot die status VM rapporteert.

## Web API

### Kleine taken

- 3.02 - De queries achter deze operaties werden geimplementeerd als Stored Procedures in SQL server - zie studiewijzer.

- 3.05 - Er is logging voorzien voor de REST API, zoals beschreven in de studiewijzer.

- 3.06 - Tijdens de eindevaluatie kunnen de verschillende operaties van de API vlot getoond worden (bijv. via Postman of een OpenAPI interface).

### Middelgrote taken

- 3.01 - Er is een functionerende REST API op de virtuele machine met de 5 functionaliteiten zoals bescheven in de studiewijzer.

- 3.03 - Er zijn extra resources en/of operaties voorzien binnen de REST API om de datawarehouse te bevragen. Deze zijn gedocumenteerd en werken zoals beschreven.

- 3.04 - De interface van de API is REST-compliant en wordt voldoende functionele controle op correcte invoer gedaan.

## Documentatie

### Kleine taken

- 4.04 - Tijdens de eindevaluatie kan worden toegelicht hoe de criteria van de opdracht (zie rest van de rubric) behaald werden en waarom bepaalde beslissingen m.b.t de VM genomen werden.

a.k.a project doornemen en alles op zeker niveau begrijpen.

### Middelgrote taken

- 4.02 - Er werd minimale documentatie (in de vorm van markdown-files op GitHub) toegevoegd met uitleg rond de opzet van de databank en de werking van de data pipeline.

- 4.03 - Er wordt uitgebreide documentatie voorzien voor alle deliverables rond databank, pipeline en Web API, met speciale aandacht voor de genomen ontwerpbeslissingen.1
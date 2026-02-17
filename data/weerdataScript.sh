#! /bin/bash

date=$(date -d yesterday +%F)
filename="weerdata.csv"

echo "downloading date for date: ${date}"

curl "https://opendata.meteo.be/service/ows?service=WFS&version=2.0.0&request=GetFeature&typenames=aws:aws_1day&outputformat=text/csv&CQL_FILTER=((BBOX(the_geom,3.074,49.620,6.073,51.348,%27EPSG:4326%27))%20AND%20(timestamp%20between%20%27""${date}""+00:00:00%27%20AND%20%27""${date}""+23:59:59%27))" > "${filename}"

echo "data save to ${filename}"

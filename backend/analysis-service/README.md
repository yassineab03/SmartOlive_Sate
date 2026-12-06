# Analysis service

À implémenter avec Spring Boot et PostgreSQL : demandes d'analyse, prévisions,
versions de modèle et signalements d'écart de vigueur. Récupère les observations
via orchard-service et appelle FastAPI. GET consulte une prévision enregistrée ;
POST demande un nouveau calcul.

Le modèle actuel prévoit le mois suivant à partir de six mois observés.
Les prévisions annuelles ou sur plusieurs années nécessitent une validation dédiée.
Le NDVI ne constitue pas un diagnostic de stress hydrique.

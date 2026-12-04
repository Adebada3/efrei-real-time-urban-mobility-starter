# Real-Time Urban Mobility Intelligence

**EFREI — M2 DE2 | Projet individuel CI/CD | Cheryle**

## 1. Présentation

Ce projet met en œuvre une chaîne de traitement de données de mobilité urbaine à Paris, depuis la collecte de données réelles jusqu'à leur visualisation, avec un pipeline CI/CD automatisé.

Les données de véhicules proviennent de [Dott GBFS](https://gbfs.api.ridedott.com/public/v2/paris/gbfs.json) et les données météorologiques de [Open-Meteo](https://api.open-meteo.com/v1/forecast).

Dépôt : https://github.com/Adebada3/efrei-real-time-urban-mobility-starter — branche `dev`.

## 2. Architecture

```mermaid
flowchart TD
    D[Dott GBFS] --> E[ETL Python / Pandas]
    M[Open-Meteo] --> E
    E --> P[PostgreSQL : état courant et KPI]
    E --> C[Cassandra : historique RF3]
    P --> A[FastAPI]
    C --> A
    A --> S[Streamlit]
    G[GitHub] --> J[Jenkins]
    J --> T[Pytest et SonarQube]
    T --> H[Docker Hub]
    H --> K[Docker Compose local]
    K --> V[Vérification du déploiement]
```

| Composant | Technologie et rôle |
|---|---|
| Collecte et transformation | Python, Pandas, Requests |
| Stockage courant | PostgreSQL 16, vues SQL pour les indicateurs |
| Historisation | Cassandra 4.1, trois nœuds, RF=3 |
| API | FastAPI, documentation Swagger |
| Visualisation | Streamlit, PyDeck, Plotly |
| Tests | Pytest, Coverage |
| Qualité | SonarQube, Quality Gate bloquant |
| CI/CD | Jenkins, GitHub, Docker Hub, Docker Compose |

## 3. Traitement des données

Le pipeline récupère les flux GBFS et la météo, normalise les types, les dates UTC, les niveaux de batterie et les autonomies, élimine les doublons et les coordonnées invalides, et traite les valeurs manquantes. La disponibilité tient compte des états de réservation et de désactivation. Les erreurs de collecte sont journalisées et le mode périodique permet de réessayer lors des cycles suivants.

L'ETL est exécuté toutes les 300 secondes par défaut. PostgreSQL conserve l'état courant des véhicules et les indicateurs agrégés ; Cassandra conserve les instantanés historiques des véhicules et des indicateurs de mobilité.

Le dashboard propose des KPI, des données météorologiques, une carte, des filtres, des graphiques et des vues historiques. Les couleurs de batterie sont rouge sous 20 %, orange de 20 à moins de 40 %, vert à partir de 40 %.

## 4. Organisation du dépôt

```text
.
├── starter/                  # Clients des API externes
├── data_pipeline/            # Extraction, nettoyage, transformation, chargement
├── database/
│   ├── postgres/             # Initialisation SQL
│   └── cassandra/            # Initialisation CQL
├── backend/                  # API FastAPI
├── frontend/                 # Dashboard Streamlit
├── tests/                    # Tests automatisés
├── docker/                   # Dockerfiles applicatifs
├── cicd/
│   ├── jenkins/              # Configuration Jenkins
│   ├── sonarqube/            # Configuration SonarQube
│   └── scripts/              # deploy.sh et verify.sh
├── docs/                     # Documentation et preuves (voir section 10)
├── docker-compose.yml        # Bases de données et réseau
├── docker-compose.app.yml    # Services applicatifs
├── docker-compose.prod.yml   # Images Docker Hub versionnées
├── sonar-project.properties
├── Jenkinsfile
├── .env.example
└── requirements.txt
```

## 5. Exécution locale

### Prérequis

Git, Docker avec Docker Compose v2, connexion Internet. Python 3.13 est nécessaire pour les tests hors Docker. Le projet a été développé et déployé sur macOS Apple Silicon (ARM64). Les images applicatives publiées sont ARM64 ; sur une autre architecture, privilégier la reconstruction locale ou une émulation compatible.

```bash
git clone -b dev https://github.com/Adebada3/efrei-real-time-urban-mobility-starter.git
cd efrei-real-time-urban-mobility-starter
cp .env.example .env
```

Modifier le mot de passe PostgreSQL dans `.env` avant le premier démarrage. Ne jamais publier ce fichier. Prévoir suffisamment de mémoire et d'espace disque pour les trois nœuds Cassandra.

### Lancement des images publiées

```bash
export IMAGE_TAG=acfe8f1
docker compose -f docker-compose.yml -f docker-compose.app.yml -f docker-compose.prod.yml pull backend frontend pipeline
docker compose -f docker-compose.yml -f docker-compose.app.yml -f docker-compose.prod.yml up -d --no-build
docker compose -f docker-compose.yml -f docker-compose.app.yml -f docker-compose.prod.yml ps -a
```

Attendre l'initialisation des trois nœuds Cassandra. Le conteneur `cassandra-init` doit terminer avec le code 0 : il s'agit d'une tâche d'initialisation, pas d'un service permanent.

Pour reconstruire localement les images à partir du code :

```bash
docker compose -f docker-compose.yml -f docker-compose.app.yml up -d --build
```

### Accès aux services

| Service | Adresse locale |
|---|---|
| Dashboard | http://localhost:8501 |
| API | http://localhost:8000 |
| Swagger | http://localhost:8000/docs |
| Santé API | http://localhost:8000/health |
| KPI | http://localhost:8000/kpis |
| Jenkins (si démarré) | http://localhost:8081 |
| SonarQube (si démarré) | http://localhost:9001 |

Ces URL sont accessibles depuis la machine qui exécute Docker. Elles ne constituent pas un hébergement public. Le déploiement utilise HTTP local, sans certificat TLS ni domaine public.

### Vérification et arrêt

```bash
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/kpis
curl -fsS http://localhost:8501/_stcore/health
docker logs --tail 30 mobility-pipeline
docker exec mobility-cassandra1 nodetool status
```

Pour arrêter sans supprimer les données :

```bash
docker compose -f docker-compose.yml -f docker-compose.app.yml -f docker-compose.prod.yml stop
```

Ne pas utiliser `down -v` si les données doivent être conservées.

## 6. API REST

| Route GET | Fonction |
|---|---|
| `/health` | Santé de PostgreSQL et Cassandra |
| `/vehicles` | Véhicules, filtres et pagination |
| `/vehicles/critical` | Véhicules à batterie critique |
| `/vehicles/{vehicle_id}` | Détail d'un véhicule |
| `/kpis` | Indicateurs globaux |
| `/weather` | Météo courante |
| `/history` | Historique agrégé |
| `/vehicles/{vehicle_id}/history` | Historique individuel |

Les paramètres et les réponses sont documentés dans Swagger.

## 7. Cassandra et résilience

Le cluster comporte trois nœuds dans `datacenter1`, répartis sur trois racks, avec `NetworkTopologyStrategy` et un facteur de réplication de 3. Les écritures historiques utilisent QUORUM.

| Situation testée | ONE | QUORUM | ALL |
|---|---|---|---|
| Trois nœuds actifs | Succès | Succès | Succès |
| Un nœud arrêté | Succès | Succès | Indisponible |
| Deux nœuds arrêtés | Succès | Indisponible | Indisponible |

La convergence a été vérifiée après redémarrage. Les trois nœuds sont revenus à l'état `UN` (Up Normal) et une lecture ALL a retrouvé les sept enregistrements de test. Un conflit d'adresses IP au redémarrage a été corrigé par des adresses statiques, sans supprimer les volumes persistants.

Voir `docs/cassandra-resilience.md` et les captures de la section 10.

## 8. Pipeline CI/CD

Le job Jenkins `Urban-Mobility-CICD` utilise le Jenkinsfile de la branche `dev`.

1. **Checkout** : récupération du code et du hash court du commit.
2. **Prepare Environment** : vérification de Docker et de l'environnement de déploiement.
3. **Run Tests** : Pytest, rapport JUnit, couverture minimale de 80 %.
4. **SonarQube and Quality Gate** : analyse et blocage en cas d'échec du contrôle qualité.
5. **Build Docker Images** : construction des images backend, frontend et pipeline.
6. **Publish Docker Hub** : publication des tags du commit et `latest`.
7. **Deploy** : téléchargement des images versionnées et déploiement Docker Compose sans reconstruction.
8. **Verify Deployment** : vérification de l'API, du frontend, des trois nœuds Cassandra, du conteneur ETL et de la présence de données.

Images publiées :

- https://hub.docker.com/r/cheryle/mobility-backend
- https://hub.docker.com/r/cheryle/mobility-frontend
- https://hub.docker.com/r/cheryle/mobility-pipeline

### Configuration Jenkins et SonarQube

Pour reproduire le CI/CD, configurer `cicd/sonarqube/.env` avec `SONAR_DB_PASSWORD`, démarrer SonarQube puis Jenkins avec leurs fichiers Compose respectifs. Le projet SonarQube utilise la clé `Urban-Mobility-Intelligence`. Configurer dans Jenkins les credentials `sonarqube-token` (Secret text) et `dockerhub-credentials` (Username with password/token), puis créer un job Pipeline from SCM sur la branche `dev` avec `Jenkinsfile` comme Script Path.

Le dossier de déploiement local contient les trois fichiers Compose, le dossier `database/`, un `.env` privé et `current-version`. Il est monté dans Jenkins au même chemin absolu que sur l'hôte. Adapter le chemin `DEPLOY_DIR` du Jenkinsfile et le montage dans `cicd/jenkins/docker-compose.yml` à la machine utilisée. La configuration locale Jenkins modifiée doit être appliquée avant le lancement du job. Les fichiers Compose du dossier de déploiement sont actuellement copiés manuellement depuis le dépôt.

Le socket Docker monté dans Jenkins permet de piloter Docker sur l'hôte ; cet accès privilégié est réservé à cet environnement local de confiance. Les identifiants Docker Hub et SonarQube sont stockés dans Jenkins, pas dans le code.

### Rollback

`cicd/scripts/deploy.sh` mémorise le dernier tag validé dans `current-version`. En cas d'échec du déploiement ou de sa vérification interne, le script tente de redéployer ce tag et signale l'échec du build. Ce mécanisme est implémenté mais son scénario d'échec n'a pas été testé. Il ne restaure pas les données ni les schémas des bases. Le stage de vérification supplémentaire ne déclenche pas lui-même un rollback.

## 9. Résultats obtenus

- Tests locaux : 172 tests réussis, couverture de 89,60 % (mesure réalisée avant les derniers ajouts CI/CD).
- Quality Gate SonarQube : validé.
- Jenkins build n°3 : `Finished: SUCCESS`, le 4 décembre 2026.
- Version automatiquement déployée : `acfe8f1`.
- Cassandra : trois nœuds opérationnels, tests de cohérence et de résilience réalisés.

Exemple de données observées lors de la vérification du build n°3 :

| Indicateur | Valeur |
|---|---:|
| Véhicules recensés | 4 997 |
| Véhicules disponibles | 4 997 |
| Véhicules critiques | 490 |
| Batterie moyenne | 52,44 % |
| Autonomie moyenne | 38,40 km |
| Dernière ingestion (UTC) | 2026-12-04 21:44:21 |

Ces valeurs sont des instantanés des données réelles et évoluent au fil des collectes. Une capture ultérieure du dashboard affiche 5 013 véhicules.

Pour reproduire les tests localement :

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest --cov --cov-report=term-missing --cov-report=xml --junitxml=test-results.xml
```

## 10. Captures d'écran et preuves

Les preuves visuelles sont à regrouper dans `docs/screenshots/` selon l'organisation suivante. Les chemins ci-dessous sont une convention de classement pour la remise ; ils doivent correspondre aux fichiers effectivement ajoutés au dépôt.

| Dossier | Contenu |
|---|---|
| `docs/screenshots/cassandra/` | Cluster sain, panne d'un nœud, convergence, panne de deux nœuds, restauration |
| `docs/screenshots/dashboard/` | KPI, météo, carte, filtres et historique Streamlit |
| `docs/screenshots/api/` | Swagger, santé et réponses API |
| `docs/screenshots/tests/` | Pytest et couverture |
| `docs/screenshots/sonarqube/` | Quality Gate et métriques qualité |
| `docs/screenshots/jenkins/` | Build n°3, huit stages et console SUCCESS |
| `docs/screenshots/docker/` | Images Docker Hub et conteneurs déployés |

Les cinq captures Cassandra à classer sont `01-cluster-healthy.png`, `02-one-node-down.png`, `03-replica-convergence.png`, `04-two-nodes-down.png` et `05-cluster-restored.png`.

Les captures ne doivent contenir ni tokens, ni mots de passe, ni informations personnelles étrangères au projet.

## 11. Périmètre et limites

Le déploiement automatisé local avec Docker Compose est opérationnel. Kubernetes n'a pas été mis en œuvre, conformément à la dispense communiquée par l'enseignant. Il n'y a pas d'hébergement distant ni de HTTPS public.

Le monitoring technique Prometheus/Grafana n'a pas été finalisé. Les contrôles de santé, les logs Docker et Jenkins ainsi que le dashboard métier sont disponibles, mais ne remplacent pas cette instrumentation. Le rollback reste à tester en situation d'échec, la synchronisation des configurations de déploiement reste manuelle et la vérification automatique ne contrôle pas encore explicitement la fraîcheur des données. La portabilité de la configuration Jenkins reste à améliorer.

## 12. Conclusion

Le projet démontre une chaîne de données de mobilité réelle, un stockage distribué résilient, une API et un dashboard interactif, ainsi qu'un pipeline CI/CD allant du code source au déploiement automatique d'images versionnées et à la vérification de l'application.


# Tests de résilience Cassandra

## 1. Contexte et objectif

Dans le cadre du projet Real-Time Urban Mobility Intelligence,
Apache Cassandra est utilisé pour conserver l'historique
des observations des véhicules et des indicateurs de mobilité.

L'objectif de ces expériences est de vérifier :

- La réplication des données entre les trois noeuds.
- La disponibilité du cluster en cas de panne.
- Le comportement des niveaux de cohérence ONE, QUORUM et ALL.
- La récupération des données après le redémarrage d'un noeud.
- La convergence des répliques.
- La restauration complète du cluster après plusieurs pannes.

Les expériences ont été réalisées le 4 décembre 2026.

## 2. Architecture du cluster

| Caractéristique | Configuration |
|-----------------|---------------|
| Nom du cluster | MobilityCluster |
| Version Cassandra | 4.1.12 |
| Datacenter | datacenter1 |
| Nombre de noeuds | 3 |
| Nombre de racks | 3 |
| Keyspace | mobility |
| Facteur de réplication | 3 |
| Stratégie de réplication | NetworkTopologyStrategy |
| Infrastructure | Docker Compose |
| Stockage | Volumes Docker persistants |

Les trois noeuds Cassandra sont exécutés dans des
conteneurs distincts :

- cassandra1 : rack1
- cassandra2 : rack2
- cassandra3 : rack3

Chaque noeud possède son propre identifiant et son
propre espace de stockage.

Avec un facteur de réplication RF = 3, chaque donnée
du keyspace mobility possède trois répliques.

## 3. Niveaux de cohérence

### ONE

Une seule réplique doit répondre pour valider une opération.

Ce niveau privilégie la disponibilité, mais ne garantit
pas systématiquement la lecture de la dernière valeur écrite.

### QUORUM

La majorité des répliques doit répondre.

La formule utilisée est :

QUORUM = floor(RF / 2) + 1

Avec RF = 3 :

QUORUM = 2

Ce niveau représente un compromis entre disponibilité
et cohérence.

### ALL

Toutes les répliques doivent répondre.

Avec RF = 3, les trois répliques doivent être disponibles.

Ce niveau impose une cohérence plus stricte, mais réduit
la disponibilité en cas de panne.

## 4. Protocole expérimental

Les expériences sont réalisées dans la table
mobility.replication_test afin de ne pas modifier
les données métier du projet.

Cette table contient :

- test_id : identifiant du test.
- message : description du résultat.
- created_at : date et heure de création.

Les opérations sont réalisées avec cqlsh.

L'état des noeuds est contrôlé avec nodetool status.

Signification des états :

- UN : Up / Normal.
- DN : Down / Normal.

Les heures présentées dans les résultats sont en UTC.

## 5. Expérience 1 : cluster entièrement opérationnel

### Objectif

Vérifier que les lectures et écritures fonctionnent
avec les trois niveaux de cohérence lorsque les trois
noeuds sont disponibles.

### Commandes exécutées

```bash
docker compose exec cassandra1 cqlsh
```

```sql
USE mobility;

CONSISTENCY ONE;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES ('healthy-one', 'ONE OK', toTimestamp(now()));

SELECT * FROM replication_test
WHERE test_id = 'healthy-one';

CONSISTENCY QUORUM;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES ('healthy-quorum', 'QUORUM OK', toTimestamp(now()));

SELECT * FROM replication_test
WHERE test_id = 'healthy-quorum';

CONSISTENCY ALL;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES ('healthy-all', 'ALL OK', toTimestamp(now()));

SELECT * FROM replication_test
WHERE test_id = 'healthy-all';
```

### Résultats observés

| Cohérence | Ecriture | Lecture | Heure UTC |
|-----------|----------|---------|-----------|
| ONE | Réussie | Réussie | 12:29:05 |
| QUORUM | Réussie | Réussie | 12:29:16 |
| ALL | Réussie | Réussie | 12:29:29 |

Les trois enregistrements ont été créés et retrouvés :

- healthy-one : ONE OK
- healthy-quorum : QUORUM OK
- healthy-all : ALL OK

### Interprétation

Lorsque les trois répliques sont disponibles,
les trois niveaux de cohérence fonctionnent normalement.

Le comportement observé correspond au comportement attendu.

### Preuve expérimentale

![Cluster opérationnel](evidence/cassandra/01-cluster-healthy.png)

## 6. Expérience 2 : panne d'un noeud

### Objectif

Vérifier la disponibilité du cluster lorsque l'un
des trois noeuds Cassandra est indisponible.

### Simulation de panne

```bash
docker compose stop cassandra3

docker compose exec cassandra1 nodetool status

docker compose exec cassandra1 cqlsh
```

### Commandes exécutées

```sql
USE mobility;

CONSISTENCY ONE;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES (
    'failure-one',
    'ONE avec 2 noeuds',
    toTimestamp(now())
);

SELECT * FROM replication_test
WHERE test_id = 'failure-one';

CONSISTENCY QUORUM;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES (
    'failure-quorum',
    'QUORUM avec 2 noeuds',
    toTimestamp(now())
);

SELECT * FROM replication_test
WHERE test_id = 'failure-quorum';

CONSISTENCY ALL;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES (
    'failure-all',
    'ALL avec 2 noeuds',
    toTimestamp(now())
);

SELECT * FROM replication_test
WHERE test_id = 'healthy-all';
```

### Résultats observés

| Cohérence | Ecriture | Lecture |
|-----------|----------|---------|
| ONE | Réussie | Réussie |
| QUORUM | Réussie | Réussie |
| ALL | Echec | Echec |

Les enregistrements suivants ont été créés :

| Identifiant | Heure UTC | Message |
|-------------|-----------|---------|
| failure-one | 12:31:41 | ONE avec 2 noeuds |
| failure-quorum | 12:32:09 | QUORUM avec 2 noeuds |

Pour le niveau ALL, Cassandra a retourné une exception
Unavailable, encapsulée dans une erreur NoHostAvailable.

Informations observées dans le message d'erreur :

```text
Cannot achieve consistency level ALL

consistency: ALL
required_replicas: 3
alive_replicas: 2
```

L'écriture avec ALL a échoué.

La lecture d'un enregistrement existant avec ALL
a également échoué.

### Interprétation

Avec deux noeuds disponibles :

- ONE fonctionne car une seule réplique est nécessaire.
- QUORUM fonctionne car deux répliques sont nécessaires.
- ALL échoue car trois répliques sont nécessaires.

Le cluster reste donc disponible avec ONE et QUORUM
malgré la perte d'un noeud.

Les erreurs obtenues avec ALL sont attendues et
confirment le respect du niveau de cohérence demandé.

### Preuve expérimentale

![Panne d'un noeud](evidence/cassandra/02-one-node-down.png)

## 7. Expérience 3 : redémarrage et convergence

### Objectif

Vérifier que le noeud Cassandra 3 récupère les données
écrites pendant son indisponibilité.

### Redémarrage du noeud

```bash
docker compose start cassandra3

docker compose exec cassandra1 nodetool status
```

Afin de vérifier la présence effective des données
sur Cassandra 3, les deux autres noeuds ont ensuite
été arrêtés.

```bash
docker compose stop cassandra1 cassandra2

docker compose exec cassandra3 nodetool status
```

### Etat observé du cluster

| Noeud | Rack | Etat |
|-------|------|------|
| cassandra1 | rack1 | DN |
| cassandra2 | rack2 | DN |
| cassandra3 | rack3 | UN |

Cassandra 3 est alors le seul noeud disponible.

### Commandes exécutées

```bash
docker compose exec cassandra3 cqlsh
```

```sql
USE mobility;

CONSISTENCY ONE;

SELECT * FROM replication_test
WHERE test_id = 'failure-quorum';

SELECT * FROM replication_test
WHERE test_id = 'failure-one';
```

### Résultats observés

Les deux enregistrements ont été retrouvés :

| Identifiant | Message | Lecture |
|-------------|---------|---------|
| failure-quorum | QUORUM avec 2 noeuds | Réussie |
| failure-one | ONE avec 2 noeuds | Réussie |

Les dates de création correspondent aux écritures
effectuées pendant l'indisponibilité de Cassandra 3.

### Interprétation

Les données écrites pendant la panne sont désormais
présentes sur Cassandra 3.

Puisque Cassandra 1 et Cassandra 2 sont arrêtés,
les lectures réussies démontrent que Cassandra 3
possède effectivement les données testées.

Cassandra dispose notamment de mécanismes permettant
la convergence des répliques :

- Hinted handoff.
- Read repair.
- Réparation anti-entropie.

Cette expérience démontre la convergence effective
des deux enregistrements testés.

Les captures ne permettent cependant pas d'identifier
avec certitude le mécanisme précis ayant assuré
cette convergence.

### Preuve expérimentale

![Convergence des répliques](evidence/cassandra/03-replica-convergence.png)

## 8. Expérience 4 : panne de deux noeuds

### Objectif

Evaluer la disponibilité du cluster lorsqu'un seul
noeud Cassandra reste opérationnel.

### Configuration expérimentale

Les noeuds Cassandra 1 et Cassandra 2 sont arrêtés.

Seul Cassandra 3 est disponible.

Le facteur de réplication reste égal à 3.

### Commandes exécutées

```sql
USE mobility;

CONSISTENCY ONE;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES (
    'two-down-one',
    'ONE avec 1 noeud',
    toTimestamp(now())
);

SELECT * FROM replication_test
WHERE test_id = 'two-down-one';

CONSISTENCY QUORUM;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES (
    'two-down-quorum',
    'QUORUM avec 1 noeud',
    toTimestamp(now())
);

SELECT * FROM replication_test
WHERE test_id = 'healthy-all';

CONSISTENCY ALL;

INSERT INTO replication_test
(test_id, message, created_at)
VALUES (
    'two-down-all',
    'ALL avec 1 noeud',
    toTimestamp(now())
);

SELECT * FROM replication_test
WHERE test_id = 'healthy-all';
```

### Résultats observés

| Cohérence | Ecriture | Lecture |
|-----------|----------|---------|
| ONE | Réussie | Réussie |
| QUORUM | Echec | Echec |
| ALL | Echec | Echec |

L'enregistrement two-down-one a été créé
à 12:49:03 UTC.

Message enregistré :

ONE avec 1 noeud

Pour QUORUM, l'erreur suivante a été observée :

```text
Cannot achieve consistency level QUORUM

consistency: QUORUM
required_replicas: 2
alive_replicas: 1
```

Pour ALL, l'erreur suivante a été observée :

```text
Cannot achieve consistency level ALL

consistency: ALL
required_replicas: 3
alive_replicas: 1
```

Les lectures et écritures avec QUORUM et ALL
ont toutes échoué comme prévu.

### Interprétation

Avec un seul noeud disponible :

- ONE reste opérationnel.
- QUORUM ne peut plus atteindre la majorité.
- ALL ne peut plus contacter toutes les répliques.

Cette expérience illustre le compromis entre
disponibilité et cohérence dans un système distribué.

Le cluster peut encore accepter certaines opérations
avec ONE, mais les opérations nécessitant QUORUM
ou ALL ne sont plus disponibles.

### Preuve expérimentale

![Panne de deux noeuds](evidence/cassandra/04-two-nodes-down.png)

## 9. Expérience 5 : restauration complète du cluster

### Objectif

Redémarrer les noeuds arrêtés et vérifier que les
données écrites pendant les pannes restent accessibles.

### Redémarrage

```bash
docker compose start cassandra1

docker compose start cassandra2
```

### Incident rencontré

Pendant la restauration, Docker Compose a retourné
l'erreur suivante :

```text
Container mobility-cassandra1 Error

dependency failed to start:
container mobility-cassandra1 is unhealthy
```

Le démarrage de Cassandra 2 était bloqué par
la dépendance configurée envers Cassandra 1.

Cette situation met en évidence une limite de
l'ordre de démarrage imposé par Docker Compose.

Le diagnostic a consisté à vérifier :

- L'état des conteneurs.
- Les journaux Cassandra.
- L'état du healthcheck.
- La disponibilité des noeuds.

Le démarrage direct du conteneur Cassandra 2,
sans attendre la dépendance Docker Compose,
a également été proposé comme solution :

```bash
docker start mobility-cassandra2
```

La commande exacte ayant permis de résoudre
l'incident reste à confirmer.

La restauration finale du cluster a néanmoins
été vérifiée avec succès.

### Vérification du cluster

```bash
docker compose exec cassandra3 nodetool status
```

### Etat final observé

| Noeud | Adresse IP interne | Rack | Etat |
|-------|--------------------|------|------|
| cassandra1 | 172.27.0.2 | rack1 | UN |
| cassandra2 | 172.27.0.3 | rack2 | UN |
| cassandra3 | 172.27.0.4 | rack3 | UN |

Les trois noeuds sont de nouveau disponibles.

Les adresses IP internes Docker peuvent changer
lors des redémarrages. Les identifiants des noeuds
permettent de suivre leur identité dans le cluster.

### Vérification des données

```bash
docker compose exec cassandra1 cqlsh
```

```sql
USE mobility;

CONSISTENCY ALL;

SELECT * FROM replication_test
WHERE test_id = 'two-down-one';

SELECT * FROM replication_test;
```

### Résultats observés

La donnée two-down-one, écrite lorsque Cassandra 3
était le seul noeud disponible, a été retrouvée
avec le niveau de cohérence ALL.

La lecture complète de la table replication_test
a retourné sept enregistrements.

| Identifiant | Heure UTC | Message |
|-------------|-----------|---------|
| initial-test | 11:09:45 | Cluster Cassandra operationnel |
| healthy-one | 12:29:05 | ONE OK |
| healthy-quorum | 12:29:16 | QUORUM OK |
| healthy-all | 12:29:29 | ALL OK |
| failure-one | 12:31:41 | ONE avec 2 noeuds |
| failure-quorum | 12:32:09 | QUORUM avec 2 noeuds |
| two-down-one | 12:49:03 | ONE avec 1 noeud |

Les enregistrements correspondant aux écritures
ayant échoué ne sont pas présents dans le résultat :

- failure-all
- two-down-quorum
- two-down-all

### Interprétation

Le cluster a retrouvé son fonctionnement distribué
après le redémarrage des noeuds.

Les sept enregistrements issus des écritures réussies
sont accessibles après la restauration.

La lecture avec ALL démontre que les trois répliques
ont répondu à l'opération de lecture.

Les résultats sont compatibles avec une convergence
des répliques après les différentes pannes.

Aucune perte des données de test dont l'écriture
avait réussi n'a été observée.

### Preuve expérimentale

![Cluster restauré](evidence/cassandra/05-cluster-restored.png)

## 10. Synthèse des résultats expérimentaux

### Résultats des écritures

| Scenario | ONE | QUORUM | ALL |
|----------|-----|--------|-----|
| 3 noeuds disponibles | OK | OK | OK |
| 2 noeuds disponibles | OK | OK | Echec |
| 1 noeud disponible | OK | Echec | Echec |
| Cluster restauré | Non retesté | Non retesté | Non retesté |

### Résultats des lectures

| Scenario | ONE | QUORUM | ALL |
|----------|-----|--------|-----|
| 3 noeuds disponibles | OK | OK | OK |
| 2 noeuds disponibles | OK | OK | Echec |
| 1 noeud disponible | OK | Echec | Echec |
| Cluster restauré | Non retesté | Non retesté | OK |

### Comparaison avec les résultats théoriques

| Cohérence | Répliques nécessaires | Pannes tolérées |
|-----------|-----------------------|-----------------|
| ONE | 1 | 2 |
| QUORUM | 2 | 1 |
| ALL | 3 | 0 |

Tous les résultats observés lors des scénarios
de panne correspondent aux résultats théoriques.

## 11. Choix du niveau de cohérence pour le projet

Le niveau QUORUM a été retenu pour les écritures
du pipeline ETL dans Cassandra.

Ce choix permet :

- De confirmer les écritures auprès de deux répliques.
- De conserver une disponibilité en cas de panne
  d'un noeud.
- De limiter les risques de lecture de données
  obsolètes lorsque les lectures utilisent aussi QUORUM.
- De maintenir un compromis entre cohérence
  et disponibilité.

Avec RF = 3 :

W = 2
R = 2

La condition suivante est satisfaite :

W + R > RF

2 + 2 > 3

Les ensembles de répliques participant à une écriture
QUORUM et à une lecture QUORUM se recouvrent.

En cas de panne de deux noeuds, le pipeline configuré
avec QUORUM ne peut plus confirmer ses écritures
dans Cassandra.

Cette indisponibilité est volontairement acceptée
afin de respecter le niveau de cohérence choisi.

## 12. Limites et améliorations possibles

### Infrastructure locale

Les trois noeuds Cassandra sont exécutés sur
une seule machine physique avec Docker Compose.

Les expériences simulent des pannes de noeuds,
mais pas la perte complète de la machine hôte.

Les trois racks sont logiques et ne correspondent
pas à trois infrastructures physiques indépendantes.

### Orchestration

L'incident rencontré pendant le redémarrage
met en évidence une dépendance au healthcheck
de Cassandra 1.

Une amélioration possible consiste à rendre
la procédure de restauration moins dépendante
de l'ordre de démarrage des conteneurs.

### Convergence

Les tests confirment la récupération des
enregistrements sélectionnés.

Ils ne constituent pas une vérification exhaustive
de toutes les partitions et de toutes les données
historiques du cluster.

### Déploiement

Le déploiement expérimental repose sur Docker Compose.

Une migration vers une VM Ubuntu est envisagée
pour disposer d'un environnement de déploiement
distinct de la machine de développement.

Cette approche constitue une alternative à
l'infrastructure Kubernetes demandée dans le
cahier des charges et nécessite une validation
pédagogique.

## 13. Conclusion

Les expériences réalisées démontrent le bon
fonctionnement du cluster Cassandra à trois noeuds
avec un facteur de réplication égal à 3.

Les tests ont permis de vérifier :

- Le fonctionnement des niveaux ONE, QUORUM et ALL.
- La disponibilité du cluster avec un noeud arrêté.
- Le comportement du cluster avec deux noeuds arrêtés.
- La récupération des données sur un noeud redémarré.
- La restauration complète des trois noeuds.
- La conservation des enregistrements de test
  dont l'écriture avait réussi.

Les erreurs observées avec QUORUM et ALL lors
des pannes correspondent au comportement attendu
d'Apache Cassandra.

Le choix de QUORUM pour l'historisation des données
de mobilité est ainsi justifié expérimentalement.

Le cluster est de nouveau opérationnel et peut
être utilisé pour les prochaines étapes du projet.

## 14. Preuves expérimentales

Les captures d'écran sont disponibles dans :

docs/evidence/cassandra/

- 01-cluster-healthy.png
- 02-one-node-down.png
- 03-replica-convergence.png
- 04-two-nodes-down.png
- 05-cluster-restored.png

## Reproduire le projet sur une nouvelle machine

### Prérequis

- Git
- Python, dans la version indiquée dans `.python-version`
- UV
- Docker Desktop

### Installation des dépendances

Après avoir cloné le dépôt, se placer à la racine du projet et exécuter :

```bash
uv sync
```

### Démarrage de PostgreSQL

Démarrer Docker Desktop, puis exécuter :

```bash
docker compose up -d
docker compose ps
```

### Configuration de l'environnement

Créer un fichier `.env` à partir du fichier `.env.exemple`.

Sous Windows (PowerShell) :

```powershell
Copy-Item .env.exemple .env
```

Sous Linux ou macOS :

```bash
cp .env.exemple .env
```

Renseigner la variable `ANNUAIRE_BASE_URL` avec les paramètres de connexion à PostgreSQL.

Le fichier `.env` ne doit jamais être ajouté au dépôt Git.

### Récupération des données

Les fichiers de données ne sont pas versionnés dans Git.

Pour récupérer les données de l'annuaire :

```bash
uv run python ingestion_tp5.py
```

### Chargement des données dans PostgreSQL

```bash
uv run python chargement_tp6.py
```

### Ajout des coordonnées géographiques

Pour permettre l'affichage des établissements sur la carte :

```bash
uv run python ajouter_coordonnees_tp6.py
```

### Lancement de l'application

```bash
uv run streamlit run app.py
```

L'application est accessible à l'adresse :

http://localhost:8501

### Tests unitaires

```bash
uv run pytest
```

Résultat obtenu lors de la séance 7 : 15 tests réussis.

### Couverture des tests

```bash
uv run pytest --cov=annuaire_project.analyse --cov=annuaire_project.modele --cov=annuaire_project.lecture --cov-report=term-missing
```

Couverture mesurée lors de la séance 7 : 77 % sur les trois modules étudiés.

### Vérification de la qualité du code

```bash
uv run ruff check src/ tests/ bancs/
uv run ruff format --check src/ tests/ bancs/
```

### Vérification du dépôt Git

```bash
uv run python outils/checkup_git.py .
```

### Mesures de performance

Profilage du chargement :

```bash
uv run python bancs/profiler_chargement.py
```

Comparaison avant et après optimisation :

```bash
uv run python bancs/comparer_optimisation.py
```

Comparaison du parallélisme :

```bash
uv run python bancs/comparer_parallelisme.py
```

Les bancs de chargement nécessitent également le fichier `donnees/brut/annuaire_complet.csv`. Celui-ci doit être obtenu à partir des données sources de l'annuaire avant leur exécution.

Les résultats expérimentaux et les conclusions sont disponibles dans `MESURES.md`.

### Bilan de la séance 7

- 15 tests unitaires réussis.
- 77 % de couverture sur les trois modules étudiés.
- Aucune erreur Ruff sur les dossiers contrôlés.
- Gain de chargement expérimental de 13,70 %.
- Accélération de 7,50 fois des attentes réseau avec les threads.
- Accélération de 3,17 fois des calculs géographiques avec les processus.
- Fonctionnement de Streamlit vérifié sur un clone neuf.
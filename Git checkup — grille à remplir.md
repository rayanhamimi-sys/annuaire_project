# Git checkup — grille à remplir

**Binôme :** Rayan Hamimi

**Dépôt :** annuaire-project  
**Date :** 07/12/2026

---

## Comment la remplir

1. À la racine de votre dépôt : `python3 outils/checkup_git.py .`
2. Reportez ci-dessous. Une case cochée doit correspondre à une ligne verte du rapport.
3. Les trois dernières lignes sont les seules qui comptent vraiment : **ce que vous corrigez, et quand.**

Le script ne modifie rien. Il lit.

---

## 1. Secrets

| | Constat | État |
|---|---|---|
| ☑ | Aucun fichier de secrets suivi aujourd'hui | OK |
| ☑ | Aucun fichier de secrets **jamais** ajouté dans l'historique | OK |
| ☑ | Aucune URL de connexion avec mot de passe dans un fichier suivi | OK |
| ☑ | Aucune clé d'API dans un fichier suivi | OK |

> Si une case n'est pas cochée : **le secret concerné est à changer**, sur le service concerné. Pas à supprimer du dépôt — à changer. Un objet poussé reste accessible par son empreinte, même devenu inatteignable.

**Secret(s) à faire tourner, et où :** Aucun secret détecté.

---

## 2. `.gitignore`

| | Constat |
|---|---|
| ☑ | Les motifs essentiels sont présents : `.venv`, `__pycache__`, `.env`, `donnees/`, `.DS_Store` |
| ☑ | Aucun fichier **suivi** alors qu'il est dans `.gitignore` |

> Le second point est le piège classique. **`.gitignore` ne s'applique qu'aux fichiers non suivis.** Pour un fichier déjà entré : `git rm --cached <fichier>`, puis on commite la suppression.

**Fichiers à sortir de l'index :** Aucun.

**Correction effectuée le 07/12/2026 :** ajout de `.DS_Store` au fichier `.gitignore`.

---

## 3. Ce qui n'a rien à faire dans un dépôt

| | Constat |
|---|---|
| ☑ | Pas de `.DS_Store`, `Thumbs.db`, `__pycache__`, `.venv` suivis |
| ☑ | Aucun fichier de données de plus de 1 Mo suivi |
| ☐ | Les carnets suivis n'embarquent pas leurs sorties |

> Les données ne se versionnent pas avec le code : **elles se retéléchargent**. C'est tout l'intérêt de votre `ingestion.py`.

La vérification des sorties des carnets reste à effectuer.

---

## 4. Est-ce que ça se rejoue sur une autre machine ?

| | Constat |
|---|---|
| ☑ | `uv.lock` (ou équivalent) est suivi |
| ☑ | La version de Python est fixée dans le dépôt (`.python-version`) |
| ☑ | Un `.env.exemple` dit quelles variables définir |
| ☑ | Le `README` documente **l'installation** et **le lancement** |

**Test décisif, à faire pour de vrai :**

```bash
cd /tmp && git clone <votre-url> essai && cd essai
uv sync && uv run streamlit run app.py
```

☐ Ça marche sur un clone neuf, sans rien copier à la main.

Si ça ne marche pas, écrivez ce qui a manqué — c'est exactement ce qui manquera au jury :

Test sur un clone neuf restant à effectuer.

**Correction effectuée le 07/12/2026 :** ajout du fichier `.env.exemple` au dépôt Git.

---

## 5. Poids du dépôt

| | Mesure | Valeur |
|---|---|---|
| | Code suivi | 737,1 ko |
| | Dossier `.git` | 629,2 ko |
| | Plus gros objet de l'historique | `uv.lock` — 585,0 ko |
| ☑ | Aucun objet de plus de 10 Mo dans l'historique | OK |
| ☑ | Aucune référence de sauvegarde ne retient d'anciens objets | OK |

> Un dépôt qui pèse plus de vingt fois son code a avalé quelque chose. Et **supprimer la référence ne libère rien** : il faut ensuite `git reflog expire --expire=now --all && git gc --prune=now`.

---

## 6. Historique — c'est là que se lit la contribution de chacun

| Auteur | Commits | Part |
|---|---|---|
| Rayan Hamimi | 10 | 100 % |
| | | |

| | Constat |
|---|---|
| ☐ | **Les deux membres** apparaissent dans l'historique |
| ☐ | Aucun des deux ne pèse plus de 80 % |
| ☑ | Les messages disent l'intention, pas « update » ou « fix » |
| ☑ | Aucun commit ne touche plus de 25 fichiers |

> Un historique où une seule personne apparaît raconte un projet fait par une seule personne. Si la répartition réelle n'est pas celle que montre Git, c'est maintenant qu'il faut le dire — pas en soutenance.
>
> Même nom, deux adresses de courriel ? Git compte deux auteurs. Un fichier `.mailmap` le corrige.

**Observation :** un seul auteur apparaît actuellement dans l'historique Git.

---

## 7. Outillage — c'est le programme de cette séance et de la suivante

| | Constat | Séance |
|---|---|---|
| ☑ | `ruff` est **configuré** (`[tool.ruff]`, avec un `select` choisi) | 7 |
| ☑ | `mypy` est configuré | déjà fait |
| ☑ | `pytest` est installé **et** configuré (`pythonpath`) | 7 |
| ☑ | Il y a des tests dans `tests/` | 7 |
| ☐ | Il y a un `Dockerfile` | 8 |
| ☐ | Il y a une chaîne d'intégration continue | 8 |

> **Attention à `ruff`.** Sans section `[tool.ruff]`, il n'applique que ses règles par défaut : `E4`, `E7`, `E9`, `F`. Sur le projet de démonstration, `ruff check .` annonce *All checks passed* — et `ruff check . --select E,W,F,I,N,UP,B,SIM,C4,PTH,RET,PL` sort **83 erreurs**.
>
> « Ruff passe » veut dire « je ne lui ai rien demandé ».

**Résultats obtenus lors de la séance 7 :**

- Ruff : aucune erreur sur `src/`, `tests/` et `bancs/`.
- Formatage : 20 fichiers correctement formatés.
- Pytest : 15 tests réussis, aucun échec.
- Couverture : 77 % sur les trois modules étudiés.
- Quatre fichiers de tests suivis par Git.

---

## Les trois actions, datées

Pas dix. Trois. Les points bloquants du rapport d'abord.

| | Action | Qui | Avant le |
|---|---|---|---|
| 1 | Compléter le `.gitignore` et ajouter `.env.exemple` — réalisé | Rayan | 07/12 |
| 2 | Installer et configurer pytest, écrire les tests et corriger les quatre anomalies — réalisé | Rayan | 07/12 |
| 3 | Configurer Ruff et corriger les 21 erreurs détectées — réalisé | Rayan | 07/12 |

**Bilan du Git checkup :**

- Contrôle initial : 12/15.
- Dernier contrôle : 14/15.
- Aucun point bloquant.
- Un seul avertissement restant : auteur unique dans l'historique.

**Signatures :** ..................................   ..................................
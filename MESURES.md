# Mesures — Séance 7

**Auteur :** Rayan Hamimi  
**Date :** 07/12/2026  
**Projet :** annuaire-project

## 1. Où part le temps

### Hypothèse avant les mesures

Je supposais que la validation avec Pydantic était l'étape la plus coûteuse du chargement, car chaque établissement doit être validé individuellement.

### Conditions expérimentales

- Système d'exploitation : Windows.
- Nombre de cœurs logiques : 8.
- Nombre d'établissements : 68 558.
- Nombre de colonnes du CSV : 71.
- Trois passages par mesure, avec conservation du temps minimum pour le profilage et la comparaison de l'optimisation.

### Résultats

| Étape | Coût propre | Part |
|---|---:|---:|
| Lire les octets du disque | 0,0198 s | 1,34 % |
| Découper le CSV | 0,7627 s | 51,61 % |
| Nommer les colonnes | 0,2591 s | 17,53 % |
| Construire le dict de champs | 0,1825 s | 12,35 % |
| Valider avec Pydantic | 0,2536 s | 17,16 % |
| **Total** | **1,4777 s** | **100 %** |

- Établissements traités : 68 558.
- Établissements validés : 68 308.
- Établissements rejetés : 250.

### Analyse du profil cProfile

| Fonction | Temps propre |
|---|---:|
| decouper_csv | 0,750 s |
| nommer_colonnes | 0,452 s |
| validate_python | 0,176 s |
| model_validate | 0,158 s |
| valider_pydantic | 0,155 s |
| construire_champs | 0,102 s |

Mon hypothèse initiale était incorrecte. Le découpage du CSV représente 51,61 % du temps total, contre 17,16 % pour la validation avec Pydantic.

Le découpage du CSV et le nommage des colonnes représentent ensemble environ 69 % du temps de chargement.

## 2. Ce qu'on a optimisé

L'optimisation consiste à construire les dictionnaires avec les huit colonnes nécessaires au modèle Etablissement, plutôt qu'avec les 71 colonnes du fichier CSV.

Les indices des colonnes utiles sont calculés une seule fois avant le parcours des établissements.

### Première comparaison

| Indicateur | Avant | Après |
|---|---:|---:|
| Temps total | 1,4777 s | 2,6558 s |
| Nommage des colonnes | 0,2591 s | 0,0992 s |
| Établissements validés | 68 308 | 68 308 |
| Établissements rejetés | 250 | 250 |

La première comparaison montre une amélioration du nommage des colonnes, mais une augmentation du temps total.

Des variations importantes sont également observées sur des fonctions qui n'ont pas été modifiées. J'ai donc décidé de réaliser une comparaison complémentaire dans des conditions plus homogènes.

### Deuxième comparaison

Le script `bancs/comparer_optimisation.py` compare les deux versions dans une même exécution, en alternant leur ordre de passage.

| Passage | Avant | Après |
|---|---:|---:|
| 1 | 3,3209 s | 2,8905 s |
| 2 | 2,2546 s | 2,2539 s |
| 3 | 1,7816 s | 1,5376 s |
| **Minimum** | **1,7816 s** | **1,5376 s** |

### Gain obtenu

- Temps économisé : 0,2440 seconde.
- Réduction du temps de chargement : 13,70 %.
- Facteur d'accélération : 1,16.
- Égalité des résultats produits : vérifiée sur les trois passages.
- Nombre d'établissements validés et rejetés : inchangé.

Cette optimisation est retenue dans le banc de mesure, car elle réduit le temps de chargement sans modifier les établissements validés.

## 3. Comparaison du parallélisme

Les mesures ont été réalisées avec huit cœurs logiques et huit ouvriers.

Le temps de création et de fermeture des pools de threads et de processus est inclus dans les mesures.

### Résultats

| Travail | Séquentiel | Threads | Processus |
|---|---:|---:|---:|
| A — Attentes réseau simulées | 1,9297 s | 0,2572 s | 1,6717 s |
| B — Diamètre par département | 23,9286 s | 24,4445 s | 7,5446 s |
| C — Validation Pydantic | 0,2452 s | 0,1925 s | 1,2487 s |

### Facteurs d'accélération

| Travail | Threads | Processus |
|---|---:|---:|
| A — Attentes réseau | 7,50x | 1,15x |
| B — Diamètre géographique | 0,98x | 3,17x |
| C — Validation Pydantic | 1,27x | 0,20x |

### Travail A — Attentes réseau simulées

Les seize attentes réseau sont simulées avec des pauses de 0,12 seconde.

Cette tâche est de type I/O-bound.

Les threads permettent de superposer les temps d'attente. Ils réduisent le temps d'exécution de 86,67 %, avec une accélération de 7,50 fois.

Les processus sont moins intéressants dans ce cas, notamment en raison de leur coût de démarrage.

La méthode retenue pour ce type de tâche est donc l'utilisation de threads.

### Travail B — Diamètre géographique par département

Le calcul porte sur 105 départements et 31 924 780 paires de coordonnées géographiques.

Cette tâche est de type CPU-bound.

Les threads n'apportent pas d'amélioration, notamment en raison du GIL de Python.

Les processus permettent une accélération de 3,17 fois, soit une réduction du temps d'exécution de 68,47 %.

La méthode retenue pour ce type de calcul est donc l'utilisation de processus.

### Travail C — Validation Pydantic

La validation avec Pydantic est déjà très rapide en mode séquentiel.

Les threads permettent une accélération de 1,27 fois lors de cette mesure, soit un gain absolu de 0,0527 seconde.

Les processus sont environ cinq fois plus lents que l'exécution séquentielle. Leur coût de démarrage et de transmission des données dépasse le bénéfice du parallélisme.

Le faible gain absolu des threads ne justifie pas, à ce stade, de complexifier le chargement principal.

### Vérification des résultats

Les trois modes d'exécution produisent des résultats identiques pour chacun des travaux testés.

Pour la validation Pydantic :

- Établissements traités : 68 558.
- Établissements validés : 68 308.
- Établissements rejetés : 250.

## 4. Ce qu'on a décidé de NE PAS optimiser, et pourquoi

La validation Pydantic n'a pas été affaiblie ni supprimée, car elle garantit la qualité des données. Elle ne représente que 17,16 % du temps de chargement initial.

La lecture des octets du disque n'a pas été optimisée, puisqu'elle ne représente que 1,34 % du temps initial.

La validation Pydantic n'a pas été parallélisée dans le chargement principal, car le gain absolu observé avec les threads est faible.

Les processus n'ont pas été retenus pour les tâches réseau ou les validations rapides, car leur coût de création et de communication limite leur intérêt.

## 5. Conclusion

Les mesures ont montré que le principal coût du chargement ne se trouvait pas dans la validation Pydantic, contrairement à mon hypothèse initiale.

La sélection des colonnes utiles a permis d'obtenir un gain mesuré de 13,70 %.

Le banc de concurrence montre que le choix entre exécution séquentielle, threads et processus doit dépendre de la nature du travail.

Les threads sont adaptés aux tâches d'attente réseau, tandis que les processus sont particulièrement efficaces pour les calculs Python intensifs.

Les mesures de concurrence n'ayant été réalisées qu'une fois pour chaque méthode, les accélérations obtenues doivent être considérées comme des résultats expérimentaux sur cette machine.

Enfin, les 15 tests unitaires passent avec une couverture globale de 77 % sur les trois modules étudiés.
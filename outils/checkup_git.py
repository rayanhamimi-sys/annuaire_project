#!/usr/bin/env python3
"""Checkup d'un depot Git : ce qu'un relecteur voit avant d'ouvrir votre code.

    python3 checkup_git.py [chemin_du_depot]

Aucune dependance : bibliotheque standard et `git`. Le script ne modifie RIEN — il lit.

Il repond a trois questions, dans cet ordre d'importance :

  1. Y a-t-il un secret dans ce depot, maintenant ou dans son historique ?
  2. Ce depot se rejoue-t-il ailleurs que sur la machine qui l'a ecrit ?
  3. Qui a ecrit quoi ?

La troisieme n'est pas une question de police : sur un projet a deux, un historique ou une
seule personne apparait raconte un projet fait par une seule personne.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

# --- Mecanique -------------------------------------------------------------------------

ROUGE, ORANGE, VERT, GRIS, NET = "\033[31m", "\033[33m", "\033[32m", "\033[90m", "\033[0m"
MARQUES = {"grave": f"{ROUGE}[!]{NET}", "attention": f"{ORANGE}[~]{NET}",
           "ok": f"{VERT}[v]{NET}", "info": f"{GRIS}[.]{NET}"}
POIDS = {"grave": 3, "attention": 1, "ok": 0, "info": 0}

constats: list[tuple[str, str, str, bool]] = []
RUBRIQUE_NOTEE = True   # bascule a False pendant le controle de l'outillage


def noter(niveau: str, titre: str, detail: str = "") -> None:
    constats.append((niveau, titre, detail, RUBRIQUE_NOTEE))
    print(f"  {MARQUES[niveau]} {titre}")
    for ligne in filter(None, detail.split("\n")):
        print(f"      {GRIS}{ligne}{NET}")


def git(*args: str) -> str:
    """Lance une commande git dans le depot. Chaine vide si elle echoue."""
    r = subprocess.run(["git", "-C", str(DEPOT), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def lignes(*args: str) -> list[str]:
    return [l for l in git(*args).split("\n") if l]


def titre(numero: int, texte: str) -> None:
    print(f"\n{numero}. {texte}\n{'-' * (len(texte) + 3)}")


def humain(octets: int) -> str:
    for unite in ("o", "ko", "Mo", "Go"):
        if octets < 1024 or unite == "Go":
            return f"{octets:.0f} {unite}" if unite == "o" else f"{octets:.1f} {unite}"
        octets /= 1024
    return ""


# --- Les controles ---------------------------------------------------------------------

SECRETS = (".env", ".env.local", ".env.production", "secrets.json", "credentials.json",
           "id_rsa", "service-account.json", ".pgpass", ".netrc")
MOTIFS_SECRETS = (".env", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa", "*.sqlite",
                  "*.db", "credentials*", "secrets*")
PARASITES = {".DS_Store": "fichier macOS", "Thumbs.db": "fichier Windows",
             "desktop.ini": "fichier Windows"}
DONNEES = (".csv", ".parquet", ".xlsx", ".db", ".sqlite", ".sqlite3", ".zip", ".tar.gz")
VERROUS = ("uv.lock", "poetry.lock", "requirements.lock", "requirements.txt", "Pipfile.lock")
BAVARDS = {"wip", "update", "updates", "fix", "fixes", "test", "tests", "maj", "divers",
           "modif", "modifs", "refacto", "refact", "commit", "changes", "ok", "final"}


def controle_secrets() -> None:
    titre(1, "Secrets — maintenant, et dans tout l'historique")
    suivis = set(lignes("ls-files"))

    presents = [f for f in SECRETS if f in suivis or any(s.endswith("/" + f) for s in suivis)]
    if presents:
        noter("grave", f"fichier(s) de secrets SUIVIS : {', '.join(presents)}",
              "`git rm --cached` ne suffit pas : le contenu reste dans l'historique.\n"
              "Un secret pousse est un secret a changer, sur le service concerne.")
    else:
        noter("ok", "aucun fichier de secrets suivi aujourd'hui")

    # L'historique, lui, ne s'efface pas d'un `git rm`.
    anciens = []
    for f in SECRETS:
        if git("log", "--all", "--oneline", "--diff-filter=A", "--", f):
            anciens.append(f)
    if anciens:
        noter("grave", f"fichier(s) de secrets AJOUTES dans l'historique : {', '.join(anciens)}",
              "Meme supprimes depuis, ils sont dans les objets du depot et dans tous les clones.\n"
              f"Voir : git log --all --oneline -- {anciens[0]}")
    else:
        noter("ok", "aucun fichier de secrets dans l'historique")

    # Une URL de connexion avec mot de passe, en clair, dans les fichiers suivis.
    url = re.compile(r"(postgres|postgresql|mysql|mongodb|redis|amqp)(\+\w+)?://[^:\s]+:[^@\s/]+@")
    cle = re.compile(r"(sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,})")
    # Un fichier d'exemple est fait pour contenir une valeur qui ressemble a un secret.
    # Le signaler serait un controle qui crie tout le temps, donc un controle desactive.
    EXEMPLES = (".exemple", ".example", ".sample", ".dist", ".template", ".tpl")
    fuites = []
    for nom in sorted(suivis):
        chemin = DEPOT / nom
        if chemin.suffix in {".png", ".jpg", ".svg", ".parquet", ".ico"} or not chemin.is_file():
            continue
        if nom.endswith(EXEMPLES) or "exemple" in nom.lower() or "example" in nom.lower():
            continue
        try:
            texte = chemin.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for motif, quoi in ((url, "URL avec mot de passe"), (cle, "cle d'API")):
            for trouve in motif.finditer(texte):
                extrait = trouve.group(0)
                if any(p in extrait.lower() for p in (
                        "mot_de_passe", "motdepasse", "password", "passwd", "xxx", "yyy",
                        "changeme", "a_changer", "exemple", "example", "votre", "<", "...")):
                    continue
                fuites.append(f"{nom} : {quoi} ({extrait[:40]}...)")
    if fuites:
        noter("grave", f"{len(fuites)} secret(s) en clair dans des fichiers suivis",
              "\n".join(fuites[:5]))
    else:
        noter("ok", "aucune URL de connexion ni cle d'API en clair dans les fichiers suivis")


def controle_gitignore() -> None:
    titre(2, "`.gitignore` — et le piege du fichier deja suivi")
    chemin = DEPOT / ".gitignore"
    if not chemin.exists():
        noter("grave", "pas de `.gitignore`", "Tout finira par entrer : .venv, donnees, .env.")
        return
    contenu = chemin.read_text(encoding="utf-8", errors="ignore")
    attendus = {".venv": ("/.venv", ".venv"), "__pycache__": ("__pycache__",),
                ".env": (".env",), "donnees/": ("donnees", "data"),
                ".DS_Store": (".DS_Store",)}
    manquants = [nom for nom, variantes in attendus.items()
                 if not any(v in contenu for v in variantes)]
    if manquants:
        noter("attention", f"motifs absents du `.gitignore` : {', '.join(manquants)}")
    else:
        noter("ok", "les motifs essentiels sont couverts")

    # Le piege : .gitignore ne desuit pas un fichier deja suivi.
    deja = []
    for nom in lignes("ls-files"):
        r = subprocess.run(["git", "-C", str(DEPOT), "check-ignore", "--no-index", "-q", nom],
                           capture_output=True)
        if r.returncode == 0:
            deja.append(nom)
    if deja:
        noter("grave", f"{len(deja)} fichier(s) suivis ALORS QU'ILS SONT dans `.gitignore`",
              "\n".join(deja[:8]) + "\n"
              "`.gitignore` ne s'applique qu'aux fichiers NON suivis. Pour les sortir :\n"
              f"  git rm --cached {deja[0]}")
    else:
        noter("ok", "aucun fichier suivi en contradiction avec `.gitignore`")


def controle_parasites() -> None:
    titre(3, "Ce qui n'a rien a faire dans un depot")
    suivis = lignes("ls-files")
    trouves = Counter()
    for nom in suivis:
        base = Path(nom).name
        if base in PARASITES:
            trouves[f"{base} ({PARASITES[base]})"] += 1
        if "__pycache__" in nom or base.endswith(".pyc"):
            trouves["bytecode Python"] += 1
        if nom.startswith((".venv/", "venv/", "env/")):
            trouves["environnement virtuel"] += 1
    gros_donnees = [(n, (DEPOT / n).stat().st_size) for n in suivis
                    if Path(n).suffix in DONNEES and (DEPOT / n).is_file()
                    and (DEPOT / n).stat().st_size > 1_000_000]
    if trouves:
        noter("attention", "fichiers parasites suivis",
              "\n".join(f"{k} : {v}" for k, v in trouves.items()))
    else:
        noter("ok", "pas de fichier parasite suivi")
    if gros_donnees:
        noter("grave", f"{len(gros_donnees)} fichier(s) de donnees > 1 Mo suivis",
              "\n".join(f"{n} — {humain(t)}" for n, t in gros_donnees[:5]) + "\n"
              "Les donnees ne se versionnent pas avec le code : elles se retelechargent.")
    else:
        noter("ok", "aucun gros fichier de donnees suivi")

    carnets = [n for n in suivis if n.endswith(".ipynb")]
    avec_sorties = []
    for n in carnets:
        try:
            if '"output_type"' in (DEPOT / n).read_text(encoding="utf-8", errors="ignore"):
                avec_sorties.append(n)
        except OSError:
            pass
    if avec_sorties:
        noter("attention", f"{len(avec_sorties)} carnet(s) suivis avec leurs sorties",
              "\n".join(avec_sorties[:4]) + "\n"
              "Une sortie de carnet change a chaque execution : le diff devient illisible.")
    elif carnets:
        noter("ok", f"{len(carnets)} carnet(s) suivis, sans sorties")


def controle_reproductibilite() -> None:
    titre(4, "Se rejoue-t-il sur une autre machine ?")
    suivis = set(lignes("ls-files"))
    verrous = [v for v in VERROUS if v in suivis]
    if verrous:
        noter("ok", f"verrou de dependances suivi : {', '.join(verrous)}")
    else:
        noter("grave", "aucun verrou de dependances suivi",
              "Sans `uv.lock` (ou equivalent), `>=` resout autre chose le mois prochain.")
    if ".python-version" in suivis or "runtime.txt" in suivis:
        noter("ok", "version de Python fixee")
    else:
        noter("attention", "version de Python non fixee dans le depot")
    exemples = [n for n in suivis if n.startswith(".env.") or n == "env.exemple"]
    if exemples:
        noter("ok", f"modele de configuration fourni : {', '.join(exemples)}")
    else:
        noter("attention", "pas de `.env.exemple`",
              "Celui qui clone ne sait pas quelles variables definir.")

    readme = next((DEPOT / n for n in ("README.md", "README.rst", "README.txt")
                   if n in suivis), None)
    if readme is None:
        noter("grave", "pas de README suivi")
    else:
        texte = readme.read_text(encoding="utf-8", errors="ignore")
        installe = any(c in texte for c in ("uv sync", "pip install", "poetry install",
                                            "uv venv", "requirements.txt"))
        lance = any(c in texte for c in ("streamlit run", "python main.py", "uv run",
                                         "python -m", "docker compose"))
        if installe and lance:
            noter("ok", f"README : installation ET lancement documentes ({len(texte.splitlines())} lignes)")
        else:
            absent = ", ".join(x for x, ok in (("installation", installe), ("lancement", lance))
                               if not ok)
            noter("attention", f"README : {absent} non documente")


def controle_outillage() -> None:
    global RUBRIQUE_NOTEE
    titre(5, "L'outillage — c'est le programme des seances 7 et 8")
    print(f"  {GRIS}Hors score : ce qui manque ici est precisement ce qu'on installe "
          f"aujourd'hui et jeudi.{NET}")
    RUBRIQUE_NOTEE = False
    suivis = set(lignes("ls-files"))
    pyproject = DEPOT / "pyproject.toml"
    texte = pyproject.read_text(encoding="utf-8", errors="ignore") if pyproject.exists() else ""
    if "[tool.ruff" in texte or "ruff.toml" in suivis or ".ruff.toml" in suivis:
        noter("ok", "ruff configure (jeu de regles choisi)")
    elif "ruff" in texte:
        noter("attention", "ruff installe mais NON configure",
              "Sans `[tool.ruff] select`, ruff ne verifie que E4, E7, E9 et F.\n"
              "« ruff check passe » ne veut alors presque rien dire.")
    else:
        noter("attention", "pas de linter dans le projet")
    if "[tool.mypy" in texte or "mypy.ini" in suivis or "setup.cfg" in suivis:
        noter("ok", "mypy configure")
    elif "mypy" in texte:
        noter("attention", "mypy installe sans configuration (ni `strict`, ni modules)")
    if "[tool.pytest" in texte or "pytest.ini" in suivis or "tox.ini" in suivis:
        noter("ok", "pytest configure")
    elif "pytest" in texte:
        noter("attention", "pytest installe sans `[tool.pytest.ini_options]`",
              "Sans `pythonpath`, les tests ne trouveront pas `src/`.")
    else:
        noter("grave", "pas de pytest dans le projet")
    _ = None
    tests = [n for n in suivis if n.startswith("tests/") and n.endswith(".py")]
    if tests:
        noter("ok", f"{len(tests)} fichier(s) de tests suivis")
    else:
        noter("grave", "aucun fichier de tests suivi")
    ci = [n for n in suivis if n.startswith(".github/workflows/")
          or n in (".gitlab-ci.yml", ".circleci/config.yml")]
    if ci:
        noter("ok", f"integration continue declaree : {', '.join(ci)}")
    else:
        noter("attention", "pas d'integration continue")
    if any(n == "Dockerfile" or n.startswith("Dockerfile.") for n in suivis):
        noter("ok", "Dockerfile suivi")
    else:
        noter("info", "pas de Dockerfile (seance 8)")
    RUBRIQUE_NOTEE = True


def controle_poids() -> None:
    titre(6, "Poids du depot — et ce qui le gonfle sans qu'on le voie")

    # Deux mesures independantes, parce qu'une seule peut mentir : git compte des objets,
    # `du` compte des blocs. Quand elles divergent, c'est la seconde qui a raison.
    compte = {l.split(":")[0]: l.split(":", 1)[1].strip()
              for l in git("count-objects", "-vH").split("\n") if ":" in l}
    disque = sum(f.stat().st_size for f in (DEPOT / ".git").rglob("*") if f.is_file())
    code = 0
    for nom in lignes("ls-files"):
        chemin = DEPOT / nom
        if chemin.is_file():
            code += chemin.stat().st_size

    noter("info", f"code suivi : {humain(code)}  ·  dossier .git : {humain(disque)}")
    noter("info", f"objets git : {compte.get('count', '?')} libres ({compte.get('size', '?')}), "
                  f"{compte.get('in-pack', '?')} empaquetes ({compte.get('size-pack', '?')})")
    if code and disque > 20 * code and disque > 20_000_000:
        noter("attention", f"le depot pese {disque / code:.0f} fois son code",
              "Quelque chose de lourd est passe par l'historique. Voir ci-dessous.")

    # Les plus gros objets jamais commites, y compris ceux qu'on croit avoir supprimes.
    objets = subprocess.run(["git", "-C", str(DEPOT), "rev-list", "--objects", "--all"],
                            capture_output=True, text=True)
    types = subprocess.run(
        ["git", "-C", str(DEPOT), "cat-file",
         "--batch-check=%(objecttype) %(objectname) %(objectsize) %(rest)"],
        input=objets.stdout, capture_output=True, text=True)
    blobs = []
    for l in types.stdout.split("\n"):
        morceaux = l.split(maxsplit=3)
        if len(morceaux) == 4 and morceaux[0] == "blob":
            blobs.append((int(morceaux[2]), morceaux[3]))
    blobs.sort(reverse=True)
    suivis = set(lignes("ls-files"))
    if blobs:
        detail = []
        for taille, nom in blobs[:5]:
            etat = "suivi" if nom in suivis else "SUPPRIME, mais toujours dans l'historique"
            detail.append(f"{humain(taille):>9}  {nom}  ({etat})")
        noter("info", "les 5 plus gros objets jamais commites", "\n".join(detail))
        enormes = [(t, n) for t, n in blobs if t > 10_000_000]
        if enormes:
            noter("attention",
                  f"{len(enormes)} objet(s) > 10 Mo dans l'historique "
                  f"({humain(sum(t for t, _ in enormes))} en tout)",
                  "Ils sont telecharges a chaque clone, meme supprimes depuis.")

    # LA cause la plus frequente d'un depot qui ne maigrit pas apres un nettoyage :
    # des references de sauvegarde qui retiennent encore les anciens commits.
    retenues = [r for r in lignes("for-each-ref", "--format=%(refname)")
                if r.startswith("refs/original/")
                or any(m in r.lower() for m in ("sauvegarde", "backup", "avant-nettoyage"))]
    if retenues:
        noter("grave", f"{len(retenues)} reference(s) retiennent l'ancien historique",
              "\n".join(retenues) + "\n"
              "Tant qu'une reference pointe sur un commit, ses objets ne sont jamais liberes :\n"
              "un `filter-branch` ou un `filter-repo` ne fait donc rien gagner sur disque.\n"
              "Apres avoir verifie que le code courant est bon :\n"
              f"  git update-ref -d {retenues[0]}\n"
              "  git reflog expire --expire=now --all\n"
              "  git gc --prune=now")
    else:
        noter("ok", "aucune reference de sauvegarde ne retient d'anciens objets")


def controle_historique() -> None:
    titre(7, "Historique — qui a ecrit quoi, et comment")
    total = git("rev-list", "--count", "HEAD")
    if not total:
        noter("grave", "aucun commit")
        return
    noter("info", f"{total} commits sur la branche courante · "
                  f"{len(lignes('branch', '-a'))} branche(s) connue(s)")

    auteurs = Counter()
    for l in lignes("log", "--pretty=%aN <%aE>"):
        auteurs[l] += 1
    n = sum(auteurs.values())
    detail = "\n".join(f"{c:4d} commits ({c / n * 100:5.1f} %)  {a}"
                       for a, c in auteurs.most_common())
    if len(auteurs) == 1:
        noter("attention", "un seul auteur dans l'historique", detail +
              "\nSur un projet a deux, l'historique est la seule trace de la repartition.")
    else:
        part = auteurs.most_common()[0][1] / n * 100
        niveau = "attention" if part > 80 else "ok"
        noter(niveau, f"{len(auteurs)} auteurs, le premier pese {part:.0f} %", detail)

    # Des adresses differentes pour la meme personne : git compte deux auteurs.
    noms = Counter(a.split(" <")[0] for a in auteurs)
    doubles = [nom for nom, c in noms.items() if c > 1]
    if doubles:
        noter("attention", f"meme nom, plusieurs adresses : {', '.join(doubles)}",
              "Corrigeable avec un fichier `.mailmap`.")

    messages = lignes("log", "--pretty=%s")
    courts = [m for m in messages if len(m) < 12]
    vagues = [m for m in messages if m.strip().lower().strip(".:!") in BAVARDS]
    if courts or vagues:
        exemples = sorted(set(courts + vagues))[:6]
        noter("attention",
              f"{len(set(courts + vagues))} message(s) qui ne disent pas ce qui a change",
              "\n".join(f"« {m} »" for m in exemples) + "\n"
              "Un message utile dit l'intention, pas l'action : on voit deja le diff.")
    else:
        noter("ok", "messages de commit exploitables")

    gros = []
    stats = git("log", "--pretty=format:@@%h %s", "--shortstat").split("@@")
    for bloc in stats:
        if "files changed" in bloc or "file changed" in bloc:
            entete = bloc.split("\n")[0]
            m = re.search(r"(\d+) files? changed", bloc)
            if m and int(m.group(1)) > 25:
                gros.append(f"{entete.strip()} — {m.group(1)} fichiers")
    if gros:
        noter("attention", f"{len(gros)} commit(s) touchant plus de 25 fichiers",
              "\n".join(gros[:4]) + "\n"
              "Un commit qui touche tout n'est ni relisible ni revocable.")
    else:
        noter("ok", "aucun commit fourre-tout")

    propre = git("status", "--porcelain")
    if propre:
        noter("info", f"{len(propre.split(chr(10)))} modification(s) non commitee(s) "
                      "dans la copie de travail")


# --- Synthese --------------------------------------------------------------------------

def main() -> int:
    print(f"\n{'=' * 78}\nCHECKUP GIT — {DEPOT.name}\n{'=' * 78}")
    if not (DEPOT / ".git").exists():
        print(f"\n{ROUGE}Ce n'est pas un depot Git.{NET}\n")
        return 2
    print(f"{GRIS}{DEPOT}")
    print(f"Lecture seule : ce script ne modifie rien, il ne fait que lire.{NET}")
    for controle in (controle_secrets, controle_gitignore, controle_parasites,
                     controle_reproductibilite, controle_outillage, controle_poids,
                     controle_historique):
        controle()

    notes = [(n, t) for n, t, _, compte in constats if compte and n in ("grave", "attention")]
    graves = [t for n, t in notes if n == "grave"]
    attentions = [t for n, t in notes if n == "attention"]
    oks = [t for n, t, _, compte in constats if compte and n == "ok"]
    retenus = len(graves) + len(attentions) + len(oks)
    acquis = len(oks)

    print(f"\n{'=' * 78}\nSYNTHESE\n{'=' * 78}")
    print(f"  {MARQUES['ok']} {acquis} controle(s) passe(s) sur {retenus}"
          f"   {MARQUES['grave']} {len(graves)} bloquant(s)"
          f"   {MARQUES['attention']} {len(attentions)} a corriger")
    print(f"\n  {GRIS}Ce decompte porte sur l'hygiene du depot. Il n'est pas une note :"
          f"\n  la note de projet suit la grille de soutenance.{NET}")
    if graves:
        print(f"\n  {ROUGE}A corriger en priorite — dans cet ordre :{NET}")
        for t in graves:
            print(f"    1. {t}" if t == graves[0] else f"    - {t}")
    if attentions:
        print(f"\n  {ORANGE}Puis, si le temps le permet :{NET}")
        for t in attentions:
            print(f"    - {t}")
    print()
    return 1 if graves else 0


if __name__ == "__main__":
    DEPOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    sys.exit(main())

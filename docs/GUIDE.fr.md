# Enquêter sur un écart de prix

[English](GUIDE.md) · [Accueil](../README.fr.md) · [API](API.md)

À 9 h 05 à Douala, un acheteur vous demande quel prix vous pouvez justifier. La boutique de cet exercice est fictive. Vous allez rejouer six relevés et retrouver ce que vous saviez au moment de la question.

## 1. Installer la bibliothèque

Placez-vous dans le dossier qui contient pyproject.toml, experiments et observatory. Avec Python 3.11 ou plus récent, sur macOS ou Linux, exécutez ces commandes.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m experiments.replay_prices
```

Dans PowerShell sous Windows, remplacez les deux premières lignes par `py -m venv .venv` et `.\.venv\Scripts\Activate.ps1`. Le wheel seul contient la bibliothèque. [Cet exemple autonome](../PACKAGE.md) fonctionne sans les dossiers de démonstration.

## 2. Lire la chronologie

Ouvrez **price-report.html** dans le dossier courant. Chaque exécution remplace ce rapport. La démo écrit six relevés dans une base SQLite temporaire, la ferme, la relit puis la supprime en quittant. Le terminal affiche les heures UTC. Le rapport affiche l’heure de Douala, une heure plus tard.

![Capture Chrome du rapport. À 9 h et 9 h 05 le HTML indique 11 900 et le JSON 13 900. À 10 h les deux indiquent 13 900.](images/timeline.png)

À 9 h 05, le dernier prix confirmé reste **11 900 FCFA**. Le deuxième désaccord ne tranche rien. À 10 h, les deux sources concordent. À 11 h, seul le HTML répond. À midi, les deux sources sont indisponibles. Le dernier prix confirmé reste 13 900 FCFA, mais sa validité à midi est inconnue.

## 3. Interroger la mémoire

Exécutez ce code dans un fichier Python à la racine du projet ou dans une session Python ouverte à cet endroit. La fonction replay régénère aussi le rapport HTML.
```python
from pathlib import Path
from tempfile import TemporaryDirectory
from experiments.replay_prices import SETTINGS, replay
from wil_observe import Monitor

with TemporaryDirectory() as folder:
    storage = f"sqlite:///{Path(folder) / 'prices.db'}"
    replay(storage)
    with Monitor(storage=storage) as monitor:
        item = monitor.watch(**SETTINGS)
        before = "2026-12-16T09:05:00+01:00"
        assert item.at(before)["price"]["confirmed"] == 11900
        print(item.compare(from_date=before, to_date="2026-12-16"))
        event, = item.events()
        print(event.first_detected_at, event.confirmed_at)
        print(item.evidence()[event.baseline_id])
```

Pour garder la base, choisissez un fichier neuf comme `sqlite:///prices.db` et appelez replay une seule fois. À la prochaine consultation, ouvrez la même base et réutilisez SETTINGS. Réinsérer des observations aux mêmes heures provoque une erreur ValueError.

## 4. Remonter aux preuves

![Capture Chrome de l’événement. Le relevé 1 établit la référence et les relevés 2, 3 et 4 documentent le changement avec deux empreintes chacun.](images/proof.png)

Le relevé 1 établit l’ancien prix. Les relevés 2 et 3 montrent le premier écart puis sa persistance. Le relevé 4 confirme le nouveau montant. Le rapport abrège les empreintes. La bibliothèque conserve le SHA-256 complet des éléments sélectionnés, sans archiver la réponse HTTP brute.

## 5. Explorer d’autres cas

Exécutez `python -m experiments.temporal_benchmark` pour tester la règle de prix sur dix scénarios. Pour examiner un seul relevé, lancez `python -m observatory --port 8765`, puis ouvrez le [HTML](http://127.0.0.1:8765/price/1/html), le [JSON](http://127.0.0.1:8765/price/1/api) et la [référence](http://127.0.0.1:8765/price/1/truth). Arrêtez le serveur avec Ctrl+C. Si le port est occupé, choisissez-en un autre et adaptez les liens.

Aucune de ces étapes ne demande de clé. Pour une observation en direct, consultez d’abord les [conditions techniques et les coûts](API.md).

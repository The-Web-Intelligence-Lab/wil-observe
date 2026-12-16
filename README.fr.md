# WIL Observe

[English](README.md) · [Guide illustré](docs/GUIDE.fr.md) · [API Python](docs/API.md) · [Historique](CHANGELOG.md)

**Suivez un changement sur le Web, du premier indice à sa confirmation.**

À 9 h, l’API d’une boutique annonce 13 900 FCFA. Sur la fiche produit, les clients lisent toujours 11 900 FCFA. Si vous gérez un comparateur, quel prix transmettez-vous à vos utilisateurs ?

WIL Observe est une bibliothèque Python pour les développeurs d’outils de veille. Elle conserve les deux relevés dans SQLite et attend que les sources concordent pour confirmer le changement.

- Comparez le HTML rendu aux données JSON chargées par la page.
- Gardez le dernier prix confirmé pendant une panne ou un désaccord.
- Retrouvez l’état connu à une heure précise et les observations qui justifient chaque événement.
- Repérez les pages manquantes, les doublons et les écarts au schéma attendu.
- Mesurez le coût en crédits par élément concordant lorsque le service indique sa consommation.

[Voir la démo de 45 secondes · MP4](https://github.com/The-Web-Intelligence-Lab/wil-observe/releases/download/v0.1.0a1/WIL-Observe-Motion.mp4)

## Essayer l’alpha en local

Avec Python 3.11 ou plus récent, ouvrez un terminal à la racine du dépôt ou de l’archive source décompressée. Dans un environnement virtuel activé, exécutez les deux commandes suivantes.

```sh
python -m pip install .
python -m experiments.replay_prices
```

Ouvrez **price-report.html** dans votre navigateur. La première installation télécharge les dépendances. La démo utilise ensuite des données fictives, sans clé API ni navigateur automatisé. Si vous disposez uniquement du wheel, utilisez [l’exemple Python autonome](PACKAGE.md).

![Le prix diverge à 9 h, puis les deux sources concordent à 10 h. Deux pannes surviennent ensuite sans effacer la valeur confirmée.](docs/images/timeline.png)

[Retrouver les preuves après réouverture de SQLite](docs/GUIDE.fr.md)

## Dans quels cas l’utiliser ?

Une équipe e-commerce peut examiner un écart de prix avant d’envoyer une alerte. Pour un catalogue paginé, elle peut découvrir qu’il reste des pages à lire malgré dix extractions réussies. Avec [WIL Observatory](observatory/README.md), elle peut aussi reproduire une panne en local. Votre application reste responsable de la planification et des décisions.

## Ce que vérifie cette alpha

**Monitor** enregistre chaque relevé. Le HTML seul suffit pour conserver et comparer les valeurs observées. Pour confirmer un changement, les deux sources doivent décrire le même produit, la même variante, la même devise et le même marché. La répétition d’un désaccord ne confirme rien.

**Observer** examine une collection en une requête. Il reconnaît deux structures précises, les produits et les citations. Il ne devine pas le schéma d’un site et ne peut pas garantir l’exhaustivité des captures réseau.

[Context.dev](https://www.context.dev/) est un service distant qui rend les pages et capture les réponses réseau correspondant à un filtre. Les contrôles en direct exigent une clé et peuvent consommer des crédits. Consultez les [contrats et les coûts](docs/API.md).

## Résultats et limites

Sur les 28 observations du [banc d’essai local](docs/VALIDATION.md), le moteur a retrouvé les cinq changements de prix attendus. Cette mesure porte sur une règle et un jeu de données restreint. Vérifiez le comportement sur vos pages avant de vous appuyer sur un résultat.

## Projet

[Contribuer](CONTRIBUTING.md) · [Sécurité et données](SECURITY.md) · [Licence Apache 2.0](LICENSE)

The Web Intelligence Lab maintient ce projet indépendant. Jerry Davis NDJANA MENGUE est ambassadeur de Context.dev. Context.dev ne maintient pas cette bibliothèque.

<img src="docs/images/wil-logo.png" width="186" alt="The Web Intelligence Lab">

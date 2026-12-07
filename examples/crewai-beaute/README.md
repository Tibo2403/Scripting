# Agence beauté avec CrewAI

Ce projet prépare une campagne de parfumerie ou de cosmétique avec neuf agents. Chaque mission reçoit le brief initial et les livrables de ses prédécesseurs désignés. La revue produit intervient après la rédaction web et imprimée pour relire les formulations propres à chaque support.

## Premier lancement sous PowerShell

Depuis ce dossier, avec Python 3.12 et un compte API OpenAI pour la génération, exécutez les commandes suivantes. La première affiche le plan sans dépendance et sans clé.

```powershell
python agence.py --verifier
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configurez la variable d’environnement `OPENAI_API_KEY` via votre gestionnaire de secrets. Le modèle par défaut est `openai/gpt-4o-mini`. Pour utiliser un autre modèle OpenAI accessible à votre compte, définissez `CREWAI_MODEL`. Le lancement transmet le brief au fournisseur du modèle et consomme des appels API.

```powershell
.\.venv\Scripts\python.exe agence.py --brief brief.txt
```

Sur macOS et Linux, utilisez `.venv/bin/python` pour les commandes de l’environnement virtuel.

Pour tester l’exécution complète avec des réponses simulées et vérifier que la revue produit reçoit les sorties web et impression, lancez `.\.venv\Scripts\python.exe -m unittest -v test_agence` depuis ce dossier.

## Adapter la campagne

Copiez `brief.txt` pour chaque client. Remplacez l’offre fictive, les objectifs, les budgets média et impression, les sources produit et la personne chargée de valider. Insérez les extraits de sources directement dans le brief. Modifiez les rôles, tâches, livrables et dépendances dans `equipe.toml`. Chaque identifiant cité dans `contexte` doit correspondre à une mission précédente.

## Récupérer les livrables

Chaque lancement crée un sous-dossier distinct de `livrables` et affiche son chemin. L’option `--sortie` permet de choisir le dossier parent. Les fichiers Markdown sont numérotés dans l’ordre de production. Si la génération échoue, le code de sortie signale l’erreur et les fichiers déjà produits restent disponibles.

Pour le web, utilisez `05-web.md` pour intégrer la page au CMS et tester la réservation. Pour l’impression, utilisez `06-impression.md` pour maqueter le support et préparer le message au prestataire. Appliquez les corrections de `07-revue.md` avant validation. La publication dans le CMS, l’export du PDF selon le gabarit, l’envoi à l’imprimeur et l’accord sur le BAT se font avec vos outils métier. Le template fonctionne sans identifiants CMS ni messagerie.

Le moteur utilise les objets Python décrits dans la [documentation des tâches CrewAI](https://docs.crewai.com/en/concepts/tasks) et la [documentation des équipes CrewAI](https://docs.crewai.com/en/concepts/crews).

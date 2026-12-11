# Passerelle LiteLLM en Union européenne

Ce profil reprend les alias locaux du [routeur du dépôt](../../scripts/python/litellm-cost-routing.yaml). Il sépare l’administration du trafic utilisateur. Il vise un serveur Linux unique dans un État membre de l’UE, avec Docker Engine, Docker Compose v2, un frontal HTTPS sur l’hôte et des sauvegardes chiffrées dans l’UE. Le secteur, le nombre d’utilisateurs et l’hébergeur du brief restent à confirmer. Une panne du serveur interrompt le service.

## Chemin d’une requête

Client → frontal TLS → ingress sur 127.0.0.1:4080 → LiteLLM → Presidio Analyzer et Anonymizer → Ollama. PostgreSQL conserve les équipes, clés virtuelles gérées par LiteLLM et compteurs. Seul ingress publie un port. Les autres services résident sur un réseau Docker interne. Contrôler aussi le pare-feu de l’hôte, les sauvegardes, la télémaintenance et les accès administrateurs. Le groupe Docker donne des privilèges équivalents à root.

- **model_list et router_settings.** Les alias pointent vers deux modèles Ollama locaux avec un endpoint compatible OpenAI. Aucun fallback ni compte cloud. La résidence dépend de l’emplacement réel du serveur. Pour introduire Azure ou Mistral, qualifier séparément l’offre régionale, les transferts de support, la rétention et la topologie réseau avant modification.
- **guardrails et presidio/.** Le proxy applique Presidio avant inférence. PERSON, EMAIL_ADDRESS, PHONE_NUMBER et IBAN_CODE sont masqués. CREDIT_CARD entraîne le refus. L’entrée fixe la langue d’analyse via Content-Language (fr par défaut, en accepté). Les modèles spaCy et les reconnaisseurs déterminent la couverture. Les textes mixtes, identifiants rares et faux négatifs demandent une évaluation métier. La sortie n’est pas démasquée.
- **policy.py et ingress.py.** Seuls les messages texte user/assistant sont admis. Les clients ne choisissent ni URL, ni paramètres de garde-fou, ni outils. Les règles refusent certaines injections FR/EN, formes usuelles de secrets et suites de chiffres compatibles avec un numéro de registre national. La réponse est aussi contrôlée pour ces secrets et numéros. Une consigne reformulée, un secret inconnu ou des données personnelles générées peuvent passer. Garder une validation humaine pour les actions à conséquence.
- **general_settings et audit.** Le stockage des prompts, traces de dépenses individuelles et erreurs LiteLLM est désactivé. Les conteneurs internes utilisent le pilote de logs none. L’ingress écrit pour chaque appel traité un identifiant aléatoire, l’heure UTC, le modèle autorisé si connu, la version de politique, la décision, le statut et la durée. Les corps, en-têtes, clés et IP sont exclus de cet événement. Un UUID corrélable peut demeurer une donnée personnelle. Les appels administratifs, rejets au frontal et changements d’habilitation exigent une trace opérationnelle séparée. Associer une version immuable de politique et de modèle à chaque livraison. Exporter les événements nécessaires vers un stockage UE à accès restreint et intégrité contrôlée. La rotation Docker par taille ne garantit aucune durée légale.
- **Coûts et débit.** admin.py affecte un budget glissant par période LiteLLM de 30 jours, des requêtes/minute et des tokens/minute à chaque équipe. Les tarifs locaux sont des unités de refacturation en USD, 1 par million de tokens entrants et 3 en sortie. Calibrer ces valeurs avec les coûts et volumes réels. Un unique worker simplifie les compteurs en mémoire. Mesurer l’effet des redémarrages, requêtes simultanées et mises à jour différées des dépenses avant tout engagement financier.

| Équipe | Modèle | Budget sur 30 j | Requêtes/min | Tokens/min |
|---|---|---:|---:|---:|
| Finance | codex-phi-local | 40 USD | 20 | 24 000 |
| RH | codex-phi-local | 25 USD | 10 | 12 000 |
| Dev | codex-qwen-local | 60 USD | 30 | 48 000 |

## Installation sur le serveur UE

1. Préparer Docker en mode conteneurs Linux, le chiffrement disque, l’horloge UTC et un frontal TLS accessible uniquement des réseaux ou identités autorisés. Dimensionner mémoire, stockage et concurrence à partir d’une recette avec les deux modèles. Vérifier provenance, licences, digests et vulnérabilités des images et poids avant promotion.
2. Précharger **phi4-mini** et **qwen2.5-coder:3b** via un serveur Ollama de préparation (`ollama pull phi4-mini` puis `ollama pull qwen2.5-coder:3b`). Copier intégralement les répertoires manifests et blobs dans OLLAMA_MODELS_DIR. Enregistrer les digests réellement acceptés. Le montage de production est en lecture seule.
3. Depuis ce dossier, créer le fichier local une seule fois. L’exemple génère quatre secrets indépendants et refuse l’écrasement. Placer ensuite une copie chiffrée dans le coffre de l’entreprise. Éviter les traces shell et les sorties Compose détaillées.

```sh
umask 077
python3 - <<'PY'
from pathlib import Path
from secrets import token_hex
lines = Path(".env.example").read_text().splitlines()
names = {"POSTGRES_ADMIN_PASSWORD", "GATEWAY_DB_PASSWORD", "LITELLM_MASTER_KEY", "LITELLM_SALT_KEY"}
with Path(".env").open("x") as out:
    for line in lines:
        name = line.partition("=")[0]
        if name in names:
            line = name + "=" + ("sk-" if name == "LITELLM_MASTER_KEY" else "") + token_hex(32)
        print(line, file=out)
PY
docker compose config --quiet
docker compose build presidio-analyzer
docker compose up -d
docker compose ps
```

| Variable | Usage et protection |
|---|---|
| POSTGRES_ADMIN_PASSWORD | Initialisation du superutilisateur PostgreSQL. Réserver aux DBA. |
| GATEWAY_DB_PASSWORD | Mot de passe du rôle applicatif gateway, propriétaire de sa base. Employer de l’hexadécimal aléatoire pour son insertion dans DATABASE_URL. |
| LITELLM_MASTER_KEY | Secret administrateur global au format sk-. Réserver aux opérations locales et au coffre. |
| LITELLM_SALT_KEY | Secret de chiffrement LiteLLM. Sauvegarder avec contrôle d’accès distinct et conserver pour la restauration. Une rotation demande une migration vérifiée. |
| Variables *_IMAGE | Références immuables des images de base. Après construction, promouvoir l’image Analyzer finale par digest dans le registre interne. |
| OLLAMA_MODELS_DIR | Chemin absolu vers les poids validés. Restreindre les écritures au processus de livraison. |
| PRESIDIO_*_API_BASE et DATABASE_URL | Adresses internes définies dans Compose. DATABASE_URL contient un mot de passe. Protéger les droits d’inspection Docker. |

Le script init-db.sh crée le rôle sur un volume PostgreSQL vierge. Modifier .env sur un volume existant ne change pas les identifiants SQL. Pour une rotation, coordonner ALTER ROLE, le coffre et la recréation des services. Sauvegarder la base, les digests, les configurations et les secrets sous protections séparées. Tester régulièrement une restauration isolée et les compteurs et habilitations restaurés.

## Publication HTTPS et administration

Dans le serveur HTTPS de l’entreprise, restreindre la publication à la route exacte. Exemple Nginx à intégrer dans un bloc server déjà muni d’un certificat valide et de contrôles réseau. Vérifier aussi la politique des logs d’erreurs, du WAF, des clients et de l’APM.

```nginx
location = /v1/chat/completions {
    access_log off;
    client_max_body_size 64k;
    proxy_read_timeout 110s;
    proxy_pass http://127.0.0.1:4080;
}
location / { return 404; }
```

Depuis un compte d’exploitation habilité sur l’hôte, créer les équipes une fois. Les identifiants sont déterministes. En cas de conflit, vérifier l’état de l’équipe avant de remplacer ses paramètres via /team/update. Émettre une clé par personne ou agent avec un alias opaque distinct. Exemple Bash pour une émission dans un nouveau fichier privé, à importer immédiatement dans le coffre.

```sh
for team in Finance RH Dev; do
  docker compose exec -T litellm-proxy python /policy/admin.py team "$team" || exit 1
done
(umask 077; set -C; docker compose exec -T litellm-proxy python /policy/admin.py key RH --alias rh-agent-01 > rh-agent-01.key)
```

Chaque émission produit un nouveau secret valable 30 jours. Après échec ambigu, vérifier /key/list avant une nouvelle émission. Distribuer le secret par le coffre, retirer la copie locale après import vérifié, conserver la correspondance identité–alias sous accès séparé. Pour révoquer, appeler POST /key/delete avec le corps JSON contenant keys (liste des clés) depuis l’interface administrative interne avec le master, puis vérifier le refus d’un nouvel appel. Ne jamais publier le port 4000. Les administrateurs Docker peuvent contourner la passerelle.

Exemple client avec une clé virtuelle déjà injectée par le coffre et le nom DNS réel de votre frontal dans GATEWAY_URL.

```sh
curl --fail-with-body "$GATEWAY_URL/v1/chat/completions" \
  -H "Authorization: Bearer $VIRTUAL_KEY" -H 'Content-Type: application/json' \
  -H 'Content-Language: fr' \
  -d '{"model":"codex-phi-local","messages":[{"role":"user","content":"Résume les étapes du rapprochement bancaire."}]}'
```

## Recette avant ouverture

Effectuer les essais sur une copie isolée, avec clés et données fictives. Archiver résultats, digests, opérateur et date.

1. Vérifier une réponse 200 par équipe et langue. Vérifier le refus sans clé, après révocation, avec modèle hors équipe et sur les routes administration, outils et fichiers.
2. Remplacer le backend modèle par un récepteur de recette dans le réseau interne. Observer exclusivement les requêtes synthétiques. Envoyer « Marie Dupont utilise marie@example.org » et « Alice Smith uses alice@example.org » dans leurs langues. Vérifier marqueurs et absence des valeurs au récepteur, puis tester numéros de téléphone, IBAN de test et cartes de test. Une réponse du modèle ne prouve pas le masquage.
3. Arrêter successivement Analyzer et Anonymizer. Une requête contenant un courriel doit échouer sans aucune arrivée au récepteur. Rétablir les services et vérifier la reprise. Tester les règles de secrets, les entrées longues et les faux positifs avec un corpus métier FR/EN.
4. Utiliser une équipe de recette avec limites basses. Dépasser le RPM, le TPM puis le budget, vérifier les rejets et la progression réelle des compteurs avant et après redémarrage. Confirmer que l’équipe voisine reste opérationnelle.
5. Envoyer un marqueur synthétique unique, contrôler logs frontal, Docker, APM, base et sauvegardes pour vérifier l’absence de contenu et de clés en clair. Documenter résidence et restauration. Un échec de masquage, de cloisonnement, de comptabilité ou de fermeture sur panne bloque l’ouverture.

Références techniques : [Presidio pour LiteLLM](https://docs.litellm.ai/docs/proxy/guardrails/pii_masking_v2), [clés virtuelles](https://docs.litellm.ai/docs/proxy/virtual_keys), [Microsoft Presidio](https://microsoft.github.io/presidio/). Voir aussi la [checklist RGPD et AI Act](CONFORMITE.md).

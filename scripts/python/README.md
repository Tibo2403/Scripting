# MCP Server

This directory contains a read-only Python MCP server for browsing and checking
the scripts in this repository.

## Tools

- `list_scripts` lists the available PowerShell, Python, and Bash files.
- `read_script` reads a script using a path relative to `scripts/`.
- `search_scripts` searches for text and returns matching lines.
- `describe_script` returns metadata and a short preview.
- `validate_script` checks syntax without executing the script.
- `list_documentation` lists the Markdown documentation files.
- `read_documentation` reads one Markdown file.
- `get_repository_summary` returns script and documentation statistics.

Python validation uses the standard library parser. Bash and PowerShell
validation use `bash -n` and the PowerShell parser when those programs are
available in `PATH`.

## Installation

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r .\scripts\python\requirements.txt
```

## Run

```powershell
python .\scripts\python\mcp_server.py
```

The Streamable HTTP endpoint is available at:

```text
http://localhost:8000/mcp
```

To inspect the server:

```powershell
npx -y @modelcontextprotocol/inspector
```

Connect the inspector to `http://localhost:8000/mcp`.

## Codex Cost Router

`codex_cost_router.py` is an optional Windows-friendly wrapper for Codex CLI and
a local LiteLLM OSS proxy. It can clean prompts, compress logs, estimate tokens,
apply budgets, and route one-shot Codex tasks to `codex-light`,
`codex-default`, `codex-long`, or `codex-deep`. The local LiteLLM config
dispatches those aliases across OpenAI and Gemini while keeping API keys in
environment variables. When `HF_TOKEN` is available, it can also route Hugging
Face and multi-provider tasks through the `codex-hf-cheap` and `codex-hf-fast`
LiteLLM aliases, or launch an optional `cost-routing-hf` Codex profile that
points directly at the Hugging Face router. `codex-qwen-local` is available as
a local Ollama fallback through `qwen2.5-coder:3b`.
`codex-routing-policy.yaml` keeps the default provider rules and fallback order
editable without changing Python code.

See [`README_Codex_Cost_Routing.md`](README_Codex_Cost_Routing.md) for setup,
activation, LiteLLM configuration, and usage instructions. For a quick choice
between Standard Codex, LiteLLM, Hugging Face, direct Ollama, and the sovereign
WebUI stack, see [`../../docs/codex-routing-modes.md`](../../docs/codex-routing-modes.md).

To enter OpenAI, Gemini, or Hugging Face keys through a local page for one
session, run `Start-CodexKeySessionWeb.ps1` and open
`http://127.0.0.1:8787/`. Keys are kept in memory for the LiteLLM subprocess
and are not written to disk. Use `Test-CodexLiteLLMDispatch.ps1` for a quick
proxy check, or `healthcheck-litellm-routes.ps1` for a live authenticated check
of the current Codex aliases. Both scripts read the local proxy key from
`LITELLM_API_KEY` or `%TEMP%\codex-litellm-proxy.key` and never print provider
tokens. Add `-Call -Model codex-hf-cheap` after entering a provider key to make
one minimal dispatch request.

## LLM Review Tools

`llm_bias_multi_agent.py` is a provider-agnostic multi-agent manager for
reviewing and revising LLM answers without calling an LLM provider. See
[`README_LLM_Bias_Multi_Agent.md`](README_LLM_Bias_Multi_Agent.md).

## Audit du registre SQLite des décisions LLM

Depuis la racine du dépôt, remplacer le chemin par celui d’une base existante.
Python 3.11+ avec SQLite 3.37+ suffit sous Windows, Linux ou macOS. Aucun paquet
à installer ni privilège administrateur requis.

```powershell
python scripts/python/audit_sqlite.py chemin/registre.sqlite3 decisions --match task_type reason
python scripts/python/audit_sqlite.py chemin/registre.sqlite3 outcomes --match notes
```

Le script accepte toute table SQLite ordinaire. Il parcourt une table par
invocation en lecture seule et écrit le rapport JSON sur stdout. Il renvoie 0
si l’analyse réussit et 1 en cas d’erreur d’accès ou de lecture. Les anomalies
sont des mesures que la CI peut comparer à ses seuils. Les index temporaires
de signatures SHA-256 sont créés dans le répertoire temporaire puis supprimés.
Prévoir de l’espace disque proportionnel au nombre de lignes et de valeurs
distinctes. La mémoire de traitement dépend surtout de la plus grande ligne
et du cache SQLite.

**Interpréter le rapport.** Le DDL et les index décrivent la base fournie.
`outside_affinity` compte les valeurs hors de la famille de types attendue,
hors NULL. Les dates ISO et les nombres en texte sont des pistes à vérifier
avant conversion, surtout pour les identifiants à zéros initiaux.
`exact_float32_real` compte les réels qui supportent un aller-retour en simple
précision à l’identique. Cela ne garantit rien pour les prochains lots.
`null_rate` est une fraction entre 0 et 1. Les textes blancs sont comptés
séparément. Les longueurs sont exprimées en caractères Unicode et incluent
les textes vides. Les indices de mauvais encodage demandent une revue.

La cardinalité compte les valeurs distinctes hors NULL en distinguant leur
type de stockage. Les doublons exacts portent sur la ligne entière.
`--match` rapproche les lignes dont les champs choisis coïncident après
normalisation Unicode NFKC, de la casse et des espaces. Sans cette option,
toutes les colonnes participent. Le compteur mesure les lignes excédentaires,
après exclusion des répétitions exactes et des clés entièrement vides.
Il détecte des variantes typographiques, pas des paraphrases.

`logical_database_bytes` couvre toutes les pages logiques de la base,
index et pages libres compris. Ne pas additionner cette mesure entre tables.
`estimated_decoded_row_bytes_sum` estime l’encombrement cumulé des tuples
Python et de leurs cellules décodées avec `sys.getsizeof`. Elle compte chaque
occurrence et exclut le conteneur d’une éventuelle collection. Le pic de RAM du
processus et la taille d’un DataFrame nécessitent une mesure distincte.

**Contrôles de mise en production pour le registre.** Exiger un résultat vide
pour `PRAGMA foreign_key_check`, un identifiant non blanc et unique par table,
des coûts et latences finis et positifs ou nuls, un succès dans {0, 1}, et un
score qualité NULL ou compris entre 0 et 1. Vérifier que les horodatages sont
interprétables avec un fuseau et que `alternative_models` se décode en liste
de chaînes. Pour un corpus IA, vérifier la classification et les droits,
l’absence de texte vide après nettoyage, le budget réel en tokens par segment
et l’unicité de (requête, version du contenu, position du segment).
Un approbateur absent peut être légitime selon le mode et le risque.

Test reproductible depuis la racine :

```powershell
python -m unittest discover -s scripts/python/tests -p test_audit_sqlite.py -v
```

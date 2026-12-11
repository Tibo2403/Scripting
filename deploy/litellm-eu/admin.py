"""Administration locale via docker compose exec. Une émission de clé par appel."""
import argparse
import json
import os
import sys
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

# Équipe, modèles autorisés, budget USD/30j, RPM et TPM
TEAMS = {
    "Finance": (["codex-phi-local"], 40, 20, 24000),
    "RH": (["codex-phi-local"], 25, 10, 12000),
    "Dev": (["codex-qwen-local"], 60, 30, 48000),
}


def post(route: str, body: dict) -> dict:
    req = Request("http://127.0.0.1:4000/" + route, data=json.dumps(body).encode(),
                  headers={"Authorization": "Bearer " + os.environ["LITELLM_MASTER_KEY"],
                           "Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(req, timeout=30) as response:
        data = json.load(response)
    if not isinstance(data, dict):
        raise ValueError("Réponse API invalide")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["team", "key"])
    parser.add_argument("team", choices=TEAMS)
    parser.add_argument("--alias", help="Identifiant technique opaque et unique")
    args = parser.parse_args()
    models, budget, rpm, tpm = TEAMS[args.team]
    team_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "urn:scripting:litellm-eu:" + args.team))
    if args.action == "team":
        data = post("team/new", {"team_id": team_id, "team_alias": args.team, "models": models,
                                 "max_budget": budget, "budget_duration": "30d",
                                 "rpm_limit": rpm, "tpm_limit": tpm})
        if data.get("team_id") != team_id:
            raise ValueError("Identifiant d’équipe inattendu")
        print(team_id)
        return
    if not args.alias or sys.stdout.isatty():
        parser.error("Fournir --alias et rediriger stdout vers le coffre de secrets.")
    data = post("key/generate", {"team_id": team_id, "models": models, "key_alias": args.alias,
                                 "duration": "30d", "allowed_routes": ["/v1/chat/completions"],
                                 "rpm_limit": rpm, "tpm_limit": tpm})
    key = data.get("key")
    if not isinstance(key, str) or not key.startswith("sk-"):
        raise ValueError("Clé absente de la réponse")
    print(key)


if __name__ == "__main__":
    try:
        main()
    except HTTPError as exc:
        sys.exit(f"Échec API HTTP {exc.code}. Vérifier l’état avant de réessayer.")
    except (URLError, TimeoutError, ValueError, KeyError) as exc:
        sys.exit(f"Échec de l’administration ({type(exc).__name__}).")

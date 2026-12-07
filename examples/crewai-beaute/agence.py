"""Lancer les neuf missions CrewAI de l’agence beauté."""

import argparse
from functools import partial
import os
from pathlib import Path
import sys
import tempfile
import tomllib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from crewai.tasks.task_output import TaskOutput

DOSSIER = Path(__file__).resolve().parent


def enregistrer(chemin: Path, resultat: "TaskOutput") -> None:
    chemin.write_text(resultat.raw, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", type=Path, default=DOSSIER / "brief.txt")
    parser.add_argument("--sortie", type=Path, default=DOSSIER / "livrables")
    parser.add_argument("--verifier", action="store_true", help="Afficher le plan hors ligne.")
    args = parser.parse_args()
    brief = args.brief.read_text(encoding="utf-8-sig").strip()
    if not brief:
        parser.error("Le brief est vide.")
    config = tomllib.loads((DOSSIER / "equipe.toml").read_text(encoding="utf-8"))
    missions = config["mission"]
    if not missions:
        parser.error("L’équipe doit contenir au moins une mission.")
    ids: set[str] = set()
    for mission in missions:
        identifiant = mission["id"]
        if not identifiant.isascii() or not identifiant.isalpha() or identifiant in ids:
            parser.error(f"Identifiant invalide ou en double : {identifiant}")
        if not set(mission["contexte"]) <= ids:
            parser.error(f"Dépendance inconnue ou hors séquence pour {identifiant}")
        ids.add(identifiant)
        if args.verifier:
            print(f"{mission['role']} <- {', '.join(mission['contexte']) or 'brief'}")
    if args.verifier:
        return 0
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("Configurez OPENAI_API_KEY pour lancer la campagne.")

    from crewai import Agent, Crew, Process, Task

    args.sortie.mkdir(parents=True, exist_ok=True)
    destination = Path(tempfile.mkdtemp(prefix="campagne-", dir=args.sortie)).resolve()
    print(f"Dossier de campagne : {destination}", flush=True)
    agents = []
    taches = {}
    for numero, mission in enumerate(missions, 1):
        agent = Agent(
            role=mission["role"],
            goal=mission["objectif"],
            backstory=config["consigne"],
            allow_delegation=False,
            llm=os.getenv("CREWAI_MODEL", "openai/gpt-4o-mini"),
        )
        agents.append(agent)
        identifiant = mission["id"]
        taches[identifiant] = Task(
            description=mission["tache"] + "\n\nBrief client :\n{brief}",
            expected_output=mission["livrable"],
            agent=agent,
            context=[taches[ref] for ref in mission["contexte"]],
            callback=partial(enregistrer, destination / f"{numero:02d}-{identifiant}.md"),
        )
    crew = Crew(agents=agents, tasks=list(taches.values()), process=Process.sequential)
    crew.kickoff(inputs={"brief": brief})
    print(f"Campagne terminée dans {destination}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, UnicodeError, ValueError, KeyError, ImportError) as exc:
        sys.exit(f"Échec de la campagne : {exc}")

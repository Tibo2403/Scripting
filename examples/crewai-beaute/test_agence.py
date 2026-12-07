"""Vérifier les relais et les sorties avec le moteur CrewAI et un modèle simulé."""

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import agence


class CampagneTest(unittest.TestCase):
    def test_neuf_livrables_sans_appel_api(self) -> None:
        environnement = {
            "OPENAI_API_KEY": "simulation",
            "CREWAI_MODEL": "openai/gpt-4o-mini",
            "CREWAI_DISABLE_TELEMETRY": "true",
            "OTEL_SDK_DISABLED": "true",
        }
        with tempfile.TemporaryDirectory() as dossier, patch.dict(os.environ, environnement):
            from crewai import LLM

            modele = type(LLM(model=environnement["CREWAI_MODEL"]))
            reponses = [f"Final Answer: Livrable simulé {i}" for i in range(1, 10)]
            with (
                patch.object(modele, "call", side_effect=reponses) as appel,
                patch.object(sys, "argv", ["agence.py", "--sortie", dossier]),
            ):
                self.assertEqual(agence.main(), 0)
            fichiers = sorted(Path(dossier).glob("campagne-*/*.md"))
            self.assertEqual(len(fichiers), 9)
            for numero, fichier in enumerate(fichiers, 1):
                self.assertIn(f"Livrable simulé {numero}", fichier.read_text(encoding="utf-8"))
            self.assertEqual(appel.call_count, 9)
            revue = str(appel.call_args_list[6])
            for numero in (5, 6):
                self.assertIn(f"Livrable simulé {numero}", revue)

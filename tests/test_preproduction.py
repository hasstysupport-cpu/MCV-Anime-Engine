import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from studio import project as p, screenplay, planner
from studio.styles import STYLES,effective_style
from studio.sdxl_backend import MODELS,ImageWorker
from studio.cli import image_engine

class PreproductionTest(unittest.TestCase):
    def setUp(self):
        self.plan=json.loads(Path("examples/studio/project.json").read_text())
    def test_styles_and_project_schema(self):
        self.assertEqual(len(STYLES),12)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for style in STYLES:
                self.plan["style_id"]=style
                p.validate(self.plan,root)
                self.assertIn(STYLES[style]["prompt"],effective_style(self.plan))
            self.plan["style_id"]="unknown"
            with self.assertRaises(ValueError):p.validate(self.plan,root)
    def test_script_export_and_speaker_validation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            p.validate(self.plan,root)
            path=screenplay.export(root,self.plan)
            self.assertIn("What was that light?",(path/"screenplay.md").read_text())
            self.assertIn("keeper",(path/"dialogue.csv").read_text(encoding="utf-8-sig"))
            self.plan["shots"][0]["dialogue"][0]["speaker"]="Missing"
            with self.assertRaises(ValueError):p.validate(self.plan,root)
    def test_sdxl_route_and_reference_limit_without_gpu(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for model in MODELS:
                self.plan["image_model"]=model
                p.validate(self.plan,root)
                with patch.object(p,"required_gpu"):
                    worker,context=image_engine(root,self.plan,root/"comfy",root,True)
                self.assertIsInstance(worker,ImageWorker)
                with self.assertRaises(ValueError):
                    worker.render_image(None,root/"board.png","prompt",[root/"one",root/"two"],(768,432),42)
    def test_local_planner_instructions(self):
        messages=planner.instructions("Original pilot","midnight-ink",3)
        self.assertEqual(messages[0]["role"],"system")
        self.assertIn("at most 3",messages[1]["content"])
        self.assertIn(STYLES["midnight-ink"]["prompt"],messages[1]["content"])

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace, ModuleType
from unittest.mock import patch

from progress_ui import run_live, update_status, panel_html
from prepare_model import download, required_file


class ProgressTests(unittest.TestCase):
    def test_progress_and_heartbeat(self):
        updates = []
        cmd = [sys.executable, "-u", "-c",
            'import time; print("MCV_STATUS download"); '
            'print(\'MCV_PROGRESS {"done":2,"total":8,"detail":"2/8 bytes"}\'); '
            'print("partial <download>",end="\\r",flush=True); time.sleep(1.7); '
            'print("complete")']
        run_live(cmd, "test", on_update=updates.append)
        self.assertGreaterEqual(len(updates), 4)
        self.assertTrue(any("25%" in u and "2/8 bytes" in u for u in updates))
        self.assertTrue(any("partial &lt;download&gt;" in u for u in updates))
        self.assertIn("✓ اكتمل", updates[-1])

    def test_failure_not_complete(self):
        updates = []
        with self.assertRaises(subprocess.CalledProcessError):
            run_live([sys.executable, "-c", "print('boom'); raise SystemExit(17)"],
                     "failure", on_update=updates.append)
        self.assertIn("✗ توقف بخطأ", updates[-1])
        self.assertIn("boom", updates[-1])
        self.assertNotIn("✓ اكتمل", updates[-1])

    def test_reset_and_unknown_progress(self):
        state = {}
        update_status(state, 'MCV_PROGRESS {"done":2,"total":4}')
        self.assertEqual(state["percent"], 50)
        update_status(state, "MCV_STATUS decoding")
        self.assertIsNone(state["percent"])
        update_status(state, 'MCV_PROGRESS {"done":6,"total":4}')
        self.assertIsNone(state["percent"])
        self.assertIn("المدة غير محددة", panel_html("test",state,[],1))

    def test_inline_notebook_matches_helper(self):
        nb=json.loads(Path("Colab.ipynb").read_text())
        cell=next(c for c in nb["cells"] if c["id"]=="live-progress")
        self.assertEqual("".join(cell["source"]), Path("progress_ui.py").read_text())

    def test_model_download_sizes(self):
        names=["model_index.json","text_encoder/config.json","transformer/config.json",
               "vae/config.json","scheduler/scheduler_config.json","tokenizer/tokenizer_config.json",
               "text_encoder/model.safetensors","transformer/model.safetensors","vae/model.safetensors"]
        self.assertFalse(required_file("media/demo.mp4"))
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/"snapshot"
            sizes={}
            for i,name in enumerate(names,1):
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
                p.write_bytes(b"x"*i);sizes[name]=i
            mod=ModuleType("huggingface_hub")
            mod.HfApi=lambda: SimpleNamespace(model_info=lambda *args,**kwargs:
                SimpleNamespace(sha="revision",siblings=[SimpleNamespace(rfilename=n,size=sizes[n]) for n in names]))
            def get_file(model, filename, revision):
                self.assertEqual(revision,"revision")
                return str(root/filename)
            mod.hf_hub_download=get_file
            output=Path(folder)/"model.txt"
            with patch.dict(sys.modules,{"huggingface_hub":mod}), patch("builtins.print") as logs:
                self.assertEqual(download("model",output),root)
                events=[json.loads(c.args[0].removeprefix("MCV_PROGRESS ")) for c in logs.call_args_list
                        if isinstance(c.args[0],str) and c.args[0].startswith("MCV_PROGRESS ")]
                self.assertEqual(events[-1]["done"],sum(sizes.values()))
                self.assertEqual(events[-1]["total"],sum(sizes.values()))
                self.assertEqual(output.read_text(),str(root))
                (root/names[-1]).write_bytes(b"bad")
                with self.assertRaises(RuntimeError):
                    download("model",Path(folder)/"bad.txt")
                self.assertFalse((Path(folder)/"bad.txt").exists())


if __name__=="__main__":
    unittest.main()

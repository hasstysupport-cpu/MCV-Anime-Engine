import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from types import ModuleType, SimpleNamespace

from engine import Engine, validate, verify_video
from bot import credentials
import setup_runtime


def real_video(path, frames=9, fps=16):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", f"color=c=blue:s=384x256:r={fps}",
                    "-frames:v", str(frames), "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
                   check=True)


class Tests(unittest.TestCase):
    def test_validate(self):
        validate("a scene", 384, 256, 25, 20, 16, 42)
        for values in [("",384,256,25,20,16,42), ("ok",385,256,25,20,16,42),
                       ("ok",384,256,24,20,16,42), ("ok",384,256,25,0,16,42)]:
            with self.assertRaises(ValueError):
                validate(*values)

    def test_bot_credentials(self):
        with self.assertRaises(ValueError):
            credentials({})
        with self.assertRaises(ValueError):
            credentials({"TELEGRAM_BOT_TOKEN":"123:fake","TELEGRAM_OWNER_ID":"0"})
        self.assertEqual(credentials({"TELEGRAM_BOT_TOKEN":"123:fake","TELEGRAM_OWNER_ID":"77"}),("123:fake",77))

    def test_notebook(self):
        nb=json.loads(Path("Colab.ipynb").read_text())
        for cell in nb["cells"]:
            if cell["cell_type"]=="code":
                compile("".join(cell["source"]),cell["id"],"exec")
        self.assertEqual(nb["metadata"]["accelerator"], "GPU")
        self.assertNotIn("getpass",json.dumps(nb))

    def test_doctor_cli_help(self):
        p=subprocess.run([sys.executable,"engine.py","--help"],capture_output=True,text=True,check=True)
        self.assertIn("generate",p.stdout)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_real_video_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"test.mp4"
            real_video(p)
            self.assertEqual(verify_video(p,384,256,9,16)["nb_read_frames"],"9")
            with self.assertRaises(RuntimeError):
                verify_video(p,384,256,17,16)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    def test_atomic_output(self):
        engine=Engine.__new__(Engine)
        engine.torch=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:False,OutOfMemoryError=MemoryError))
        engine._encode=MagicMock(return_value={})
        engine._render=MagicMock(return_value=[None]*9)
        mod=ModuleType("diffusers.utils")
        mod.export_to_video=lambda frames,path,**kwargs:real_video(path,9,kwargs["fps"])
        with tempfile.TemporaryDirectory() as folder, patch.dict(sys.modules, {"diffusers.utils":mod}):
            path=Path(folder)/"result.mp4"
            engine.generate("scene",path,width=384,height=256,frames=9)
            self.assertTrue(path.is_file())
            old=path.read_bytes()
            mod.export_to_video=lambda frames,path,**kwargs:real_video(path,8,kwargs["fps"])
            with self.assertRaises(RuntimeError):
                engine.generate("scene",path,width=384,height=256,frames=9)
            self.assertEqual(path.read_bytes(),old)
            self.assertEqual(list(Path(folder).glob("*.mp4")),[path])

    def test_setup_reuses_env(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            py=path/"bin"/"python"
            py.parent.mkdir()
            py.touch()
            with patch.object(setup_runtime,"run") as run, patch.object(setup_runtime.subprocess,"check_output",return_value="2.8.0+cu128\n"):
                self.assertEqual(setup_runtime.setup(path),py)
                self.assertEqual(run.call_count,2)
                self.assertIn("--python",run.call_args_list[0].args[0])
                self.assertIn("-c",run.call_args_list[0].args[0])


if __name__=="__main__":
    unittest.main()

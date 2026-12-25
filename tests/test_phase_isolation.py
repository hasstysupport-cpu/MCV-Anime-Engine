"""Low-RAM worker orchestration tests (CPU; no simulated GPU claims)."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, call
import film_pipeline as fp

class PhaseIsolation(unittest.TestCase):
    def test_real_subprocesses_exit_before_next_phase(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);script=root/"worker.py"
            script.write_text("""import argparse,os
from pathlib import Path
p=argparse.ArgumentParser()
for k in ('work','mode','phase'):p.add_argument('--'+k)
a=p.parse_args();root=Path(a.work)
assert os.environ['HF_HUB_DISABLE_XET']=='1'
assert os.environ['HF_HUB_ENABLE_HF_TRANSFER']=='0'
if a.phase=='boards':
    (root/'boards.saved').write_text(str(os.getpid()))
else:
    old=int((root/'boards.saved').read_text())
    assert old != os.getpid()
    assert not Path('/proc',str(old)).exists(), 'board process still alive'
    (root/'motion.saved').write_text(str(os.getpid()))
""")
            with patch.object(fp,"__file__",str(script)):
                fp.run_phase(root,"episode","boards")
                fp.run_phase(root,"episode","motion")
            self.assertTrue((root/"motion.saved").is_file())
    def test_killed_phase_is_not_success(self):
        with patch.object(fp.subprocess,"run",return_value=subprocess.CompletedProcess([], -9)):
            with self.assertRaises(subprocess.CalledProcessError) as ctx:
                fp.run_phase(Path("/tmp"),"episode","boards")
        self.assertEqual(ctx.exception.returncode,-9)
    def test_supervisor_only_runs_motion_after_boards_success(self):
        for mode,expected in [("episode",["boards","motion"]),("boards",["boards"]),("preview",["boards","motion"]),("opening",["boards","motion"])]:
            with patch("sys.argv",["film_pipeline.py","--work","/tmp","--mode",mode]),patch.object(fp,"verify_plan",return_value= ([],{"total_frames":33089})),patch.object(fp,"run_phase") as phase:
                fp.main()
                self.assertEqual([c.args[-1] for c in phase.call_args_list],expected)
        with patch("sys.argv",["film_pipeline.py","--work","/tmp"]),patch.object(fp,"verify_plan",return_value=([],{"total_frames":33089})),patch.object(fp,"run_phase",side_effect=subprocess.CalledProcessError(-9,[])) as phase:
            with self.assertRaises(subprocess.CalledProcessError):fp.main()
            phase.assert_called_once()
if __name__=="__main__":unittest.main()

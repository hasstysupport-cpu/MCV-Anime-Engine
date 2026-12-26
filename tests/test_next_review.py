import tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
import next_review as r

def sample(path,size):
    im=Image.new("RGB",size,"#faf4e4");ImageDraw.Draw(im).rectangle((2,2,size[0]//2,size[1]//2),fill="#443322");path.parent.mkdir(parents=True,exist_ok=True);im.save(path)
def fake(cmd,work):
    sample(Path(cmd[cmd.index("-o")+1]),r.SIZE);return {"synthetic":True}
class ReviewTests(unittest.TestCase):
    def test_four_panel_cache_and_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp)
            for cid in ("HERO","AMMAR"):sample(r.s.reference(work,cid),r.SIZE)
            with patch.object(r.s,"launch",side_effect=fake) as gen:
                sheet=r.render(work,"fake");self.assertEqual(gen.call_count,4)
                with Image.open(sheet) as im:self.assertEqual(im.size,(1280,1980))
                r.render(work,"fake");self.assertEqual(gen.call_count,4)
                with zipfile.ZipFile(r.pack(sheet.parent)) as z:
                    self.assertEqual(len(z.namelist()),10);self.assertIsNone(z.testzip())

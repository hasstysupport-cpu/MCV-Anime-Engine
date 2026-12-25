import json, shutil, tempfile, unittest, wave, zipfile
from pathlib import Path
from film_pack import extract,sha
from align_film_audio import align
from film_timeline import split_frames
from film_pipeline import ff, valid_clip, concat_video, compose

class FilmTests(unittest.TestCase):
    def test_notebook(self):
        d=json.loads(Path("Film.ipynb").read_text())
        for c in d["cells"]:
            if c["cell_type"]=="code":compile("".join(c["source"]),c["id"],"exec")
        self.assertNotIn("drive.mount",json.dumps(d))
        self.assertIn("film_pack.py",json.dumps(d))

    def test_frame_allocation(self):
        self.assertEqual(sum(split_frames(33089,[1,2,3])),33089)

    def test_zip_verify_and_traversal(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);z=d/"a.zip"
            with zipfile.ZipFile(z,"w") as f:f.writestr("ok.txt","safe")
            extract(z,d/"ok",sha(z))
            self.assertEqual((d/"ok/ok.txt").read_text(),"safe")
            with zipfile.ZipFile(z,"w") as f:f.writestr("../bad.txt","bad")
            with self.assertRaises(RuntimeError):extract(z,d/"bad",sha(z))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_pcm_and_mux(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);root=d/"recording";root.mkdir();(root/"scenes").mkdir()
            def wav(path,data):
                with wave.open(str(path),"wb") as w:
                    w.setparams((1,2,24000,0,"NONE","not compressed"));w.writeframes(data)
            raw=[];rows=[]
            for i in range(1,13):
                sid=f"S{i:02}";lid=sid+"_L001_NARR";data=(i.to_bytes(2,"little",signed=True))*2400
                (root/"lines"/sid).mkdir(parents=True)
                wav(root/"lines"/sid/(lid+".wav"),data);wav(root/"scenes"/(sid+".wav"),data)
                raw.append(data)
                rows.append(dict(scene=sid,line_id=lid,voice_id="NARR",text="test"))
            wav(root/"KHAWF_EP1_MASTER.wav",(b"\0"*48000).join(raw))
            (root/"recording_manifest.json").write_text(json.dumps(rows))
            t=align(root,d/"audio")
            self.assertEqual(t["line_count"],12)
            self.assertEqual(t["scenes"][1]["start_sample"],26400)
            n=t["total_frames"]
            p=d/"video.mp4";ff("-f","lavfi","-i","color=c=blue:s=576x320:r=24","-frames:v",n,"-c:v","libx264","-pix_fmt","yuv420p",p)
            self.assertTrue(valid_clip(p,n))
            joined=d/"joined.mp4";concat_video([p],joined,n)
            final=d/"final.mp4";compose(d,joined,final,n)
            self.assertTrue(valid_clip(final,n))

if __name__=="__main__":unittest.main()

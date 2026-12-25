import hashlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import github_assets as a

class Tests(unittest.TestCase):
    def test_download_and_cache(self):
        bits=[b'abc',b'defg']
        payload=b''.join(bits)
        def sha1(x):return hashlib.sha1(f"blob {len(x)}\0".encode()+x).hexdigest()
        digest=hashlib.sha256(payload).hexdigest()
        parts=[dict(path=f"ep01/test/part-{i:03}.bin",bytes=len(b),git_blob_sha1=sha1(b)) for i,b in enumerate(bits)]
        manifest={"archives":{"test":{"filename":"test.zip","bytes":len(payload),"sha256":digest,"parts":parts}}}
        def open_url(url,timeout):
            if url.endswith("manifest.json"):return io.BytesIO(json.dumps(manifest).encode())
            return io.BytesIO(bits[int(url[-7:-4])])
        with tempfile.TemporaryDirectory() as folder,patch.dict(a.EXPECTED,{"test":("test.zip",len(payload),digest)}):
            dest=Path(folder)/"test.zip"
            self.assertEqual(a.fetch_archive("test",dest,opener=open_url),dest)
            self.assertEqual(dest.read_bytes(),payload)
            self.assertEqual(a.fetch_archive("test",dest,opener=lambda *args,**kwargs:self.fail("cache should not fetch")),dest)
    def test_rejects_corrupt_part(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"bad";p.write_bytes(b"abc")
            self.assertFalse(a.valid_part(p,{"bytes":3,"git_blob_sha1":"0"*40}))
if __name__=="__main__":unittest.main()

import hashlib, io, json, tempfile, unittest, urllib.error
from email.message import Message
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
            self.assertEqual(a.fetch_archive("test",dest,opener=open_url,sleeper=lambda _:None),dest)
            self.assertEqual(dest.read_bytes(),payload)
            self.assertEqual(a.fetch_archive("test",dest,opener=lambda *args,**kwargs:self.fail("cache should not fetch")),dest)
    def test_503_retry_keeps_valid_cached_part(self):
        bits=[b"first",b"second"]
        payload=b"".join(bits); digest=hashlib.sha256(payload).hexdigest()
        parts=[dict(path=f"ep01/test/part-{i:03}.bin",bytes=len(b),
                    git_blob_sha1=hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()) for i,b in enumerate(bits)]
        manifest={"archives":{"test":{"filename":"test.zip","bytes":len(payload),"sha256":digest,"parts":parts}}}
        calls=[];sleeps=[]
        def open_url(url,timeout):
            calls.append(url)
            if url.endswith("manifest.json"):return io.BytesIO(json.dumps(manifest).encode())
            if url.endswith("part-000.bin"):self.fail("verified part should not redownload")
            if sum(x.endswith("part-001.bin") for x in calls)==1:
                headers=Message();headers["Retry-After"]="8"
                raise urllib.error.HTTPError(url,503,"Backend.max_conn reached",headers,io.BytesIO())
            return io.BytesIO(bits[1])
        with tempfile.TemporaryDirectory() as folder,patch.dict(a.EXPECTED,{"test":("test.zip",len(payload),digest)}):
            dest=Path(folder)/"test.zip";cache=Path(str(dest)+".parts");cache.mkdir()
            (cache/"000.bin").write_bytes(bits[0])
            a.fetch_archive("test",dest,opener=open_url,sleeper=sleeps.append)
            self.assertEqual(dest.read_bytes(),payload)
            self.assertEqual(len(calls),3)
            self.assertGreaterEqual(sleeps[0],8)

    def test_no_retry_for_permission_denial(self):
        calls=[]
        def fail():
            calls.append(1)
            raise urllib.error.HTTPError("https://example.com",403,"Forbidden",Message(),io.BytesIO())
        with self.assertRaises(urllib.error.HTTPError):
            a.with_retry(fail,"test",sleeper=lambda _:self.fail("should not retry 403"))
        self.assertEqual(len(calls),1)

    def test_rejects_corrupt_part(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"bad";p.write_bytes(b"abc")
            self.assertFalse(a.valid_part(p,{"bytes":3,"git_blob_sha1":"0"*40}))
if __name__=="__main__":unittest.main()

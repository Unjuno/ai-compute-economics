"""Offline CP57 round-trip tests; generated receipts are synthetic."""
import json
from pathlib import Path
import tempfile
import warnings
import zipfile

from src import prospective as p, prospective_gpu as g
from research.pilot_rehearsal_2027 import rehearse as r
from research.private_archive_2027 import archive as a


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("negative case accepted")


def main():
    with tempfile.TemporaryDirectory(prefix="cp57-synthetic-") as directory:
        temp = Path(directory)
        core, gpu = temp / "core", temp / "gpu"
        core.mkdir()
        gpu.mkdir()
        receipts = r.seed_stores(core, gpu, False)
        env = r.test_env(temp)
        before = r.snapshot(core, gpu)
        assert p.verify(core)["receipts"] == 23 and g.verify(gpu)["receipts"] == 7
        original = r.run_audit(core, gpu, env)
        assert original.returncode == 0, original.stderr
        archive = temp / "roundtrip.zip"
        info = a.pack(core, gpu, archive)
        sha = info["archive_sha256"]
        dest = temp / "restored"
        assert a.read_archive(archive, sha, dest) == info
        c, q = (dest / k for k in a.PREFIXES)
        assert r.snapshot(c, q) == before == r.snapshot(core, gpu)
        assert p.verify(c)["receipts"] == 23 and g.verify(q)["receipts"] == 7
        replay = r.run_audit(c, q, env)
        assert replay.returncode == 0, replay.stderr
        report = json.loads(replay.stdout)
        assert report == json.loads(original.stdout)
        r.verify_report(report, receipts, False)
        assert r.snapshot(c, q) == before
        # Negative cases use only synthetic archives.
        reject(lambda: a.read_archive(archive, "0" * 64))
        reject(lambda: a.read_archive(archive, sha, dest))
        reject(lambda: a.pack(core, gpu, archive))
        assert r.snapshot(c, q) == before and a.digest(archive) == sha
        for kind in ("unlisted", "wrong_body", "duplicate", "bad_manifest"):
            altered = temp / (kind + ".zip")
            with zipfile.ZipFile(archive) as z, zipfile.ZipFile(altered, "w") as other:
                entries = {i.filename: z.read(i) for i in z.infolist()}
                key = next(k for k in entries if k.startswith(a.PREFIXES[0] + "/"))
                if kind == "unlisted":
                    entries["unexpected.txt"] = b"synthetic"
                if kind == "wrong_body":
                    entries[key] = b"incorrect"
                if kind == "bad_manifest":
                    entries[a.MANIFEST] = b'{"files":[],"files":[]}'
                for k, v in entries.items():
                    other.writestr(k, v)
                if kind == "duplicate":
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        other.writestr(a.README, b"duplicate")
            dest2 = temp / (kind + "-restore")
            reject(lambda: a.read_archive(altered, a.digest(altered), dest2))
            assert not dest2.exists()
        victim = next((core / "blobs").iterdir())
        victim.write_bytes(b"incorrect")
        bad = temp / "bad.zip"
        reject(lambda: a.pack(core, gpu, bad))
        assert not bad.exists()
        print("PASS CP57: synthetic cache pack/restore, identical semantic support audit, eight rejection cases; no actual observations")


if __name__ == "__main__":
    main()

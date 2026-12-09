"""CP57: private cache archive transport, never a source capture.

Standard library; no network; never import or execute archived software.
Restore bytes only. Run the pinned collectors' semantic verify separately.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LEGACY_SHA = "bacc055eb62844f74812c84b4f72bbe6ed3cd4a83fe96c706f848bcc163da763"
PREFIXES = ("cp46_capture_store", "cp49_gpu_store")
FOLDERS = {"blobs": ".json", "receipts": ".json", "software": ".py", "configs": ".json"}
HEX = re.compile(r"[0-9a-f]{64}\Z")
LIMIT_FILES = 6000
LIMIT_MEMBER = 32 * 1024**2
LIMIT_TOTAL = 4 * 1024**3
MANIFEST = "archive_manifest.json"
README = "README.txt"
KIND = "private_cumulative_source_cache"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest_stream(f):
    h = hashlib.sha256()
    for b in iter(lambda: f.read(1024**2), b""):
        h.update(b)
    return h.hexdigest()


def digest(path):
    with path.open("rb") as f:
        return digest_stream(f)


def strict_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            require(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    def bad(_):
        raise ValueError("nonfinite JSON")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def external(path):
    p = Path(path).expanduser().resolve()
    require(p != ROOT and ROOT not in p.parents, "private path inside repository")
    return p


def store_entry(name):
    parts = PurePosixPath(name).parts
    if len(parts) != 3 or parts[0] not in PREFIXES or parts[1] not in FOLDERS:
        return False
    f = PurePosixPath(parts[2])
    return f.suffix == FOLDERS[parts[1]] and HEX.fullmatch(f.stem) is not None


def safe_name(name):
    require(isinstance(name, str) and name and "\\" not in name and "\x00" not in name, "invalid member name")
    p = PurePosixPath(name)
    require(not p.is_absolute() and not any(x in (".", "..") for x in p.parts) and p.as_posix() == name, "invalid member path")


def inspect(z, outer_sha):
    infos = z.infolist()
    require(0 < len(infos) <= LIMIT_FILES and sum(x.file_size for x in infos) <= LIMIT_TOTAL, "archive bounds")
    members = {}
    for x in infos:
        safe_name(x.filename)
        mode = stat.S_IFMT(x.external_attr >> 16)
        require(x.filename not in members and not x.is_dir() and mode in (0, stat.S_IFREG) and not x.flag_bits & 1, "unsupported or duplicate member")
        require(x.file_size <= LIMIT_MEMBER, "member too large")
        members[x.filename] = x
    require(MANIFEST in members and README in members, "manifest/readme absent")
    require(members[MANIFEST].file_size <= 2 * 1024**2, "manifest too large")
    m = strict_json(z.read(MANIFEST))
    legacy = outer_sha == LEGACY_SHA
    require(isinstance(m, dict) and isinstance(m.get("files"), list), "manifest schema")
    require(legacy or (m.get("schema_version") == 1 and m.get("kind") == KIND), "unsupported manifest version")
    rows = {}
    for r in m["files"]:
        require(isinstance(r, dict) and set(r) == {"path", "bytes", "sha256"}, "manifest row schema")
        name, size, sha = r["path"], r["bytes"], r["sha256"]
        safe_name(name)
        require(name not in rows and name in members and name not in (MANIFEST, README), "manifest membership")
        require(type(size) is int and size == members[name].file_size and isinstance(sha, str) and HEX.fullmatch(sha), "manifest size/hash format")
        require(store_entry(name) or (legacy and name.startswith(("cp45_source_cache/", "cp50_mining_cache/"))), "non-cache member")
        if store_entry(name):
            require(PurePosixPath(name).stem == sha, "content-addressed name mismatch")
        with z.open(name) as f:
            require(digest_stream(f) == sha, "payload hash mismatch")
        rows[name] = r
    require(set(members) == set(rows) | {MANIFEST, README}, "unlisted archive member")
    # CRC/read of metadata too; outer digest pins README and manifest.
    z.read(README)
    return m, rows


def summary(path, sha, m, rows):
    return {"archive_sha256": sha, "archive_bytes": path.stat().st_size, "payload_files": len(rows),
            "payload_bytes": sum(r["bytes"] for r in rows.values()),
            "store_files": {k: sum(n.startswith(k + "/") for n in rows) for k in PREFIXES},
            "excluded_documentation_fingerprints": len(m.get("excluded_documentation_capture_fingerprints", [])),
            "scope": "byte integrity only; no source truth, timestamp attestation or scheduled success"}


def read_archive(path, expected_sha, destination=None):
    path = external(path)
    require(isinstance(expected_sha, str) and HEX.fullmatch(expected_sha) and path.is_file(), "archive and exact SHA256 required")
    require(path.stat().st_size <= LIMIT_TOTAL, "compressed archive too large")
    with path.open("rb") as f:
        sha = digest_stream(f)
        require(sha == expected_sha, "outer archive hash mismatch")
        f.seek(0)
        with zipfile.ZipFile(f) as z:
            m, rows = inspect(z, sha)
            if destination is not None:
                dest = external(destination)
                require(not dest.exists() and dest.parent.is_dir(), "restore requires new destination")
                require(path != dest and dest not in path.parents, "archive/destination overlap")
                dest.mkdir(mode=0o700, exist_ok=False)
                try:
                    for prefix in PREFIXES:
                        (dest / prefix).mkdir(mode=0o700)
                    for name, row in rows.items():
                        if not store_entry(name):
                            continue
                        target = dest.joinpath(*PurePosixPath(name).parts)
                        target.parent.mkdir(mode=0o700, exist_ok=True)
                        with z.open(name) as source, target.open("xb") as out:
                            shutil.copyfileobj(source, out, 1024**2)
                        require(target.stat().st_size == row["bytes"] and digest(target) == row["sha256"], "restored byte mismatch")
                    f.seek(0)
                    require(digest_stream(f) == sha, "archive changed during restoration")
                except BaseException:
                    shutil.rmtree(dest)
                    raise
            return summary(path, sha, m, rows)


def store_inventory(core, gpu):
    roots = [external(core), external(gpu)]
    require(roots[0] != roots[1] and roots[0] not in roots[1].parents and roots[1] not in roots[0].parents, "stores must be separate")
    rows = {}
    for root, prefix in zip(roots, PREFIXES):
        require(root.is_dir(), "store missing")
        for folder in root.iterdir():
            require(folder.name in FOLDERS and folder.is_dir() and not folder.is_symlink(), "unexpected store entry")
            for file in folder.iterdir():
                name = f"{prefix}/{folder.name}/{file.name}"
                require(file.is_file() and not file.is_symlink() and store_entry(name), "unexpected cache file")
                size = file.stat().st_size
                require(size <= LIMIT_MEMBER, "cache file too large")
                sha = digest(file)
                require(sha == file.stem, "cache filename hash mismatch")
                rows[name] = (file, {"path": name, "bytes": size, "sha256": sha})
    require(len(rows)+2 <= LIMIT_FILES and sum(r[1]["bytes"] for r in rows.values()) <= LIMIT_TOTAL-2*1024**2, "cache bounds")
    return rows


def pack(core, gpu, archive):
    """Call collector verify on both stores BEFORE this byte-transport command.

    Caller must quiesce stores and preserve the returned external SHA privately.
    No existing archive or receipt is replaced.
    """
    out = external(archive)
    roots = [external(core), external(gpu)]
    require(not out.exists() and out.parent.is_dir() and all(r != out and r not in out.parents for r in roots), "new archive outside stores required")
    rows = store_inventory(*roots)
    manifest = {"schema_version": 1, "kind": KIND, "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                "scope": "Private cumulative core and GPU cache bytes; not scheduled success or source verification.",
                "source_rights": "Source-specific terms retained; Coin Metrics CC BY-NC 4.0; no raw public redistribution grant.",
                "files": [rows[k][1] for k in sorted(rows)]}
    fd, tmp = tempfile.mkstemp(prefix=".cp57-", dir=out.parent)
    os.close(fd)
    tmp = Path(tmp)
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
            for name, (file, _) in sorted(rows.items()):
                z.write(file, name)
            z.writestr(MANIFEST, encode(manifest))
            z.writestr(README, b"Private cache transport. Do not publish raw archive. Verify restored stores using pinned collectors.\n")
        require(store_inventory(*roots) == rows, "cache changed during packing")
        sha = digest(tmp)
        read_archive(tmp, sha)
        with tmp.open("rb") as f:
            os.fsync(f.fileno())
        os.link(tmp, out)  # atomic exclusive publication on the same filesystem
        return read_archive(out, sha)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    for name in ("verify", "restore"):
        p = sub.add_parser(name)
        p.add_argument("archive", type=Path)
        p.add_argument("--sha256", required=True)
        if name == "restore":
            p.add_argument("--destination", type=Path, required=True)
    p = sub.add_parser("pack")
    p.add_argument("--core", type=Path, required=True)
    p.add_argument("--gpu", type=Path, required=True)
    p.add_argument("--archive", type=Path, required=True)
    a = cli.parse_args()
    if a.command == "pack":
        result = pack(a.core, a.gpu, a.archive)
    else:
        result = read_archive(a.archive, a.sha256, getattr(a, "destination", None))
    print(json.dumps(result, sort_keys=True, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()

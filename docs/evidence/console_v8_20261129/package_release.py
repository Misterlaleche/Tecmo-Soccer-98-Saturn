#!/usr/bin/env python3
"""Package and fully verify the frozen v8 MODE disc and companion evidence.

LEEME, the capture index and the running helper are pinned to the supplied
full Git commit. Source code is recovered from that commit, not duplicated
in the evidence archive. Work files are streamed from build_c and the indexed
captures. No raw TAR or extracted verification tree is written. Both final
artifacts and the report are published without replacement only after all
verification passes.

Example (run only after the release sources/index/LEEME are committed):
  python3 -B docs/evidence/console_v8_20261129/package_release.py \
    --repo /path/to/repo --work /tmp/tecmo-console-v8 \
    --source-commit FULL_COMMIT_ID --output-dir /path/to/delivery \
    --report /path/to/package_report.json
"""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import unicodedata
import zipfile


CHUNK = 1024 * 1024
EVIDENCE = "docs/evidence/console_v8_20261129"
INDEX = EVIDENCE + "/runtime/capture_index.json"
LEEME = EVIDENCE + "/LEEME_V8.txt"
HELPER = EVIDENCE + "/package_release.py"
SOURCE_REPOSITORY = "https://github.com/Misterlaleche/Tecmo-Soccer-98-Saturn"
BIN_SHA = "b19bef1cef7dd8ac846a5760d548ab706069908e05d0efd9fb2f58aa17e57e15"
PROHIBITED_INPUT_HASHES = {
    "96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f",
    "01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c",
}
MODE_ROOT = "Tecmo_World_Cup_98_V8"
MODE_NAME = "Tecmo_World_Cup_98_V8_MODE_Consola_20261129.zip"
COMPANION_ROOT = "Tecmo_World_Cup_98_V8_Evidencia_Consola_20261129"
COMPANION_NAME = COMPANION_ROOT + ".tar.xz"
TEXT_SUFFIXES = {".json", ".jsonl", ".txt", ".md", ".csv", ".tsv", ".log"}
EXTRA_SUFFIXES = TEXT_SUFFIXES | {".png", ".mp4"}


def safe_name(value):
    """Reject ambiguous or traversal-capable POSIX archive names."""
    if not isinstance(value, str) or not value or value.startswith("/"):
        raise ValueError("Invalid archive-relative path: " + repr(value))
    if "\\" in value or ":" in value or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("Unsafe archive-relative path: " + repr(value))
    parts = value.split("/")
    if any(p in ("", ".", "..", ".git") or p.endswith((" ", ".")) for p in parts):
        raise ValueError("Unsafe archive-relative path: " + repr(value))
    return value


def prohibited_name(name):
    parts = [p.casefold() for p in name.split("/")]
    return (any(p in {".git", "sdk", "bios", "build_a", "build_b"} for p in parts)
            or parts[-1] in {"epr20819.24", "epr20820.24", "02-mpr-17933-2-.bin",
                             "mpr-17933.bin", "saturn_bios.bin"})


def host_binary(prefix):
    if prefix.startswith(b"\x7fELF"):
        # EM_SH=42 is the target Saturn compiler output, not a host executable.
        if len(prefix) < 20 or prefix[5] not in (1, 2):
            return True
        return int.from_bytes(prefix[18:20], "little" if prefix[5] == 1 else "big") != 42
    return prefix.startswith((b"MZ", b"!<arch>\n", b"\xfe\xed\xfa\xce",
                              b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf",
                              b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"))


def fingerprint(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, stat.S_IMODE(s.st_mode))


def digest_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            h.update(block)
    return h.hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def git_env():
    env = dict(os.environ)
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                 "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(name, None)
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    return env


def git_command(repo, *args):
    return ["git", "--no-pager", "-C", str(repo), *args]


def git_read(repo, *args):
    result = subprocess.run(git_command(repo, *args), env=git_env(), capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError("Git read failed: " + result.stderr.decode("utf-8", "replace"))
    return result.stdout


@contextmanager
def git_blob(repo, oid):
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(git_command(repo, "show", "--no-ext-diff", "--no-textconv", oid),
                                   env=git_env(), stdout=subprocess.PIPE, stderr=errors)
        try:
            yield process.stdout
            process.stdout.close()
            code = process.wait(timeout=60)
            if code:
                errors.seek(0)
                raise RuntimeError("Git blob read failed: " + errors.read().decode("utf-8", "replace"))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()


@dataclass
class Content:
    size: int
    local: Path = None
    stamp: tuple = None
    repo: Path = None
    oid: str = None
    data: bytes = None
    expected_sha256: str = None
    observed_sha256: str = None

    @contextmanager
    def open(self):
        if self.data is not None:
            with io.BytesIO(self.data) as stream:
                yield stream
        elif self.oid:
            with git_blob(self.repo, self.oid) as stream:
                yield stream
        else:
            fd = os.open(self.local, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(fd, "rb") as stream:
                if fingerprint(os.fstat(stream.fileno())) != self.stamp:
                    raise ValueError("Input changed before reading: " + str(self.local))
                yield stream
                if fingerprint(os.fstat(stream.fileno())) != self.stamp:
                    raise ValueError("Input changed during reading: " + str(self.local))
            if self.local.is_symlink() or fingerprint(self.local.lstat()) != self.stamp:
                raise ValueError("Input changed after reading: " + str(self.local))


class AuditedReader:
    def __init__(self, content, stream, name):
        self.content, self.stream, self.name = content, stream, name
        self.count, self.hash, self.first = 0, hashlib.sha256(), True
        self.object_hash = None
        if content.oid:
            self.object_hash = hashlib.new("sha1" if len(content.oid) == 40 else "sha256")
            self.object_hash.update(b"blob " + str(content.size).encode("ascii") + b"\0")

    def read(self, size=-1):
        data = self.stream.read(size)
        if self.first and data:
            self.first = False
            if host_binary(data[:64]):
                raise ValueError("Host binary is not a release input: " + self.name)
        self.count += len(data)
        self.hash.update(data)
        if self.object_hash is not None:
            self.object_hash.update(data)
        return data

    def finish(self):
        if self.count != self.content.size or self.stream.read(1):
            raise ValueError("Input byte count differs: " + self.name)
        value = self.hash.hexdigest()
        if value in PROHIBITED_INPUT_HASHES:
            raise ValueError("Original BIOS/EPR input must not be archived: " + self.name)
        for expected in (self.content.expected_sha256, self.content.observed_sha256):
            if expected is not None and value != expected:
                raise ValueError("Input SHA-256 differs: " + self.name)
        if self.object_hash is not None and self.object_hash.hexdigest() != self.content.oid:
            raise ValueError("Git blob differs from its tree object ID: " + self.name)
        self.content.observed_sha256 = value
        return {"path": self.name, "bytes": self.count, "sha256": value}


@contextmanager
def audited(content, name):
    with content.open() as stream:
        reader = AuditedReader(content, stream, name)
        yield reader
        reader.finish()


def small_bytes(content, name):
    if content.size > 16 * CHUNK:
        raise ValueError("Unexpectedly large release metadata: " + name)
    with audited(content, name) as reader:
        return reader.read()


@dataclass
class Entry:
    path: str
    content: Content
    mode: int = 0o644


class Plan:
    def __init__(self):
        self.entries, self.folded = {}, {}

    def add(self, path, content, mode=0o644):
        path = safe_name(path)
        key = unicodedata.normalize("NFC", path).casefold()
        if path in self.entries or key in self.folded:
            raise ValueError("Archive name collision: " + path)
        self.entries[path] = Entry(path, content, mode)
        self.folded[key] = path

    def ordered(self):
        return [self.entries[name] for name in sorted(self.entries)]


class WorkInputs:
    def __init__(self, root):
        self.root, self.contents, self.excluded = root, {}, {}

    def content(self, relative):
        relative = safe_name(relative)
        if relative in self.contents:
            return self.contents[relative]
        path = self.root
        for component in relative.split("/"):
            path = path / component
            if path.is_symlink():
                raise ValueError("Symbolic work input: " + relative)
        s = path.lstat()
        if not stat.S_ISREG(s.st_mode):
            raise ValueError("Nonregular work input: " + relative)
        value = Content(s.st_size, local=path, stamp=fingerprint(s))
        self.contents[relative] = value
        return value

    def tree(self, relative, plan, skip_roots=(), extras=False):
        relative = safe_name(relative)
        directory = self.root / relative
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Missing or symbolic input directory: " + relative)
        for current, directories, files in os.walk(directory, followlinks=False):
            base = Path(current).relative_to(self.root).as_posix()
            kept = []
            for name in sorted(directories):
                child = safe_name(base + "/" + name)
                if (self.root / child).is_symlink():
                    raise ValueError("Symbolic input directory: " + child)
                if child in skip_roots:
                    if child == "build_c/source_snapshot":
                        self.excluded[child + "/"] = "Source copy recovered from pinned Git commit; source_snapshot.json retained"
                    continue
                if name == "__pycache__":
                    self.excluded[child + "/"] = "Python bytecode cache"
                elif prohibited_name(child):
                    self.excluded[child + "/"] = "BIOS/SDK/original input or previous build"
                else:
                    kept.append(name)
            directories[:] = kept
            if extras and "run.json" in files:
                raise ValueError("Validation capture missing from committed index: " + base)
            for name in sorted(files):
                path = safe_name(base + "/" + name)
                if prohibited_name(path):
                    self.excluded[path] = "BIOS/SDK/original input or previous build"
                    continue
                if extras and Path(name).suffix.lower() not in EXTRA_SUFFIXES:
                    self.excluded[path] = "Not a validation text/PNG/MP4 extra; Python scripts recovered from Git"
                    continue
                content = self.content(path)
                with content.open() as stream:
                    prefix = stream.read(64)
                if host_binary(prefix):
                    self.excluded[path] = "Host binary"
                    continue
                if extras and Path(name).suffix.lower() in TEXT_SUFFIXES:
                    small_bytes(content, path).decode("utf-8")
                plan.add("work/" + path, content)


def source_tree(repo, commit):
    entries = {}
    raw = git_read(repo, "ls-tree", "-r", "-l", "-z", "--full-tree", commit)
    for row in raw.split(b"\0"):
        if not row:
            continue
        metadata, name = row.split(b"\t", 1)
        mode, kind, oid, size = metadata.split()
        name = safe_name(name.decode("utf-8"))
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError("Git source must contain only regular files: " + name)
        # Catalogue the immutable Git tree to read pinned release metadata.
        # Work exclusions must not reject historical committed build_b reports.
        # These sources are not added to the evidence archive. Required blob
        # readers reject host executables and original BIOS/EPR identities.
        entries[name] = Entry("source/" + name,
            Content(int(size), repo=repo, oid=oid.decode("ascii")), int(mode, 8) & 0o777)
    return entries


def manifest(records, metadata, kind):
    return dict(schema=1, kind=kind, **metadata, files=records,
                total_count=len(records), total_bytes=sum(r["bytes"] for r in records),
                archive_member_count=len(records) + 1,
                manifest_scope="Every regular member except MANIFEST.json itself")


def zip_info(name, size, timestamp, mode=0o644):
    date = datetime.fromtimestamp(max(315532800, min(timestamp, 4354819198)), timezone.utc)
    result = zipfile.ZipInfo(name, date.timetuple()[:6])
    result.create_system = 3
    result.external_attr = (stat.S_IFREG | mode) << 16
    result.compress_type = zipfile.ZIP_DEFLATED
    result.file_size = size
    return result


def write_mode(path, entries, metadata, timestamp):
    records = []
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9,
                         allowZip64=True) as archive:
        for entry in entries:
            with audited(entry.content, entry.path) as reader:
                info = zip_info(MODE_ROOT + "/" + entry.path, entry.content.size, timestamp)
                with archive.open(info, "w", force_zip64=entry.content.size >= (1 << 31)) as output:
                    for block in iter(lambda: reader.read(CHUNK), b""):
                        output.write(block)
                records.append(reader.finish())
        sums = "".join(r["sha256"] + "  " + r["path"] + "\n" for r in records).encode("utf-8")
        archive.writestr(zip_info(MODE_ROOT + "/SHA256SUMS", len(sums), timestamp), sums)
        records.append(dict(path="SHA256SUMS", bytes=len(sums), sha256=hashlib.sha256(sums).hexdigest()))
        value = manifest(sorted(records, key=lambda r: r["path"]), metadata, "MODE disc")
        data = json_bytes(value)
        archive.writestr(zip_info(MODE_ROOT + "/MANIFEST.json", len(data), timestamp), data)
    return value, data


def tar_info(name, size, timestamp, mode=0o644):
    result = tarfile.TarInfo(name)
    result.type, result.size, result.mode = tarfile.REGTYPE, size, mode
    result.mtime = timestamp
    result.uid = result.gid = 0
    result.uname = result.gname = ""
    return result


def write_companion(path, entries, metadata, timestamp):
    records = []
    with path.open("wb") as raw:
        with lzma.LZMAFile(raw, "wb", format=lzma.FORMAT_XZ, preset=6) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as archive:
                for entry in entries:
                    with audited(entry.content, entry.path) as reader:
                        archive.addfile(tar_info(COMPANION_ROOT + "/" + entry.path,
                                                entry.content.size, timestamp, entry.mode), reader)
                        records.append(reader.finish())
                value = manifest(records, metadata, "Build and emulator evidence; source recovered from Git")
                data = json_bytes(value)
                archive.addfile(tar_info(COMPANION_ROOT + "/MANIFEST.json", len(data), timestamp), io.BytesIO(data))
    return value, data


def verify_stream(stream, expected, name):
    count, h = 0, hashlib.sha256()
    for block in iter(lambda: stream.read(CHUNK), b""):
        count += len(block)
        h.update(block)
    if count != expected["bytes"] or h.hexdigest() != expected["sha256"]:
        raise ValueError("Archive bytes/hash mismatch: " + name)


def verification_members(value, manifest_data):
    expected = {r["path"]: r for r in value["files"]}
    if len(expected) != value["total_count"]:
        raise ValueError("Duplicate manifest members")
    expected["MANIFEST.json"] = dict(bytes=len(manifest_data), sha256=hashlib.sha256(manifest_data).hexdigest())
    return expected


def verify_zip(path, value, data):
    expected, seen = verification_members(value, data), set()
    with zipfile.ZipFile(path, "r") as archive:
        for item in archive.infolist():
            prefix = MODE_ROOT + "/"
            if not item.filename.startswith(prefix):
                raise ValueError("ZIP member outside expected root")
            name = safe_name(item.filename[len(prefix):])
            if name in seen or name not in expected or item.is_dir() or item.flag_bits & 1:
                raise ValueError("Duplicate/unexpected ZIP member: " + name)
            if not stat.S_ISREG(item.external_attr >> 16) or item.file_size != expected[name]["bytes"]:
                raise ValueError("Nonregular ZIP member or wrong length: " + name)
            with archive.open(item) as stream:
                verify_stream(stream, expected[name], name)  # Also validates ZIP CRC at EOF.
            seen.add(name)
    if seen != set(expected):
        raise ValueError("ZIP has missing members")
    return len(seen)


def verify_xz_eof(path, last_member_end):
    """Check XZ footer/CRC, prohibit concatenated streams and trailing TAR data."""
    decoder, position, padding = lzma.LZMADecompressor(format=lzma.FORMAT_XZ), 0, 0
    with path.open("rb") as raw:
        while not decoder.eof:
            block = raw.read(CHUNK) if decoder.needs_input else b""
            if decoder.needs_input and not block:
                raise ValueError("Truncated XZ stream")
            decoded = decoder.decompress(block, max_length=CHUNK)
            start = max(0, last_member_end - position)
            if start < len(decoded):
                tail = decoded[start:]
                if any(tail):
                    raise ValueError("Nonzero data follows final TAR member")
                padding += len(tail)
            position += len(decoded)
        if decoder.unused_data or raw.read(1):
            raise ValueError("Trailing bytes or concatenated XZ streams")
    if padding < 1024 or position % 512:
        raise ValueError("TAR end-of-archive blocks are absent or incomplete")
    return position


def verify_tar(path, value, data):
    expected, seen, last_end = verification_members(value, data), set(), 0
    with tarfile.open(path, "r|xz") as archive:
        for item in archive:
            prefix = COMPANION_ROOT + "/"
            if not item.name.startswith(prefix):
                raise ValueError("TAR member outside expected root")
            name = safe_name(item.name[len(prefix):])
            if name in seen or name not in expected or not item.isreg() or item.linkname:
                raise ValueError("Nonregular/duplicate/unexpected TAR member: " + name)
            if item.size != expected[name]["bytes"]:
                raise ValueError("TAR member size mismatch: " + name)
            with archive.extractfile(item) as stream:
                verify_stream(stream, expected[name], name)
            seen.add(name)
            last_end = item.offset_data + ((item.size + 511) // 512) * 512
    if seen != set(expected):
        raise ValueError("TAR has missing members")
    return len(seen), verify_xz_eof(path, last_end)


def reserve_temporary(parent, suffix):
    fd, name = tempfile.mkstemp(prefix=".twc-v8-pending-", suffix=suffix, dir=parent)
    os.close(fd)
    return Path(name)


def publish_without_replacement(pairs):
    """Hard links publish verified bytes atomically per file; rollback owns only our inodes."""
    created = []
    try:
        for temporary, final in pairs:
            os.link(temporary, final)  # Fails on every pre-existing file, including symlinks.
            created.append((final, temporary.stat().st_dev, temporary.stat().st_ino))
    except BaseException:
        for final, device, inode in reversed(created):
            if os.path.lexists(final):
                s = final.lstat()
                if (s.st_dev, s.st_ino) == (device, inode):
                    final.unlink()
        raise


def recovery_text(commit, tree):
    return ("TECMO WORLD CUP 98 V8 - RECUPERACION Y VERIFICACION\n\n"
            "Este archivo conserva los resultados de compilacion y las pruebas\n"
            "del emulador. El codigo y los verificadores se recuperan desde Git.\n"
            "source_commit: " + commit + "\n"
            "source_tree: " + tree + "\n"
            "Commit: " + SOURCE_REPOSITORY + "/commit/" + commit + "\n\n"
            "1. Extraer el TAR.XZ. RUTA_ARCHIVO debe apuntar a su carpeta raiz\n"
            "   " + COMPANION_ROOT + ", que contiene MANIFEST.json y work/.\n"
            "2. Recuperar el commit exacto en una carpeta nueva:\n\n"
            "   git clone " + SOURCE_REPOSITORY + ".git RUTA_CLONE\n"
            "   git -C RUTA_CLONE checkout --detach " + commit + "\n\n"
            "3. Verificar con Python 3. NUEVO.json debe ser una ruta nueva:\n\n"
            "   python3 RUTA_CLONE/" + EVIDENCE + "/reverify_archive.py "
            "RUTA_ARCHIVO --repo RUTA_CLONE --output NUEVO.json\n\n"
            "El verificador comprueba el commit y el arbol, las huellas de\n"
            "work/build_c/source_snapshot.json contra el codigo recuperado,\n"
            "el indice work/capture_index.json y la evidencia archivada.\n"
            "Los scripts adicionales de CRT, attract y cierre estan en\n" +
            EVIDENCE + "/runtime/{crt,attract,cycle}/ del mismo commit.\n"
            "No se necesita una BIOS para esta reverificacion de evidencias.\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--work", type=Path, default=Path("/tmp/tecmo-console-v8"))
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    repo, work = args.repo.resolve(strict=True), args.work.resolve(strict=True)
    commit = args.source_commit.lower()
    if not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", commit):
        raise ValueError("--source-commit must be a full immutable Git commit ID")
    if git_read(repo, "rev-parse", "--verify", commit + "^{commit}").decode().strip() != commit:
        raise ValueError("Source ID is not the requested commit")
    tree = git_read(repo, "rev-parse", commit + "^{tree}").decode().strip()
    timestamp = int(git_read(repo, "show", "-s", "--format=%ct", commit).strip())
    source = source_tree(repo, commit)
    for required in (INDEX, LEEME, HELPER, EVIDENCE + "/reverify_archive.py"):
        if required not in source:
            raise ValueError("Required release source is absent from commit: " + required)
    if hashlib.sha256(small_bytes(source[HELPER].content, HELPER)).hexdigest() != digest_file(Path(__file__)):
        raise ValueError("Running packager differs from the source commit")
    index_data = small_bytes(source[INDEX].content, INDEX)
    index = json.loads(index_data)
    captures = index["captures"]
    if not isinstance(captures, list) or not captures:
        raise ValueError("Committed capture index is empty")
    inputs, companion = WorkInputs(work), Plan()
    companion.add("work/capture_index.json", source[INDEX].content)
    recovery = recovery_text(commit, tree)
    companion.add("RECUPERAR.txt", Content(len(recovery), data=recovery))
    inputs.tree("build_c", companion, skip_roots={"build_c/source_snapshot"})
    disc, cue = inputs.content("build_c/game.bin"), inputs.content("build_c/game.cue")
    disc.expected_sha256 = BIN_SHA
    cue_data = small_bytes(cue, "build_c/game.cue")
    references = re.findall(r'^\s*FILE\s+"([^"]+)"\s+BINARY\s*$', cue_data.decode("utf-8"), re.M | re.I)
    if references != ["game.bin"]:
        raise ValueError("MODE CUE must reference exactly the frozen game.bin")
    capture_paths, verified_count = [], 0
    for item in captures:
        name = safe_name(item["path"])
        if prohibited_name(name) or name in {"build_c", "schedules"}:
            raise ValueError("Forbidden capture path: " + name)
        if any(name == p or name.startswith(p + "/") or p.startswith(name + "/") for p in capture_paths):
            raise ValueError("Overlapping capture roots: " + name)
        if not isinstance(item["included_in_verified_results"], bool):
            raise ValueError("Capture verification flag must be boolean: " + name)
        verified_count += item["included_in_verified_results"]
        relative, expected = item.get("state_relative_path"), item.get("state_sha256")
        if relative is None or expected is None:
            if relative is not None or expected is not None or item["included_in_verified_results"]:
                raise ValueError("Verified capture requires an identified state: " + name)
        else:
            safe_name(relative)
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                raise ValueError("Invalid state SHA-256: " + name)
            inputs.content(name + "/" + relative).expected_sha256 = expected
        receipt = json.loads(small_bytes(inputs.content(name + "/run.json"), name + "/run.json"))
        binary_images = [r for r in receipt.get("input_images_before_run", []) if r.get("cue_type") == "BINARY"]
        if len(binary_images) != 1 or binary_images[0].get("sha256") != BIN_SHA:
            raise ValueError("Capture does not belong to frozen C: " + name)
        inputs.tree(name, companion)
        capture_paths.append(name)
    schedules = work / "schedules"
    if schedules.is_symlink() or not schedules.is_dir():
        raise ValueError("Missing or symbolic schedules directory")
    for path in sorted(schedules.glob("*.txt")):
        relative = path.relative_to(work).as_posix()
        companion.add("work/" + relative, inputs.content(relative))
    for folder in ("crt_validation", "attract_validation", "cycle_validation"):
        inputs.tree(folder, companion, skip_roots=set(capture_paths), extras=True)
    metadata = dict(source_commit=commit, source_tree=tree, source_commit_timestamp=timestamp,
                    source_repository=SOURCE_REPOSITORY, source_commit_url=SOURCE_REPOSITORY + "/commit/" + commit,
                    source_recovery="Pinned Git commit; repository and build_c/source_snapshot source copies are not archived",
                    build_bin_sha256=BIN_SHA, capture_index_sha256=hashlib.sha256(index_data).hexdigest(),
                    captures_total=len(captures), captures_in_verified_results=verified_count,
                    captures_excluded_from_verified_results=len(captures) - verified_count,
                    excluded_inputs=[dict(path=p, reason=reason) for p, reason in sorted(inputs.excluded.items())])
    output = args.output_dir.absolute()
    report_path = args.report.absolute()
    output.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    finals = [output / MODE_NAME, output / COMPANION_NAME, report_path]
    if len({str(p.parent.resolve() / p.name) for p in finals}) != len(finals):
        raise ValueError("Output and report names collide")
    if any(os.path.lexists(p) for p in finals):
        raise ValueError("Refusing to replace an existing release artifact or report")
    temporaries = []
    try:
        zip_path = reserve_temporary(output, ".zip")
        temporaries.append(zip_path)
        mode_entries = [Entry("LEEME.txt", source[LEEME].content), Entry("game.bin", disc), Entry("game.cue", cue)]
        zip_manifest, zip_data = write_mode(zip_path, mode_entries, metadata, timestamp)
        zip_count = verify_zip(zip_path, zip_manifest, zip_data)
        tar_path = reserve_temporary(output, ".tar.xz")
        temporaries.append(tar_path)
        tar_manifest, tar_data = write_companion(tar_path, companion.ordered(), metadata, timestamp)
        tar_count, tar_raw_bytes = verify_tar(tar_path, tar_manifest, tar_data)
        artifacts = []
        for temporary, final, value, data, count in (
                (zip_path, finals[0], zip_manifest, zip_data, zip_count),
                (tar_path, finals[1], tar_manifest, tar_data, tar_count)):
            artifacts.append(dict(name=final.name, path=str(final), bytes=temporary.stat().st_size,
                                  sha256=digest_file(temporary), member_files=count,
                                  manifest_files=value["total_count"], manifest_payload_bytes=value["total_bytes"],
                                  manifest_sha256=hashlib.sha256(data).hexdigest(), all_member_bytes_and_hashes_verified=True))
        artifacts[1].update(xz_eof_verified=True, tar_uncompressed_bytes=tar_raw_bytes)
        result = dict(schema=1, passed=True, **metadata, artifacts=artifacts,
                      publication="Exclusive hard links of fully verified temporary files; existing paths are rejected",
                      verification_scope="All ZIP/TAR member sizes and SHA-256, ZIP CRC, strict single-stream XZ EOF and zero TAR padding; no emulator execution",
                      compression=dict(zip="DEFLATE", tar="XZ preset6"))
        report_temp = reserve_temporary(report_path.parent, ".json")
        temporaries.append(report_temp)
        report_temp.write_bytes(json_bytes(result))
        publish_without_replacement([(zip_path, finals[0]), (tar_path, finals[1]), (report_temp, report_path)])
        print(json.dumps(dict(passed=True, source_commit=commit, source_tree=tree,
                              report=str(report_path), artifacts=artifacts), indent=2))
    finally:
        for path in temporaries:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError,
            tarfile.TarError, zipfile.BadZipFile, lzma.LZMAError) as error:
        print("Release packaging failed: " + str(error), file=sys.stderr)
        raise SystemExit(1)

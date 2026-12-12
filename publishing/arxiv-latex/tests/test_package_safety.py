import gzip
import importlib
import json
import os
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
source_builder = importlib.import_module("build_arxiv_source_package")
upload_builder = importlib.import_module("build_arxiv_upload_ready")


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    paper = root / "paper"
    (paper / "figures").mkdir(parents=True)
    (paper / "paper.tex").write_text("authored manuscript\n")
    source = root / ".tmp" / "arxiv-source-package"
    source.mkdir(parents=True)
    (source / "previous.txt").write_text("previous successful package\n")
    dist = root / "dist" / "arxiv"
    for module in (source_builder, upload_builder):
        for name, value in {
            "ROOT": root, "PAPER_DIR": paper, "PAPER_TEX": paper / "paper.tex",
            "ARXIV_SOURCE_DIR": source, "ARXIV_DIST_DIR": dist,
        }.items():
            monkeypatch.setattr(module, name, value, raising=False)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "123456789")
    monkeypatch.setattr(upload_builder, "git_state", lambda: {"available": False})
    return root, paper, source, dist


@pytest.mark.parametrize("case", [
    "main", "figure", "figures-directory", "nested-directory", "dangling",
    "paper-directory", "source-output", "output-ancestor", "external-main",
    "output-overlaps-paper", "missing-main", "special-file",
])
def test_rejects_unsafe_sources_before_replacing_previous_output(project, tmp_path, monkeypatch, case):
    root, paper, output, _ = project
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.tex").write_text("external private content\n")
    (outside / "private.pdf").write_bytes(b"external PDF content")
    sentinel = outside / "sentinel"
    sentinel.write_text("keep external data")
    previous = output / "previous.txt"
    if case == "main":
        (paper / "paper.tex").unlink()
        (paper / "paper.tex").symlink_to(outside / "secret.tex")
    elif case == "figure":
        (paper / "figures" / "figure.pdf").symlink_to(outside / "private.pdf")
    elif case == "figures-directory":
        (paper / "figures").rmdir()
        (paper / "figures").symlink_to(outside, target_is_directory=True)
    elif case == "nested-directory":
        (paper / "figures" / "nested").symlink_to(outside, target_is_directory=True)
    elif case == "dangling":
        (paper / "figures" / "broken.pdf").symlink_to(outside / "missing.pdf")
    elif case == "paper-directory":
        real_paper = root / "actual-paper"
        paper.rename(real_paper)
        paper.symlink_to(real_paper, target_is_directory=True)
    elif case == "source-output":
        monkeypatch.setattr(source_builder, "ARXIV_SOURCE_DIR", root / "linked-output")
        (root / "linked-output").symlink_to(outside, target_is_directory=True)
    elif case == "output-ancestor":
        (root / "linked-parent").symlink_to(outside, target_is_directory=True)
        monkeypatch.setattr(source_builder, "ARXIV_SOURCE_DIR", root / "linked-parent" / "package")
    elif case == "external-main":
        monkeypatch.setattr(source_builder, "PAPER_TEX", outside / "secret.tex")
    elif case == "output-overlaps-paper":
        monkeypatch.setattr(source_builder, "ARXIV_SOURCE_DIR", paper)
    elif case == "missing-main":
        (paper / "paper.tex").unlink()
    else:
        if not hasattr(os, "mkfifo"):
            pytest.skip("FIFO creation is unavailable on this platform")
        os.mkfifo(paper / "figures" / "pipe.pdf")
    with pytest.raises(ValueError):
        source_builder.build_source_package()
    assert previous.read_text() == "previous successful package\n"
    assert sentinel.read_text() == "keep external data"
    assert (outside / "secret.tex").read_text() == "external private content\n"


def test_regular_sources_keep_relative_names_and_manifest(project):
    _, paper, output, _ = project
    (paper / "figures" / "nested").mkdir()
    (paper / "figures" / "nested" / "plot.pdf").write_bytes(b"%PDF-authored")
    (paper / "figures" / "notes.txt").write_text("excluded auxiliary note")
    manifest = source_builder.build_source_package()
    assert manifest["kept_files"] == ["figures/nested/plot.pdf", "paper.tex"]
    assert manifest["kept_count"] == 2
    assert (output / "figures/nested/plot.pdf").read_bytes() == b"%PDF-authored"
    assert not (output / "previous.txt").exists()
    assert not (output / "figures/notes.txt").exists()
    assert json.loads((output / "source-package-manifest.json").read_text()) == manifest


@pytest.mark.parametrize("case", ["source-link", "leaf-link", "output-link", "output-parent", "output-overlap"])
def test_upload_rejects_links_and_source_output_overlap(project, tmp_path, monkeypatch, case):
    root, _, source, dist = project
    outside = tmp_path / "private"
    outside.mkdir()
    (outside / "private.tex").write_text("private content")
    if case == "source-link":
        alias = root / "source-alias"
        alias.symlink_to(outside, target_is_directory=True)
        monkeypatch.setattr(upload_builder, "ARXIV_SOURCE_DIR", alias)
    elif case == "leaf-link":
        (source / "private.tex").symlink_to(outside / "private.tex")
    elif case == "output-link":
        dist.parent.mkdir()
        dist.symlink_to(outside, target_is_directory=True)
    elif case == "output-parent":
        dist.parent.symlink_to(outside, target_is_directory=True)
    else:
        monkeypatch.setattr(upload_builder, "ARXIV_DIST_DIR", source / "nested-dist")
    with pytest.raises(ValueError):
        upload_builder.build_upload_ready()
    assert (outside / "private.tex").read_text() == "private content"
    assert sorted(path.name for path in outside.iterdir()) == ["private.tex"]


def test_upload_bytes_ignore_filesystem_metadata_order_and_wall_clock(project, monkeypatch):
    _, paper, source, dist = project
    (source / "previous.txt").unlink()
    (source / "z.tex").write_bytes(b"z manuscript\n")
    (source / "a.tex").write_bytes(b"a manuscript\n")
    (source / ("long-" + "x" * 110 + ".bib")).write_bytes(b"bibliography\n")
    audit = paper / "arxiv-source-privacy-audit.json"
    audit.write_text('{"status":"pass"}')
    original_gettarinfo = tarfile.TarFile.gettarinfo
    ownership = [123, 456, "first-owner", "first-group"]
    def changed_owner(self, *args, **kwargs):
        info = original_gettarinfo(self, *args, **kwargs)
        info.uid, info.gid, info.uname, info.gname = ownership
        return info
    monkeypatch.setattr(tarfile.TarFile, "gettarinfo", changed_owner)
    observed_time = [datetime(2020, 1, 1, tzinfo=timezone.utc)]
    class ObservedClock:
        @staticmethod
        def now(_timezone):
            return observed_time[0]
    monkeypatch.setattr(upload_builder, "datetime", ObservedClock)
    first = upload_builder.build_upload_ready(require_privacy_audit=True)
    archive = dist / f"{upload_builder.ARCHIVE_BASENAME}.tar.gz"
    first_bytes = archive.read_bytes()
    first_sum = (dist / "SHA256SUMS").read_bytes()
    authored = {p.name: p.read_bytes() for p in source.iterdir()}
    for path in source.iterdir():
        path.unlink()
    ownership[:] = [987, 654, "second-owner", "second-group"]
    observed_time[0] = datetime(2030, 1, 1, tzinfo=timezone.utc)
    for name, data in reversed(list(authored.items())):
        path = source / name
        path.write_bytes(data)
        path.chmod(0o600)
        os.utime(path, (1700000000, 1700000000))
    monkeypatch.setattr(upload_builder, "git_state", lambda: {"available": True, "head": "changed"})
    second = upload_builder.build_upload_ready(require_privacy_audit=True)
    assert archive.read_bytes() == first_bytes
    assert (dist / "SHA256SUMS").read_bytes() == first_sum
    assert first["archive_sha256"] == second["archive_sha256"]
    assert first["git"] != second["git"]
    assert first["generated_at_utc"] != second["generated_at_utc"]
    assert first_bytes[3] & 8 == 0  # gzip FNAME must not embed a temporary filename.
    assert int.from_bytes(first_bytes[4:8], "little") == 123456789
    with tarfile.open(archive) as result:
        members = result.getmembers()
        assert [m.name for m in members] == sorted(authored)
        for member in members:
            assert (member.uid, member.gid, member.uname, member.gname) == (0, 0, "", "")
            assert member.mode == 0o644
            assert member.mtime == 123456789
            assert not ({"atime", "ctime", "mtime"} & member.pax_headers.keys())
            assert result.extractfile(member).read() == authored[member.name]
    assert gzip.decompress(first_bytes)


@pytest.mark.parametrize("epoch", ["-1", "not-a-time", "4294967296"])
def test_invalid_epoch_is_rejected_before_output(project, monkeypatch, epoch):
    _, _, _, dist = project
    monkeypatch.setenv("SOURCE_DATE_EPOCH", epoch)
    with pytest.raises(ValueError):
        upload_builder.build_upload_ready()
    assert not dist.exists()

def test_source_mutation_during_copy_preserves_previous_package(project, monkeypatch):
    _, paper, output, _ = project
    original = source_builder.shutil.copyfileobj
    def mutate_after_copy(reader, writer):
        original(reader, writer)
        (paper / "paper.tex").write_text("changed while packaging\n")
    monkeypatch.setattr(source_builder.shutil, "copyfileobj", mutate_after_copy)
    with pytest.raises(ValueError, match="changed while reading"):
        source_builder.build_source_package()
    assert (output / "previous.txt").read_text() == "previous successful package\n"


def test_source_mutation_during_archive_preserves_previous_archive(project, monkeypatch):
    _, _, source, dist = project
    upload_builder.build_upload_ready()
    archive = dist / f"{upload_builder.ARCHIVE_BASENAME}.tar.gz"
    previous = archive.read_bytes()
    previous_sum = (dist / "SHA256SUMS").read_bytes()
    original = tarfile.TarFile.addfile
    def mutate_after_archive(self, info, reader=None):
        original(self, info, reader)
        (source / "previous.txt").write_text("changed while archiving\n")
    monkeypatch.setattr(tarfile.TarFile, "addfile", mutate_after_archive)
    with pytest.raises(ValueError, match="changed while reading"):
        upload_builder.build_upload_ready()
    assert archive.read_bytes() == previous
    assert (dist / "SHA256SUMS").read_bytes() == previous_sum
    assert not list(dist.glob(".arxiv-upload-*"))


def test_hardlinked_input_is_rejected(project, tmp_path):
    _, paper, output, _ = project
    external = tmp_path / "external.tex"
    external.write_text("external source")
    os.link(external, paper / "figures" / "linked.tex")
    with pytest.raises(ValueError, match="unaliased regular file"):
        source_builder.build_source_package()
    assert (output / "previous.txt").exists()

@pytest.mark.parametrize("replacement", ["fifo", "hardlink"])
def test_replacement_between_validation_and_stat_is_not_read(project, tmp_path, monkeypatch, replacement):
    _, paper, _, _ = project
    paths = importlib.import_module("package_paths")
    original = paths.regular_file
    external = tmp_path / "outside.tex"
    external.write_text("outside content")
    target = paper / "paper.tex"
    def replace_after_validation(path, root):
        checked = original(path, root)
        checked.unlink()
        if replacement == "fifo":
            if not hasattr(os, "mkfifo"):
                pytest.skip("FIFO creation is unavailable on this platform")
            os.mkfifo(checked)
        else:
            os.link(external, checked)
        return checked
    monkeypatch.setattr(paths, "regular_file", replace_after_validation)
    with pytest.raises(ValueError, match="changed type before opening"):
        with paths.read_regular(target, paper):
            pytest.fail("An unsafe replacement reached the reader")




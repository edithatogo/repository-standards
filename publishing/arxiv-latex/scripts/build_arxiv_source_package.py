import json
import shutil
import tempfile
from pathlib import Path

from config import ARXIV_SOURCE_DIR, PAPER_DIR, PAPER_TEX, ROOT
from package_paths import confined_path, directory, output_directory, read_regular, regular_file, regular_files


KEEP_SUFFIXES = {".tex", ".bib", ".bbl", ".cls", ".sty", ".pdf", ".png", ".jpg", ".jpeg"}


def build_source_package() -> dict:
    paper = directory(PAPER_DIR, ROOT)
    inputs = [(regular_file(PAPER_TEX, paper), Path("paper.tex"))]
    figures_dir = confined_path(paper / "figures", paper)
    if figures_dir.exists():
        inputs.extend(
            (source, source.relative_to(paper))
            for source in regular_files(figures_dir, paper)
            if source.suffix.lower() in KEEP_SUFFIXES
        )
    output = output_directory(ARXIV_SOURCE_DIR, ROOT, (paper,))
    kept = sorted(relative.as_posix() for _, relative in inputs)
    manifest = {
        "schema": "arxiv-template.source-package.v1",
        "package_dir": ".",
        "kept_count": len(kept),
        "kept_files": kept,
    }
    # Preflight every input and output before replacing a previous successful package.
    output.parent.mkdir(parents=True, exist_ok=True)
    confined_path(output.parent, ROOT)
    with tempfile.TemporaryDirectory(prefix=".arxiv-source-", dir=output.parent) as temporary:
        staged = Path(temporary)
        for source, relative in inputs:
            target = staged / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with read_regular(source, paper) as (original, _), target.open("xb") as copied:
                shutil.copyfileobj(original, copied)
        (staged / "source-package-manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8",
        )
        output_directory(output, ROOT, (paper,))
        if output.exists():
            shutil.rmtree(output)
        staged.replace(output)
    print(f"Built arXiv source package in {output}: kept {len(kept)} files.")
    return manifest


if __name__ == "__main__":
    build_source_package()

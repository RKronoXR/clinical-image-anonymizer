#!/usr/bin/env python3
r"""Build the Windows GUI, CLI, REST API, and installer with one command.

Recommended location inside the repository:
    scripts/build_windows_release.py

Recommended command from any PowerShell directory:
    .\.venv\Scripts\python.exe .\scripts\build_windows_release.py

The script:
1. validates the packaging files and build tools;
2. runs the automated tests unless --skip-tests is used;
3. removes previous build/ and dist/ artifacts unless --no-clean is used;
4. builds the GUI, CLI, and REST API with PyInstaller;
5. performs quick CLI/API smoke checks;
6. compiles the Windows installer with Inno Setup;
7. writes dist/build_manifest.json;
8. prints every generated path and opens dist/ in File Explorer.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence


class BuildFailure(RuntimeError):
    """Raised when a release build cannot continue safely."""


@dataclass(frozen=True)
class BuildTarget:
    """Describe one PyInstaller target and its expected executable."""

    label: str
    spec_path: Path
    executable_path: Path
    smoke_arguments: tuple[str, ...] | None = None


@dataclass(frozen=True)
class InstallerSettings:
    """Resolved settings read from the Inno Setup script."""

    version: str
    output_directory: Path
    output_base_filename: str

    @property
    def installer_path(self) -> Path:
        return self.output_directory / f"{self.output_base_filename}.exe"


def locate_project_root() -> Path:
    """Locate the repository without depending on the current working directory."""
    starts = [Path.cwd().resolve(), Path(__file__).resolve().parent]
    checked: set[Path] = set()

    for start in starts:
        for candidate in (start, *start.parents):
            if candidate in checked:
                continue
            checked.add(candidate)

            markers = (
                candidate / "pyproject.toml",
                candidate / "clinical_image_anonymizer.spec",
                candidate / "installer" / "clinical_image_anonymizer.iss",
            )
            if all(marker.exists() for marker in markers):
                return candidate

    raise BuildFailure(
        "No se encontró la raíz del proyecto. Guarda este archivo dentro del "
        "repositorio, preferiblemente como scripts\\build_windows_release.py."
    )


def build_targets(project_root: Path) -> tuple[BuildTarget, ...]:
    """Return the three release targets."""
    dist_dir = project_root / "dist"
    return (
        BuildTarget(
            label="GUI",
            spec_path=project_root / "clinical_image_anonymizer.spec",
            executable_path=(
                dist_dir
                / "Clinical Image Anonymizer"
                / "Clinical Image Anonymizer.exe"
            ),
        ),
        BuildTarget(
            label="CLI",
            spec_path=project_root / "clinical_image_anonymizer_cli.spec",
            executable_path=dist_dir / "clinical-image-anonymizer.exe",
            smoke_arguments=("--version",),
        ),
        BuildTarget(
            label="REST API",
            spec_path=project_root / "clinical_image_anonymizer_api.spec",
            executable_path=dist_dir / "clinical-image-anonymizer-api.exe",
            smoke_arguments=("--help",),
        ),
    )


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Genera la GUI, CLI, REST API y el instalador Windows del "
            "Clinical Image Anonymizer."
        )
    )
    parser.add_argument(
        "--skip-tests",
        action="store_true",
        help="No ejecutar pytest antes de compilar.",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="No eliminar previamente las carpetas build y dist.",
    )
    parser.add_argument(
        "--executables-only",
        action="store_true",
        help="Generar los ejecutables, pero no compilar el instalador.",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="No abrir la carpeta dist en el Explorador al finalizar.",
    )
    parser.add_argument(
        "--iscc",
        type=Path,
        default=None,
        help="Ruta explícita a ISCC.exe de Inno Setup 6.",
    )
    return parser.parse_args()


def command_text(command: Sequence[str | os.PathLike[str]]) -> str:
    """Return a Windows-friendly representation of a command."""
    return subprocess.list2cmdline([os.fspath(part) for part in command])


def run_command(
    command: Sequence[str | os.PathLike[str]],
    *,
    cwd: Path,
    description: str,
) -> None:
    """Run one command and fail immediately when its exit code is non-zero."""
    normalized = [os.fspath(part) for part in command]
    print(f"\n[{description}]")
    print(f"> {command_text(normalized)}")

    completed = subprocess.run(normalized, cwd=cwd, check=False)
    if completed.returncode != 0:
        raise BuildFailure(
            f"{description} falló con código de salida {completed.returncode}."
        )


def capture_command(
    command: Sequence[str | os.PathLike[str]],
    *,
    cwd: Path,
) -> str | None:
    """Capture a command result without making Git metadata mandatory."""
    normalized = [os.fspath(part) for part in command]
    try:
        completed = subprocess.run(
            normalized,
            cwd=cwd,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
        )
    except OSError:
        return None

    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def ensure_supported_environment() -> None:
    """Ensure this build creates genuine Windows artifacts."""
    if os.name != "nt":
        raise BuildFailure(
            "Este script debe ejecutarse en Windows para generar archivos .exe "
            "y el instalador de Windows."
        )

    if sys.version_info[:2] != (3, 12):
        raise BuildFailure(
            "El proyecto requiere Python 3.12. "
            f"Intérprete actual: {sys.version.split()[0]} ({sys.executable})."
        )


def validate_required_files(
    project_root: Path,
    targets: Sequence[BuildTarget],
    installer_script: Path,
) -> None:
    """Validate all source files needed by the existing spec files."""
    required_files = [
        *(target.spec_path for target in targets),
        installer_script,
        project_root / "version_info.txt",
        project_root / "assets" / "icons" / "clinical_image_anonymizer.ico",
        project_root / "src" / "webapp" / "app.py",
        project_root / "src" / "cli" / "main.py",
        project_root / "scripts" / "run_api.py",
    ]
    missing = [path for path in required_files if not path.is_file()]

    if missing:
        formatted = "\n".join(f"  - {path}" for path in missing)
        raise BuildFailure(
            "Faltan archivos requeridos para generar GUI, CLI y REST API:\n"
            f"{formatted}"
        )

    installer_text = installer_script.read_text(encoding="utf-8-sig")
    installer_references = (
        "Clinical Image Anonymizer",
        "clinical-image-anonymizer.exe",
        "clinical-image-anonymizer-api.exe",
    )
    missing_references = [
        reference
        for reference in installer_references
        if reference not in installer_text
    ]
    if missing_references:
        formatted = "\n".join(f"  - {item}" for item in missing_references)
        raise BuildFailure(
            "El archivo Inno Setup actual no incluye todos los componentes:\n"
            f"{formatted}\n"
            "Usa la versión local más reciente del instalador antes de compilar."
        )


def ensure_python_module(module_name: str, installation_hint: str) -> None:
    """Fail with a copy-pasteable installation hint when a module is absent."""
    if importlib.util.find_spec(module_name) is None:
        raise BuildFailure(
            f"No se encontró el módulo Python '{module_name}'.\n"
            f"Ejecuta una vez:\n  {installation_hint}"
        )


def expand_inno_macros(value: str, defines: dict[str, str]) -> str:
    """Resolve simple {#Name} values used by the Inno preprocessor."""
    expanded = value
    for name, replacement in defines.items():
        expanded = expanded.replace(f"{{#{name}}}", replacement)
    return expanded


def read_installer_settings(installer_script: Path) -> InstallerSettings:
    """Read version and output location directly from the current .iss file."""
    text = installer_script.read_text(encoding="utf-8-sig")

    defines = {
        name: value
        for name, value in re.findall(
            r'(?mi)^\s*#define\s+([A-Za-z_]\w*)\s+"([^"]*)"\s*$',
            text,
        )
    }

    output_dir_match = re.search(
        r"(?mi)^\s*OutputDir\s*=\s*(.+?)\s*$",
        text,
    )
    output_name_match = re.search(
        r"(?mi)^\s*OutputBaseFilename\s*=\s*(.+?)\s*$",
        text,
    )

    if output_dir_match is None or output_name_match is None:
        raise BuildFailure(
            "No se pudieron leer OutputDir y OutputBaseFilename del archivo "
            f"{installer_script}."
        )

    version = defines.get("AppVersion", "unknown")
    output_dir_value = expand_inno_macros(
        output_dir_match.group(1).strip().strip('"'),
        defines,
    )
    output_name = expand_inno_macros(
        output_name_match.group(1).strip().strip('"'),
        defines,
    )

    normalized_output_dir = output_dir_value.replace("\\", os.sep)
    output_directory = (
        installer_script.parent / normalized_output_dir
    ).resolve()

    return InstallerSettings(
        version=version,
        output_directory=output_directory,
        output_base_filename=output_name,
    )


def find_iscc(explicit_path: Path | None) -> Path:
    """Find the Inno Setup 6 compiler in explicit, PATH, or standard locations."""
    candidates: list[Path] = []

    if explicit_path is not None:
        candidates.append(explicit_path.expanduser())

    environment_path = os.environ.get("ISCC_PATH")
    if environment_path:
        candidates.append(Path(environment_path).expanduser())

    discovered = shutil.which("ISCC.exe") or shutil.which("ISCC")
    if discovered:
        candidates.append(Path(discovered))

    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        base = os.environ.get(variable)
        if base:
            candidates.append(Path(base) / "Inno Setup 6" / "ISCC.exe")

    candidates.extend(
        (
            Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
            Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
        )
    )

    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if resolved.is_file():
            return resolved

    raise BuildFailure(
        "No se encontró ISCC.exe de Inno Setup 6.\n"
        "Instala Inno Setup 6 o ejecuta el script con:\n"
        '  python scripts\\build_windows_release.py '
        '--iscc "C:\\ruta\\a\\ISCC.exe"'
    )


def remove_directory(path: Path) -> None:
    """Remove a generated directory, including read-only Windows files."""
    if not path.exists():
        return

    def handle_remove_error(
        function: object,
        failing_path: str,
        _exception_info: object,
    ) -> None:
        os.chmod(failing_path, stat.S_IWRITE)
        function(failing_path)  # type: ignore[operator]

    shutil.rmtree(path, onerror=handle_remove_error)


def verify_file(path: Path, label: str) -> None:
    """Verify that a generated file exists and is non-empty."""
    if not path.is_file():
        raise BuildFailure(f"No se generó {label}: {path}")
    if path.stat().st_size <= 0:
        raise BuildFailure(f"El archivo generado está vacío ({label}): {path}")


def sha256_file(path: Path) -> str:
    """Return a SHA-256 checksum for one release artifact."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_or_absolute(path: Path, project_root: Path) -> str:
    """Return a readable repository-relative path when possible."""
    try:
        return str(path.relative_to(project_root))
    except ValueError:
        return str(path)


def collect_git_metadata(project_root: Path) -> dict[str, object]:
    """Collect non-fatal Git provenance for the build manifest."""
    branch = capture_command(
        ["git", "branch", "--show-current"],
        cwd=project_root,
    )
    commit = capture_command(
        ["git", "rev-parse", "HEAD"],
        cwd=project_root,
    )
    status = capture_command(
        ["git", "status", "--porcelain"],
        cwd=project_root,
    )

    return {
        "branch": branch,
        "commit": commit,
        "working_tree_clean": status == "" if status is not None else None,
    }


def write_manifest(
    *,
    project_root: Path,
    version: str,
    artifacts: Sequence[tuple[str, Path]],
    git_metadata: dict[str, object],
    tests_skipped: bool,
    clean_build: bool,
) -> Path:
    """Write a reproducible summary of the generated release artifacts."""
    dist_dir = project_root / "dist"
    manifest_path = dist_dir / "build_manifest.json"

    manifest_artifacts = []
    for label, path in artifacts:
        manifest_artifacts.append(
            {
                "label": label,
                "path": relative_or_absolute(path, project_root),
                "absolute_path": str(path),
                "size_bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
        )

    manifest = {
        "project": "Clinical Image Anonymizer",
        "installer_version": version,
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "tests_skipped": tests_skipped,
        "clean_build": clean_build,
        "git": git_metadata,
        "artifacts": manifest_artifacts,
    }

    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest_path


def print_header(
    *,
    project_root: Path,
    installer_settings: InstallerSettings,
    git_metadata: dict[str, object],
) -> None:
    """Print the build context before modifying generated folders."""
    print("=" * 72)
    print("Clinical Image Anonymizer - Windows release build")
    print("=" * 72)
    print(f"Proyecto       : {project_root}")
    print(f"Python         : {sys.executable}")
    print(f"Versión        : {installer_settings.version}")
    print(f"Rama Git       : {git_metadata.get('branch') or 'no disponible'}")
    print(f"Commit Git     : {git_metadata.get('commit') or 'no disponible'}")

    clean = git_metadata.get("working_tree_clean")
    if clean is True:
        print("Estado Git     : limpio")
    elif clean is False:
        print("Estado Git     : contiene cambios locales")
    else:
        print("Estado Git     : no disponible")


def print_summary(
    *,
    project_root: Path,
    targets: Sequence[BuildTarget],
    installer_path: Path | None,
    manifest_path: Path,
) -> None:
    """Print all locations the user needs after a successful build."""
    dist_dir = project_root / "dist"

    print("\n" + "=" * 72)
    print("COMPILACIÓN COMPLETADA")
    print("=" * 72)
    print(f"Carpeta general : {dist_dir}")
    print(f"GUI              : {targets[0].executable_path}")
    print(
        "Dependencias GUI: "
        f"{targets[0].executable_path.parent / '_internal'}"
    )
    print(f"CLI              : {targets[1].executable_path}")
    print(f"REST API         : {targets[2].executable_path}")
    if installer_path is not None:
        print(f"INSTALADOR       : {installer_path}")
    else:
        print("INSTALADOR       : omitido por --executables-only")
    print(f"Manifiesto       : {manifest_path}")
    print("\nPara distribuir a usuarios normales, entrega únicamente el instalador.")
    print(
        "No copies solamente el ejecutable de la GUI, porque necesita su "
        "carpeta _internal."
    )


def main() -> int:
    args = parse_arguments()

    try:
        project_root = locate_project_root()
        ensure_supported_environment()

        targets = build_targets(project_root)
        installer_script = (
            project_root / "installer" / "clinical_image_anonymizer.iss"
        )
        validate_required_files(project_root, targets, installer_script)

        pyinstaller_hint = (
            f'"{sys.executable}" -m pip install -r '
            f'"{project_root / "requirements-dev.txt"}"'
        )
        ensure_python_module("PyInstaller", pyinstaller_hint)

        if not args.skip_tests:
            pytest_hint = (
                f'"{sys.executable}" -m pip install -r '
                f'"{project_root / "requirements.txt"}"'
            )
            ensure_python_module("pytest", pytest_hint)

        installer_settings = read_installer_settings(installer_script)
        iscc_path = None
        if not args.executables_only:
            iscc_path = find_iscc(args.iscc)

        git_metadata = collect_git_metadata(project_root)
        print_header(
            project_root=project_root,
            installer_settings=installer_settings,
            git_metadata=git_metadata,
        )

        if not args.skip_tests:
            run_command(
                [sys.executable, "-m", "pytest", "-q"],
                cwd=project_root,
                description="1/6 Pruebas automatizadas",
            )
        else:
            print("\n[1/6 Pruebas automatizadas]")
            print("Omitidas por --skip-tests.")

        if not args.no_clean:
            print("\n[2/6 Limpieza de compilaciones anteriores]")
            remove_directory(project_root / "build")
            remove_directory(project_root / "dist")
            print("Se eliminaron build/ y dist/.")
        else:
            print("\n[2/6 Limpieza de compilaciones anteriores]")
            print("Omitida por --no-clean.")

        for index, target in enumerate(targets, start=3):
            run_command(
                [
                    sys.executable,
                    "-m",
                    "PyInstaller",
                    "--noconfirm",
                    "--clean",
                    target.spec_path,
                ],
                cwd=project_root,
                description=f"{index}/6 Compilación {target.label}",
            )
            verify_file(target.executable_path, f"el ejecutable {target.label}")

        print("\n[6/6 Verificaciones rápidas e instalador]")
        for target in targets:
            if target.smoke_arguments is None:
                continue
            run_command(
                [target.executable_path, *target.smoke_arguments],
                cwd=project_root,
                description=f"Verificación {target.label}",
            )

        generated_artifacts: list[tuple[str, Path]] = [
            (f"{target.label} executable", target.executable_path)
            for target in targets
        ]

        installer_path: Path | None = None
        if not args.executables_only:
            assert iscc_path is not None
            run_command(
                [iscc_path, installer_script],
                cwd=project_root,
                description="Compilación del instalador Inno Setup",
            )
            installer_path = installer_settings.installer_path
            verify_file(installer_path, "el instalador")
            generated_artifacts.append(("Windows installer", installer_path))

        manifest_path = write_manifest(
            project_root=project_root,
            version=installer_settings.version,
            artifacts=generated_artifacts,
            git_metadata=git_metadata,
            tests_skipped=args.skip_tests,
            clean_build=not args.no_clean,
        )

        print_summary(
            project_root=project_root,
            targets=targets,
            installer_path=installer_path,
            manifest_path=manifest_path,
        )

        if not args.no_open:
            os.startfile(project_root / "dist")  # type: ignore[attr-defined]

        return 0

    except BuildFailure as error:
        print("\nERROR DE COMPILACIÓN", file=sys.stderr)
        print(str(error), file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nCompilación cancelada por el usuario.", file=sys.stderr)
        return 130
    except OSError as error:
        print("\nERROR DEL SISTEMA", file=sys.stderr)
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

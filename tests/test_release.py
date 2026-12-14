from pathlib import Path

from dataflow import __version__


def test_release_documentation_matches_package_and_build():
    root = Path(__file__).resolve().parents[1]
    assert __version__ == '1.0.0'
    label = f"v{__version__}"
    for name in ('README.md', 'PROJECT_STATUS.md', 'DEPENDENCIES.md', 'docs/USER_GUIDE.md',
                 'docs/VALIDATION.md', 'docs/PORTFOLIO.md'):
        assert label in (root / name).read_text(encoding='utf-8').splitlines()[0], name

    script = (root / 'build_windows.ps1').read_text(encoding='utf-8')
    output = next(line for line in script.splitlines() if line.startswith('$Output = ')).split("'")[1]
    for name in ('README.md', 'docs/VALIDATION.md'):
        assert output + r'\DataFlow.exe' in (root / name).read_text(encoding='utf-8')
    assert 'pyinstaller' in (root / 'requirements-build.txt').read_text().lower()

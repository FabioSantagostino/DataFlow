from pathlib import Path

packaging_dir = Path(SPECPATH)
root = packaging_dir.parent
a = Analysis(
    [str(packaging_dir / 'launch.py')],
    pathex=[str(root)],
    datas=[(str(root / 'dataflow' / 'check.svg'), 'dataflow')],
    hiddenimports=['PySide6.QtSvg'],
)

# QtGui collects platforminputcontexts. Its virtual keyboard plugin brings
# in the native library even though DataFlow imports no keyboard module.
excluded = {'qtvirtualkeyboardplugin.dll', 'qt6virtualkeyboard.dll'}
a.binaries = [entry for entry in a.binaries if Path(entry[0]).name.lower() not in excluded]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name='DataFlow',
    console=False, upx=False, icon=str(packaging_dir / 'DataFlow.ico'),
)
coll = COLLECT(exe, a.binaries, a.datas, name='DataFlow', upx=False)

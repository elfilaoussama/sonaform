# Run from the repository root after preparing models and icons.
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_dynamic_libs, collect_data_files, collect_submodules, copy_metadata

root = Path(SPECPATH).resolve().parent
sys.path.insert(0, str(root))
from sona.models import manifest, verified
from sona.runtime import VERSION

data = [(str(root / 'sona/style.qss'), 'sona'), (str(root / 'sona/mark.svg'), 'sona'),
        (str(root / 'build/notices'), 'notices')]
for name in ('tiny', 'base'):
    for filename, digest in manifest(name).items():
        path = root / 'models' / name / filename
        if not verified(path, digest):
            raise RuntimeError(f'Missing or corrupt {path}')
        data.append((str(path), f'models/{name}'))
data += collect_data_files('faster_whisper') + copy_metadata('faster-whisper')
data += copy_metadata('huggingface_hub') + copy_metadata('tokenizers')
libs = collect_dynamic_libs('ctranslate2') + collect_dynamic_libs('onnxruntime')
if sys.platform == 'win32':
    import PySide6
    # Resolve _ssl against Python's own libraries, even inside a Git shell.
    for pattern in ('libssl-*.dll', 'libcrypto-*.dll'):
        for dll in (Path(sys.base_prefix) / 'DLLs').glob(pattern):
            libs.append((str(dll), '.'))
    for item in Path(PySide6.__file__).parent.glob('*140*.dll'):
        libs.append((str(item), '.'))

analysis = Analysis(['desktop.py'], pathex=[str(root)], binaries=libs, datas=data,
    hiddenimports=collect_submodules('av') + ['faster_whisper.vad', 'onnxruntime', 'tokenizers', '_cffi_backend'],
    excludes=['torch','torchvision','tensorflow','transformers','scipy','matplotlib',
              'tkinter','IPython','pandas','pytest','PyQt5','PyQt6','PySide2'])
pyz = PYZ(analysis.pure)
icons = {'win32': str(root / 'build/icons/Sonaform.ico'),
         'darwin': str(root / 'build/icons/Sonaform.icns')}
resource = None
if sys.platform == 'win32':
    import runpy
    resource = runpy.run_path(str(root / 'packaging/version_info.py'))['resource']
exe = EXE(pyz, analysis.scripts, [], name='Sonaform', exclude_binaries=True,
          icon=icons.get(sys.platform), version=resource, console=False, strip=False, upx=False)
bundle = COLLECT(exe, analysis.binaries, analysis.datas, strip=False, upx=False, name='Sonaform')
if sys.platform == 'darwin':
    app = BUNDLE(bundle, name='Sonaform.app', icon=icons['darwin'],
                 bundle_identifier='app.sonaform.desktop',
                 info_plist={'CFBundleShortVersionString': VERSION,
                             'CFBundleVersion': VERSION, 'LSMinimumSystemVersion':'14.0',
                             'NSHighResolutionCapable':True})

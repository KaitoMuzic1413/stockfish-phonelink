"""Set up the Windows environment and fetch the official Stockfish binary."""
from pathlib import Path
import json
import subprocess
import urllib.request
import zipfile
import io
import venv

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / 'engine' / 'stockfish'
EXE = ENGINE / 'stockfish-windows-x86-64-universal.exe'


def main():
    environment = ROOT / '.venv'
    if not (environment / 'Scripts' / 'python.exe').exists():
        venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / 'Scripts' / 'python.exe'
    subprocess.run([str(python), '-m', 'pip', 'install', '-r',
                    str(ROOT / 'requirements.txt')], check=True)
    if not EXE.exists():
        headers = {'User-Agent': 'Stockfish-PhoneLink-Setup'}
        def download(url):
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers),
                                        timeout=120) as response:
                return response.read()
        release = json.loads(download('https://api.github.com/repos/official-stockfish/Stockfish/releases/latest'))
        asset = next((a for a in release['assets']
                      if a['name'] == 'stockfish-windows-x86-64-universal.zip'), None)
        if not asset:
            raise RuntimeError('Không tìm thấy bản Stockfish Windows universal trong bản phát hành.')
        ENGINE.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(download(asset['browser_download_url']))) as archive:
            for member in archive.namelist():
                name = Path(member).name
                if name in (EXE.name, 'Copying.txt', 'AUTHORS'):
                    (ENGINE / name).write_bytes(archive.read(member))
        if not EXE.exists():
            raise RuntimeError('Gói Stockfish không chứa tệp thực thi dự kiến.')
    print('Setup complete. Open a new VS Code terminal and type stockfish.')


if __name__ == '__main__':
    main()

"""v0.19, 2026-12-28. Re-run the frozen Sina data in isolation, compare both CSVs."""
from pathlib import Path
import shutil, tempfile, subprocess, sys, hashlib, zipfile, csv, gzip

root=Path(__file__).resolve().parents[2]
src=root/'strategies/2026-12-28-v0.19'
def check(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest()!='c687ee0eb156deaa5692719ba4f3c6b17f8e05681c713b1dfe1e9fde78df26e8':
        raise ValueError('Unexpected input archive')
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for name in ['rules.py','backtest.py','manifest.csv','trades.csv']:
            shutil.copyfile(src/name,tmp/name)
        (tmp/'raw').mkdir()
        with zipfile.ZipFile(archive) as z, (tmp/'manifest.csv').open() as f:
            entries=list(csv.reader(f))
            if len(entries)!=len(z.namelist()) or len(entries)!=242:
                raise ValueError('Invalid series count')
            for code,period,_,_,_,digest in entries:
                path=f'raw/{code}.{period}.gz'
                data=z.read(path)
                if hashlib.sha256(gzip.decompress(data)).hexdigest()!=digest:
                    raise ValueError(path)
                (tmp/path).write_bytes(data)
        subprocess.run([sys.executable,'backtest.py'],cwd=tmp,check=True)
        for name in ['results.csv','trades.csv']:
            if (src/name).read_bytes()!=(tmp/name).read_bytes():
                raise ValueError(name)
        subprocess.run([sys.executable,str(root/'tradingdesk/tests/replay.py'),str(tmp)],check=True)
        print('OK: 242 sources, both CSVs and historical replay')
if __name__=='__main__':
    check(Path(sys.argv[1]))

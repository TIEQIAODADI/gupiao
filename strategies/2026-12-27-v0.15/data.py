"""2026-12-27 v0.15 research inputs. Never load pickles or extract archives."""
from pathlib import Path
import hashlib
import subprocess
import sys

ROOT='https://huggingface.co/datasets/'
MARKET='CryUshio/ashare-market-base/resolve/7943d4c4460117f7e6e933384e286b5e52c88afa/base/'
QLIB='joshuaxql/qlib_data/resolve/ee0fa6b2299cb5e927d2df491888c84f6c9c027a/'
SOURCES={
 'cn_data_b.zip':('QuantaAlpha/qlib_csi300/resolve/d63bf5ba30d1d169023110377cbbe93a90a74e07/','233485a9035d5d0092736d336605f38474129f5c2673b8a00d046cc6e4e88542'),
 'cn_data.zip':(QLIB,'50d6fbb35634eb858f0e665e4811cbcbdcaccfba1d1e0084e8b7227deae17757'),
 'fundamentals.parquet':(MARKET,'261a3b748c8389afa280300fb77cae6b336c96cace57a7fb5e32b0516c18ca64'),
 'index_daily.parquet':(MARKET,'a01e601e061ae2c68547fe2e3070463075ef3eaa8907a55771982b0a2f48c09f'),
}

def check(folder, download=False):
    folder.mkdir(exist_ok=True,parents=True)
    for name,(url,sha) in SOURCES.items():
        target=folder/name
        if download and not target.exists():
            part=folder/(name+'.part')
            subprocess.run(['curl','-fLsS','--retry','2',ROOT+url+name.replace('cn_data_b.zip','cn_data.zip'),'-o',str(part)],check=True)
            with part.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError(name)
            part.rename(target)
        with target.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError(name)

if __name__=='__main__':check(Path(sys.argv[1]),True)

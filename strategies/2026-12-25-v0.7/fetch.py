# 2026-12-25 v0.7. Pinned historical inputs.
import subprocess,pathlib
for f in pathlib.Path('SHA256SUMS').read_text().splitlines():
 name=f.split()[1]
 url='https://huggingface.co/datasets/'+('kinokokkaa/ashare-shsz-market-data/resolve/b6743cfbd45a92fa17c55e542c9a028688d4ecd1/data/sources/ashare_status_v2.zip' if name=='st.zip' else 'qinglengfengbao/ashare-market-base/resolve/9000debd4042a5438a97e1b3a323156407213b55/base/'+name.removeprefix('qinglengfengbao-'))
 if not pathlib.Path(name).exists():subprocess.run(['curl','-fLsS','--retry','2',url,'-o',name],check=True)
subprocess.run(['sha256sum','-c','SHA256SUMS'],check=True)

"""2026-12-28 v0.19. Offline, temporary state, fake delivery and fixed exchange clock."""
import os
from pathlib import Path
import sys
import subprocess
import tempfile
from unittest.mock import patch

app = Path(__file__).resolve().parents[1] / 'app'
sys.path.insert(0, str(app))
if not __debug__:
    raise RuntimeError('Run without -O')
with tempfile.TemporaryDirectory() as tmp:
    os.environ['TRADINGDESK_PAPER_FILE'] = str(Path(tmp) / 'scratch.db')
    import server as s
    s.CONFIG_PATH = Path(tmp) / 'absent.json'
    s.now = lambda: s.dt.datetime(2026, 12, 28, 16, 0, tzinfo=s.SH)
    desk = s.DESK
    assert not desk.store.fault and s.VERSION == '2026-12-28.19'
    assert s.rp_send('mock') == '仅站内'
    with patch.object(s, 'rp_send', return_value='mock') as out:
        for item in (desk, desk, s.Desk(desk.pool, os.environ['TRADINGDESK_PAPER_FILE'])):
            assert not item.store.fault
            item.rp.save('2026-12-28', '日线', '收盘', 'mock', True)
        assert out.call_count == 1
    restored = s.Desk(desk.pool, os.environ['TRADINGDESK_PAPER_FILE'])
    assert not restored.store.fault
    desk.publish(s.now(), 'wait', 'test')
    assert desk.get(True)['pullback']['channel'] == '仅站内'
    desk.publish(s.now(), 'pause', 'test')
    assert desk.get()['pullback'] is None
    html = (app / 'static/index.html').read_text(encoding='utf-8')
    assert s.VERSION in html and '首回踩独立研究' in html
    js = html.split('<script>')[1].split('</script>')[0]
    subprocess.run(['node', '--check'], input=js.encode(), check=True)
    print('OK', s.VERSION, 'restore, deduplication, pause, HTML and JavaScript')

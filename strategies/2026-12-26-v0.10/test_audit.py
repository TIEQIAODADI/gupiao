"""2026-12-26 v0.10 review. Run against v0.9 in memory. No market or brokerage calls."""
import csv
import sys
import types
import unittest
from pathlib import Path
from build import HISTORY, GAPS, ROOT, render

sys.path.insert(0, str(ROOT.parent / '2026-12-25-v0.9'))
from upgrade import compose

engine = types.ModuleType('v09')
exec(compile(compose(HISTORY.parent)[0], 'v09', 'exec'), engine.__dict__)


class Audit(unittest.TestCase):
    def test_historical_summary(self):
        with HISTORY.open() as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(len({(r['period'], r['bp'], r['group']) for r in rows}), 18)
        for r in rows:
            self.assertAlmostEqual(float(r['win_pct']), int(r['wins']) * 100 / int(r['n']), places=5)
            self.assertAlmostEqual(float(r['ret_pct']), float(r['net']) / 150, places=5)
            self.assertAlmostEqual(float(r['ratio']), -float(r['avgwin']) / float(r['avgloss']), places=5)
            self.assertLess(float(r['ex_best']), float(r['net']))

    def test_signal_denominator(self):
        with GAPS.open() as src:
            rows = [r for r in csv.DictReader(src) if r['period'] == 'test']
        self.assertEqual(sum(int(r['pairs']) for r in rows), 44)
        self.assertEqual(sum(int(r['below_minus3']) + int(r['above_plus1']) for r in rows), 4)
        for r in rows:
            self.assertEqual(int(r['signals']) - int(r['excluded']), int(r['pairs']))

    def test_ui_build(self):
        for offline in [True, False]:
            html = render(offline)
            self.assertEqual(html.count('<script>'), 1)
            self.assertNotIn('/*SCRIPT*/', html)
            self.assertIn('"offline": ' + str(offline).lower(), html)
            self.assertNotIn('innerHTML', html)

    def test_v09_open_uses_close(self):
        # Reproduce the existing problem. Not an acceptance criterion for a future engine.
        def recorded(close):
            book = engine.Paper()
            code = '600001'
            book.pending = (code, 28.9, 'platform')
            q = dict(code=code, name='合成测试', price=close, prev=28.9, op=28.9, lo=28.5, hi=29.3)
            book.advance('2026-12-28', '2026-12-25', {code: q})
            return code in book.open
        self.assertEqual((recorded(28.9), recorded(29.1)), (True, False))

    def test_v09_overlapping_windows(self):
        amounts = [-20, -30, -10, -30, 100]
        watch = {'code': '600001'}
        flow = dict(**watch, net=amounts[-1], net5=sum(amounts), positive=sum(n > 0 for n in amounts))
        self.assertEqual(flow['positive'], 1)
        self.assertEqual(engine.decision(watch, flow)['label'], '重点复核')

    def test_v09_blocked_exit(self):
        code = '600001'
        book = engine.Paper()
        book.open[code] = dict(age=4, last=10, buy=10, qty=100, cost=1006, blocked=False)
        q = dict(name='合成测试', prev=10, op=9, lo=9, hi=9, price=9)
        book.advance('2026-12-25', '2026-12-24', {code: q})
        self.assertTrue(book.open[code]['blocked'])
        q.update(prev=9, op=9.1, hi=9.1, price=9.1)
        book.advance('2026-12-28', '2026-12-25', {code: q})
        self.assertEqual(book.closed[0]['days'], 6)


if __name__ == '__main__':
    unittest.main()

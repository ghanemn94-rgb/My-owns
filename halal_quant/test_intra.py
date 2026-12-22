import numpy as np, pandas as pd, intra as I
def bars(rows): X = np.full((1, 390, 5), np.nan, 'float32'); [X.__setitem__((0, m), v) for m, v in rows.items()]; return X
N = np.nan
def test_stop_before_target_same_bar(): X = bars({0: (10, 10, 10, 10, 1), 1: (10, 11, 9, 10, 1)}); assert I.walk(X, 0, 0, 10., 9.5, 10.5, N, 389) == (1, 9.5, 1)
def test_gap_through_stop_fills_at_open(): X = bars({0: (10, 10, 10, 10, 1), 5: (9, 9, 8, 8.5, 1)}); assert I.walk(X, 0, 0, 10., 9.5, N, N, 389)[:2] == (5, 9.0)
def test_target_needs_trade_through(): X = bars({0: (10, 10, 10, 10, 1), 1: (10, 10.5, 10, 10.4, 1), 2: (10.4, 10.52, 10.4, 10.5, 1)}); m, p, w = I.walk(X, 0, 0, 10., N, 10.5, N, 389); assert (m, w) == (2, 2) and abs(p - 10.5) < 1e-6
def test_no_target_on_entry_bar(): X = bars({3: (10, 12, 10, 11, 1), 4: (11, 11, 11, 11, 1)}); assert I.walk(X, 0, 3, 10., N, 10.5, N, 4)[0] == 4
def test_time_exit_uses_last_print(): X = bars({0: (10, 10, 10, 10, 1), 7: (10, 10, 10, 10.25, 1)}); assert I.walk(X, 0, 0, 10., N, N, N, 389) == (7, 10.25, 3)
def test_trailing_uses_past_closes_only(): X = bars({0: (10, 10, 10, 10, 1), 1: (10, 14, 9.6, 13, 1), 2: (13, 13, 11.9, 12, 1)}); m, p, w = I.walk(X, 0, 0, 10., N, N, 1.0, 389); assert (m, w) == (2, 1) and abs(p - 12) < 1e-6
def test_limit_needs_trade_through(): X = bars({0: (10, 10, 9.5, 9.8, 1), 1: (9.8, 9.8, 9.48, 9.6, 1)}); assert I.fill_limit(X, 0, 0, 389, 9.5) == (1, 9.5) and I.fill_limit(X, 0, 0, 0, 9.5)[0] == -1
def T(rows): return pd.DataFrame(rows, columns=['t', 'm_in', 'm_out', 'p_in', 'p_out', 'score']).assign(c_in=0., c_out=0.)
def test_cash_account_uses_each_dollar_once(): d = T([(1, 0, 5, 10, 10.1, 1), (1, 6, 9, 10, 10.1, 1), (1, 12, 15, 10, 10.1, 1)]); assert len(I.book(d, K=2, mode='cash')['G']) == 2 and len(I.book(d, K=1, mode='recycle')['G']) == 3
def test_recycle_needs_free_slot(): d = T([(1, 0, 5, 10, 10.1, 1), (1, 5, 9, 10, 10.1, 1)]); assert len(I.book(d, K=1, mode='recycle')['G']) == 1
def test_costs_and_compounding(): b = I.book(T([(1, 0, 5, 10, 11, 1), (2, 0, 5, 10, 11, 1)]), K=1, cost=100); x = 11 * .99 / (10 * 1.01) - 1; assert abs((1 + b['r']).prod() - (1 + x) ** 2) < 1e-12
def test_oos_locked_or_frozen():
    import os, pytest
    if not os.path.exists(f'{I.HERE}/FROZEN_INTRADAY.json'):
        with pytest.raises(RuntimeError): I.year(2021, None)

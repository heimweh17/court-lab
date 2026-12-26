import numpy as np


def paired(y, base, candidate, day):
    y, base, candidate, day = map(np.asarray, (y, base, candidate, day))
    if any(a.ndim != 1 for a in (y, base, candidate, day)):
        raise ValueError("all inputs must be 1D arrays")
    n = y.size
    if n == 0 or any(a.size != n for a in (base, candidate, day)):
        raise ValueError("inputs must be non-empty and have equal length")
    if (
        y.dtype.kind not in "biuf"
        or base.dtype.kind not in "iuf"
        or candidate.dtype.kind not in "iuf"
    ):
        raise ValueError("invalid numeric dtype")
    if day.dtype.kind == "O":
        if not all(isinstance(x, str) and len(x) == 10 for x in day):
            raise ValueError("day must contain ISO YYYY-MM-DD dates")
        day = day.astype("U10")
    elif day.dtype.kind == "M":
        if np.datetime_data(day.dtype) != ("D", 1) or np.isnat(day).any():
            raise ValueError("day datetime64 must have unit 'D' without NaT")
    elif day.dtype.kind not in "US":
        raise ValueError("day must contain ISO YYYY-MM-DD dates")
    u, inv = np.unique(day, return_inverse=True)
    du = u if day.dtype.kind == "M" else u.astype("datetime64[D]")
    if np.isnat(du).any() or np.any(
        (du < np.datetime64("0001-01-01", "D"))
        | (du > np.datetime64("9999-12-31", "D"))
    ):
        raise ValueError("day must be valid dates in 0001-01-01..9999-12-31")
    if day.dtype.kind != "M" and not np.array_equal(
        du.astype("S10" if day.dtype.kind == "S" else "U10"), u
    ):
        raise ValueError("day must use strict ISO YYYY-MM-DD format")
    k = u.size
    s = np.zeros(k, dtype=np.float64)
    m = np.bincount(inv, minlength=k).astype(np.float64)
    eps, hi = 1e-7, 1.0 - 1e-7
    for i in range(0, n, 100_000):
        sl = slice(i, i + 100_000)
        yi, bi, ci = (a[sl].astype(np.float64) for a in (y, base, candidate))
        if not (
            np.isfinite(yi).all() and np.isfinite(bi).all() and np.isfinite(ci).all()
        ):
            raise ValueError("y, base, and candidate must be finite")
        if not np.all((yi == 0.0) | (yi == 1.0)):
            raise ValueError("y must be binary (0 or 1)")
        if not (
            np.all((bi >= 0.0) & (bi <= 1.0)) and np.all((ci >= 0.0) & (ci <= 1.0))
        ):
            raise ValueError("probabilities must be in [0, 1]")
        p0, p1 = np.clip(bi, eps, hi), np.clip(ci, eps, hi)
        diff = np.where(
            yi == 1.0, np.log(p0) - np.log(p1), np.log1p(-p0) - np.log1p(-p1)
        )
        s += np.bincount(inv[sl], weights=diff, minlength=k)
    delta = float(s.sum() / m.sum())
    rng, draws, pos = np.random.default_rng(42), 5000, 0
    boot = np.empty(draws, dtype=np.float64)
    while pos < draws:
        b_n = max(1, min(draws - pos, 500_000 // k))
        idx = rng.integers(0, k, size=(b_n, k))
        boot[pos : pos + b_n] = s[idx].sum(axis=1) / m[idx].sum(axis=1)
        pos += b_n
    low, high = np.percentile(boot, [2.5, 97.5])
    return delta, float(low), float(high)

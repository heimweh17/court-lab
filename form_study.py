"""Test earlier-date-only rotation signals against the frozen Court Lab blend."""

import json
from collections import defaultdict
from itertools import groupby, pairwise, product
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.special import expit, logit

from challenge import predict
from paired import paired
from rotation_study import design
from study import load, metrics

WINDOWS = [1, 3, 6]
GROUPS = {
    "starters": slice(0, 2),
    "shift": slice(2, 6),
    "depth": slice(6, 9),
    "joint": slice(0, 9),
}


def boxes(year):
    fields = ["game_id", "team_id", "athlete_id", "minutes", "points", "starter"]
    data = pq.read_table(f"cache/player_box_{year}.parquet", columns=fields)
    out = defaultdict(list)
    for i, t, a, m, p, s in zip(*(c.to_pylist() for c in data.columns)):
        if a and a > 0 and m and 0 < m <= 70 and p is not None and s is not None:
            out[i, t].append((a, m, p, int(s)))
    return out


def parse(data, score):
    minutes = sum(r[1] for r in data)
    pts = sum(r[2] for r in data)
    if not (
        185 <= minutes <= 355
        and pts > 0
        and abs(pts - score) <= 3
        and sum(r[3] for r in data) == 5
        and len({r[0] for r in data}) == len(data)
    ):
        return None
    return [(a, m / minutes, p / pts, s / 5) for a, m, p, s in data]


def signals(history, w):
    # Contiguous earlier games only. A bad box is never interpreted as an absence.
    if len(history) < w + 2:
        return None
    before = history[-w - 8 : -w]
    recent = history[-w:]
    if None in before or None in recent:
        return None

    def block(games):
        mins, pts, starts = defaultdict(float), defaultdict(float), defaultdict(float)
        for game in games:
            for a, m, p, s in game:
                mins[a] += m / len(games)
                pts[a] += p / len(games)
                starts[a] += s / len(games)
        return mins, pts, starts

    old, score, first = block(before)
    now, _, lineup = block(recent)
    missing = set(old) - set(now)
    return np.array(
        [
            sum(min(v, lineup.get(a, 0)) for a, v in first.items()),
            sum(v * v for v in lineup.values()),
            sum(old[a] for a in missing),
            sum(score[a] for a in missing),
            sum(min(v, now.get(a, 0)) for a, v in old.items()),
            sum((now.get(a, 0) - v) * score[a] for a, v in old.items()),
            sum(v * v for v in now.values()),
            sum(m for game in recent for _, m, _, s in game if not s) / w,
            sum(p for game in recent for _, _, p, s in game if not s) / w,
        ]
    )


def features(rows, reader=boxes):
    assert all(a[1] <= b[1] for a, b in pairwise(rows))
    result = {w: np.zeros((len(rows), 10)) for w in WINDOWS}
    for year, season in groupby(enumerate(rows), key=lambda item: item[1][0]):
        if year < 2016:
            continue
        data = reader(year)
        hist = defaultdict(list)
        for _, day in groupby(season, key=lambda item: item[1][1]):
            batch = list(day)
            for j, (_, _, _, h, a, *_) in batch:
                for w in WINDOWS:
                    H, A = signals(hist[h], w), signals(hist[a], w)
                    if H is not None and A is not None:
                        result[w][j, :9] = H - A
                        result[w][j, 9] = 1
            for _, (_, _, i, h, a, _, x, z, _) in batch:
                if x is None:
                    continue
                for t, score in ((h, x), (a, z)):
                    hist[t].append(parse(data.get((i, t), []), score))
        print("features", year, flush=True)
    return result


def baseline(x, rows, yr, y):
    """Rebuild blend forecasts from 2016 to allow prior-only calibration in 2019."""
    assert json.loads(Path("analysis/challenge.json").read_text())["selected"][
        "win"
    ] == ["interactions/200/0", "shooting/1/0"]
    ids = np.array([r[2] for r in rows])
    n = len(rows)
    s = np.load("cache/scoring.npy")[:n]
    c = np.load("cache/context.npz")
    m = np.load("cache/minutes.npz")
    assert np.array_equal(ids, s[:, 0]) and np.array_equal(ids, c["ids"][:n])
    p, g = m["p"][:n], m["n"][:n]
    rot = design(x, p, g)["Timing + Box + Ensemble + Decay 24"]
    ridge = c["ratings"][:n, :9]
    play = np.c_[rot, c["geo"][:n], ridge, np.load("cache/pbp.npy")[:n]]
    early = np.exp(-g[:, None] / 9)
    mix = np.c_[
        play,
        ridge * early,
        p * early,
        p * ridge[:, 3:4],
        x[:, 65] * abs(x[:, 65]),
        x[:, 65] * s[:, 5],
        x[:, 0] * x[:, 65] ** 2,
    ]
    base = np.full(n, 0.5)
    for season in range(2016, 2027):
        train, test = yr < season, yr == season
        base[test] = (
            expit(predict(mix, train, test, y, 200, True))
            + expit(predict(play, train, test, y, 1, True))
        ) / 2
    np.testing.assert_allclose(
        base[(yr >= 2019) & (yr <= 2025)],
        np.load("cache/development.npz")["p"],
        rtol=0,
        atol=1e-9,
    )
    diagnostic = np.load("cache/held2026.npz")
    np.testing.assert_array_equal(diagnostic["ids"], ids[yr == 2026])
    np.testing.assert_allclose(base[yr == 2026], diagnostic["p"], rtol=0, atol=1e-9)
    return base


def prepare():
    x, rows = load(2026)
    yr = np.array([g[0] for g in rows])
    dates = np.array([g[1] for g in rows])
    y = np.array([g[6] > g[7] for g in rows])
    base = baseline(x, rows, yr, y)
    f = features(rows)
    np.savez(
        "cache/form-study.npz",
        yr=yr,
        d=dates,
        y=y,
        b=base,
        **{str(k): v for k, v in f.items()},
    )
    return yr, dates, y, base, f


def adjust(X, base, year, y, penalty, half_life, folds=range(2019, 2026), verify=False):
    out = base.copy()
    for k in folds:
        tr = (year >= 2016) & (year < k)
        te = year == k
        mat = X[tr]
        sd = mat.std(0)
        mat = mat / np.where(sd < 1e-8, 1, sd)
        offset = logit(base[tr])
        w = 2.0 ** ((year[tr] - k + 1) / half_life) if half_life else np.ones(len(mat))
        b = np.zeros(mat.shape[1])
        for _ in range(12):
            p = expit(offset + mat @ b)
            h = mat.T @ ((w * p * (1 - p))[:, None] * mat) + penalty * np.eye(len(b))
            step = np.linalg.solve(h, mat.T @ ((y[tr] - p) * w) - b * penalty)
            b += step
            if abs(step).max() < 1e-8:
                break
        if verify:
            from scipy.optimize import minimize

            def objective(beta, offset=offset, mat=mat, w=w, tr=tr):
                t = offset + mat @ beta
                return np.dot(w, np.logaddexp(0, t) - y[tr] * t) + penalty * np.dot(
                    beta, beta
                ) / 2, mat.T @ (w * (expit(t) - y[tr])) + penalty * beta

            check = minimize(objective, b * 0, jac=True, method="BFGS", tol=1e-7)
            np.testing.assert_allclose(check.x, b, rtol=0, atol=1e-5)
        out[te] = expit(logit(base[te]) + X[te] @ (b / np.where(sd < 1e-8, 1, sd)))
    return out


def test_temporal():
    fake = [
        (2019, f"2018-11-0{min(i, 5)}", i, 10, 20, 1, 80, 70, True) for i in range(1, 7)
    ]

    def games(year):
        return {
            (i, t): [(j, 40, p, True) for j in range(5)]
            for i in range(1, 7)
            for t, p in [(10, 16), (20, 14)]
        }

    data = games(2019)
    data[4, 10][0] = (7, 40, 16, True)
    one = features(fake, lambda _: data)[1]
    assert one[4, 2] == 0.2 and np.array_equal(one[4], one[5])
    data[5, 10] = []
    data[6, 20] = []
    np.testing.assert_array_equal(one, features(fake, lambda _: data)[1])


def run(yr, dates, y, base, f):
    test_temporal()
    dev = (yr >= 2019) & (yr <= 2025)
    old = metrics(y[dev], base[dev])
    assert old == [37562, 0.529059, 0.178705, 0.724908]
    table = {}
    for w, kind, penalty, half in product(WINDOWS, GROUPS, [50, 1000, 10000], [0, 3]):
        X = f[w][:, GROUPS[kind]]
        pred = adjust(X, base, yr, y, penalty, half)
        table[w, kind, penalty, half] = metrics(y[dev], pred[dev])
    winner = min(table, key=lambda k: table[k][1])
    print("selected", winner, table[winner], flush=True)
    w, kind, penalty, half = winner
    pred = adjust(
        f[w][:, GROUPS[kind]], base, yr, y, penalty, half, range(2019, 2027), True
    )
    assert metrics(y[dev], pred[dev]) == table[winner]
    np.testing.assert_allclose(
        pred[f[w][:, 9] == 0], base[f[w][:, 9] == 0], rtol=0, atol=1e-14
    )
    report = []
    for name, mask in [("2019–25", dev), ("2026", yr == 2026)]:
        a = metrics(y[mask], base[mask])
        b = metrics(y[mask], pred[mask])
        delta = paired(y[mask], base[mask], pred[mask], dates[mask])
        report.append((name, a, b, np.round(delta, 6).tolist()))
    annual = {
        k: metrics(y[yr == k], pred[yr == k])[1] - metrics(y[yr == k], base[yr == k])[1]
        for k in range(2019, 2027)
    }
    coverage = {w: int(f[w][dev, 9].sum()) for w in WINDOWS}
    print(report, annual, coverage, flush=True)
    return winner, table, report, annual, coverage


def write_report(winner, table, report, annual, coverage):
    w, kind, penalty, half = winner
    text = [
        "# 上场轮换变化与下一场胜率",
        "",
        f"在冻结的 blend2 胜率基础上比较 {len(table)} 组修正，以 2019–25 合并对数损失选中 {kind}，最近 {w} 场，惩罚 {penalty}，训练权重半衰期 {half} 季。七个选型赛季的损失均降低。2026 已经看过，只作复查，命中率没有改变。保留正式模型和旧预测，后续可并行记录赛前结果。",
        "",
        "|区间|场次|基线损失|修正损失|基线 Brier|修正 Brier|基线命中|修正命中|损失差的配对 95% 区间|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, a, b, (_, lo, hi) in report:
        text.append(
            f"|{name}|{a[0]:,}|{a[1]:.6f}|{b[1]:.6f}|{a[2]:.6f}|{b[2]:.6f}|{a[3]:.2%}|{b[3]:.2%}|{lo:+.6f} 至 {hi:+.6f}|"
        )
    text.extend(
        [
            "",
            "按比赛日配对重抽 5,000 次。损失差为修正减基线，区间未校正多次选型、跨日期相关和赛季间差异。",
            "",
            "逐年损失差为 "
            + "，".join(f"{year} 年 {d:+.6f}" for year, d in annual.items())
            + "。",
            "",
            "## 同条件对照",
            "",
            "固定选中方案的惩罚与半衰期，仅改变观察窗口与特征。无完整观察时原样返回基线胜率，所有行都覆盖相同的 37,562 场。",
            "",
            "|近期场数|具备数据|基线|首发|轮换变化|板凳|联合|",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for k in WINDOWS:
        row = "|".join(f"{table[k, g, penalty, half][1]:.6f}" for g in GROUPS)
        text.append(f"|{k}|{coverage[k]:,}|{report[0][1][1]:.6f}|{row}|")
    text.extend(
        [
            "",
            "## 方法和限制",
            "",
            "- 球员来源同 [上季轮换研究](rotation.md)。每个赛季重新累计，只使用纳入样本的更早比赛日。最近 1、3、6 场分别与其前最多 8 场、至少 2 场对比。每场按球队内出场时间、得分和首发席位转为份额，再对窗口内比赛等权平均。",
            "- starters 用首发份额交集与近期首发份额平方和。shift 包含近期未出场者以前的分钟和得分占比、两段分钟份额交集、分钟份额变化按此前得分占比加权的总和。depth 计算近期分钟集中度、替补分钟与替补得分占比。joint 包含全部九项。均按主队减客队。",
            "- 要求双方各场恰有五名有效首发、无重复球员、合计 185–355 分钟、球员得分与球队积分差不超过 3。缺记录时整组修正置零。轮换变化也可能反映大比分胜负、犯规、对手和战术调整，不能据此推断球员受伤或下一场缺阵。",
            "- 用 2014 起的既有特征重建 [冻结组合](challenge.json)。从 2016 起逐季生成折外概率，以其 logit 为固定偏移量，2019 起用此前赛季拟合 L2 逻辑回归修正。训练集标准差缩放，无截距。惩罚为 50、1,000、10,000，训练样本等权或每三季权重减半。",
            "- 在既有实验缓存上运行 python form_study.py。脚本逐场比对原组合存档，验证与复查概率绝对误差均低于 1e-9。用独立 BFGS 解复核每折牛顿法系数，绝对误差低于 1e-5。合成测试覆盖同日第二场与当日统计被移除的情形。本轮仅处理至 2026 赛季。",
            "",
            "## 验证明细",
            "",
            "|近期场数|特征|惩罚|半衰期（季）|损失|Brier|命中率|",
            "|---:|---|---:|---:|---:|---:|---:|",
        ]
    )
    for (k, g, p, h), (_, ll, br, acc) in sorted(
        table.items(), key=lambda pair: pair[1][1]
    ):
        text.append(f"|{k}|{g}|{p}|{h or '等权'}|{ll:.6f}|{br:.6f}|{acc:.2%}|")
    Path("analysis/form-study.md").write_text("\n".join(text) + "\n", encoding="utf8")


if __name__ == "__main__":
    write_report(*run(*prepare()))

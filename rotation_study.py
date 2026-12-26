"""Re-evaluate men's D-I win models using only earlier dates of observed rotations."""

import hashlib
import json
from collections import defaultdict
from itertools import groupby, pairwise
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from scipy.special import expit
from sklearn.linear_model import LogisticRegression

from fetch import fetch
from study import calibrate, load, metrics

BASE = "Production"
CS = (0.001, 0.01, 0.1, 1.0)


def player_rows(year):
    """Limit aggregation to usable stints. Discard suspicious team-games."""
    fetch((year, ("player_boxscores", "player_box")))
    path = Path(f"cache/player_box_{year}.parquet")
    columns = [
        "game_id",
        "team_id",
        "athlete_id",
        "minutes",
        "points",
        "assists",
        "rebounds",
        "turnovers",
    ]
    table = pq.read_table(path, columns=columns)
    boxes = defaultdict(list)
    for i, t, a, m, p, s, r, b in zip(*(c.to_pylist() for c in table.columns)):
        if a and a > 0 and m and 0 < m <= 70 and p is not None:
            boxes[i, t].append(
                (a, m, p, (p + 0.7 * r + s - b) if None not in (r, s, b) else p)
            )
    return boxes, hashlib.sha256(path.read_bytes()).hexdigest()


def prior_rating(games):
    """Ridge-adjusted prior margins for a veteran's previous team."""
    index = {t: i for i, t in enumerate(sorted({t for g in games for t in g[3:5]}))}
    lhs = 5 * np.eye(len(index))
    rhs = np.zeros(len(index))
    for _, _, _, h, a, v, x, z, _ in games:
        j, k = index[h], index[a]
        lhs[j, j] += 1
        lhs[k, k] += 1
        lhs[j, k] -= 1
        lhs[k, j] -= 1
        rhs[j] += x - z - 3 * v
        rhs[k] -= x - z - 3 * v
    beta = np.linalg.solve(lhs, rhs)
    return {t: beta[i] for t, i in index.items()}


def profile(team, minutes, prior, ratings):
    current = minutes[team]
    total = sum(current.values())
    same = prior.get(team, {})
    last = sum(v[0] for v in same.values())
    if not total or not last:
        return None
    overlap = retained = experienced = workload = points = production = source = 0.0
    for a, m in current.items():
        w = m / total
        if a in same:
            overlap += min(w, same[a][0] / last)
            retained += w
        if a in ratings:
            n, p, value, strength = ratings[a]
            experienced += w
            workload += w * min(1, n / 1000)
            points += w * (p - 0.36 * n) / (n + 200)
            production += w * (value - 0.5 * n) / (n + 200)
            source += w * strength * n / (n + 200)
    return np.array(
        [overlap, retained, experienced, workload, points, production, source]
    )


def rotations(rows):
    # First seasons have no player prior. Keep their team features for all fits.
    result = np.zeros((len(rows), 7))
    progress = np.zeros(len(rows))
    meta = {}
    prior, ratings = {}, {}
    for year, it in groupby(enumerate(rows), key=lambda item: item[1][0]):
        games = list(it)
        counts = defaultdict(int)
        boxes, digest = player_rows(year) if year >= 2016 else ({}, None)
        minutes = defaultdict(lambda: defaultdict(float))
        current = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))
        valid = both = 0
        for _, daily in groupby(games, key=lambda pair: pair[1][1]):
            batch = list(daily)
            # Finish all predictions before consuming any box from this date.
            for idx, (_, _, _, home, away, *_) in batch:
                progress[idx] = (counts[home] + counts[away]) / 2
                h = profile(home, minutes, prior, ratings)
                a = profile(away, minutes, prior, ratings)
                if h is not None and a is not None:
                    result[idx] = h - a
                    both += 1
            for idx, (_, _, i, h, a, v, x, z, _) in batch:
                if x is None:
                    continue
                for team, score in ((h, x), (a, z)):
                    counts[team] += 1
                    data = boxes.get((i, team), [])
                    if not (
                        185 <= sum(r[1] for r in data) <= 355
                        and len({r[0] for r in data}) == len(data)
                        and abs(sum(r[2] for r in data) - score) <= 3
                    ):
                        continue
                    valid += 1
                    for player, m, p, value in data:
                        minutes[team][player] += m
                        line = current[team][player]
                        line[0] += m
                        line[1] += p
                        line[2] += value
        if year >= 2016:
            srs = prior_rating([g for _, g in games if g[6] is not None])
            ratings = {}
            for t in sorted(current):
                for player, stats in current[t].items():
                    if player not in ratings or stats[0] > ratings[player][0]:
                        ratings[player] = [*stats, srs[t]]
            prior = current
            meta[year] = [valid, 2 * len(games), both, digest]
            print(year, meta[year][:3], flush=True)
    return result, progress, meta


def design(x, players, games):
    venue = x[:, 0:1]
    strength = x[:, 65:66]
    early = np.exp(-games[:, None] / 10)
    box = x[:, 119:124]
    rest = x[:, 124:127]
    mix = x[:, [29, 53, 61, 67, 101, 113, 116, 118]]
    features = {
        "Venue": venue,
        "Base": np.c_[venue, strength],
        "Timing": np.c_[venue * early, strength * early, rest],
        "Box": box,
        "Ensemble": mix,
        "Continuity": players[:, :2],
        "Veterans": players[:, :6],
        "Rotation": players,
    }
    # Vary the decay of veteran contributions without using the current lineup.
    for n in [5, 12, 24]:
        features[f"Decay {n}"] = players * np.exp(-games[:, None] / n)
    groups = [
        ("Timing",),
        ("Box",),
        ("Ensemble",),
        ("Continuity",),
        ("Veterans",),
        ("Rotation",),
        ("Timing", "Box"),
        ("Timing", "Ensemble"),
        ("Timing", "Box", "Ensemble"),
        ("Timing", "Box", "Ensemble", "Rotation"),
        ("Timing", "Rotation"),
        ("Ensemble", "Rotation"),
    ]
    for n in [5, 12, 24]:
        groups.extend(
            [
                (f"Decay {n}",),
                ("Rotation", f"Decay {n}"),
                ("Timing", "Box", "Ensemble", f"Decay {n}"),
            ]
        )
    return {
        "Venue": venue,
        **{
            " + ".join(g): np.column_stack([features[k] for k in ("Base", *g)])
            for g in groups
        },
    }


def walk(x, y, yr, designs):
    predictions = defaultdict(lambda: np.zeros(len(y)))
    chosen = None
    for year in range(2019, 2027):
        tr, te = yr < year, yr == year
        u = x[:, [0, 65]]
        b, c = calibrate(u[tr], y[tr])
        predictions[BASE][te] = expit(u[te] @ np.array([b.item(), c.item()]))
        for kind, X in designs.items():
            a = X[tr]
            scale = np.maximum(a.std(0), 1e-5)
            for C in CS if kind != "Venue" else [1.0]:
                name = kind if kind == "Venue" else f"{kind} (C={C:g})"
                if chosen and name != chosen:
                    continue
                m = LogisticRegression(
                    C=C, fit_intercept=False, tol=1e-8, max_iter=1000
                )
                m.fit(a / scale, y[tr])
                predictions[name][te] = expit(X[te] @ (m.coef_[0] / scale))
        print("evaluated", year, flush=True)
        if year == 2025:
            dev = (yr >= 2019) & (yr <= 2025)
            validation = {
                name: metrics(y[dev], p[dev]) for name, p in predictions.items()
            }
            winner = min(validation, key=lambda n: validation[n][1])
            print("Selected", winner, validation[winner], flush=True)
            # Only fit the selected candidate and baseline for the diagnostic.
            chosen = winner
            if winner == BASE:
                designs = {}
            else:
                selected = winner.split(" (C=")[0]
                designs = {selected: designs[selected]}
    return predictions, validation, winner


def paired(y, yr, control, candidate):
    def scores(p):
        return np.column_stack(
            (-np.log(np.where(y, p, 1 - p)), (p - y) ** 2, (p > 0.5) == y)
        )

    delta = scores(candidate) - scores(control)
    counts = np.bincount(yr - 2019)
    totals = np.vstack([delta[yr == j].sum(0) for j in range(2019, 2026)])
    draws = np.random.default_rng(420).integers(0, 7, (10000, 7))
    effects = totals[draws].sum(1) / counts[draws].sum(1)[:, None]
    return np.quantile(effects, [0.025, 0.975], axis=0).T.round(6).tolist()


def run():
    x, rows = load(2026)
    assert all(r[6] is not None and r[7] is not None for r in rows)
    assert all(a[1] <= b[1] for a, b in pairwise(rows))
    yr = np.array([r[0] for r in rows])
    y = np.array([r[6] > r[7] for r in rows])
    players, games, meta = rotations(rows)
    pred, val, winner = walk(x, y, yr, design(x, players, games))
    dev = (yr >= 2019) & (yr <= 2025)
    intervals = paired(y[dev], yr[dev], pred[BASE][dev], pred[winner][dev])

    def score(mask):
        return {name: metrics(y[mask], pred[name][mask]) for name in (BASE, winner)}

    years = {}
    for j in range(2019, 2027):
        s = score(yr == j)
        years[j] = {"baseline": s[BASE], "candidate": s[winner]}
    report = {
        "trials": len(val),
        "winner": winner,
        "validation": dict(sorted(val.items(), key=lambda pair: pair[1][1])),
        "diagnostic": score(yr == 2026),
        "interval": intervals[0],
        "years": years,
    }
    assert val[BASE] == [37562, 0.535454, 0.181218, 0.720595]
    assert report["diagnostic"][BASE] == [5752, 0.528658, 0.179601, 0.720967]
    Path("site/rotation.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["diagnostic"], intervals, flush=True)
    write_report(
        report,
        meta,
        intervals,
        score(dev & (games < 8)),
        score(dev & (games >= 8)),
        score(dev & (x[:, 0] == 0)),
    )


def write_report(report, meta, intervals, early, late, neutral):
    selected = report["winner"]
    val = report["validation"]
    diagnostic = report["diagnostic"]

    def line(label, a, b):
        return f"|{label}|{a[0]:,}|{a[1]:.6f}|{b[1]:.6f}|{b[1] - a[1]:+.6f}|{b[2]:.6f}|{b[3]:.2%}|"

    def summary(label, obj):
        return line(label, obj[BASE], obj[selected])

    n_better = sum(
        a["baseline"][1] > a["candidate"][1]
        for k, a in report["years"].items()
        if int(k) < 2026
    )
    text = [
        "# 已出场球员与赛前胜率",
        "",
        f"共比较 {len(val)} 组，按 2019–2025 汇总对数损失选中 **{selected}**。在七个验证赛季中有 {n_better} 季低于正式基线。2026 曾用于首版审计，这次只做诊断。2027 整季未参与。正式模型和已发布概率保持原样。",
        "",
        "## 逐年表现",
        "",
        "差值为候选减基线，负值代表对数损失改善。Brier 与命中率列为候选结果。开局分组按双方本季此前平均场次划分。",
        "",
        "|赛季或子集|场次|基线损失|候选损失|差值|Brier|命中率|",
        "|---|---:|---:|---:|---:|---:|---:|",
        *[
            line(str(k), a["baseline"], a["candidate"])
            for k, a in report["years"].items()
            if int(k) < 2026
        ],
        summary("验证合计", val),
        summary("验证 · 少于 8 场", early),
        summary("验证 · 至少 8 场", late),
        summary("验证 · 中立场", neutral),
        summary("诊断 2026", diagnostic),
        "",
        "## 不确定性",
        "",
        "将同一赛季两种预测的逐场差值一起抽样，整季有放回抽七次并按场次合并，重复 10,000 轮。以下为差值的 2.5% 至 97.5% 分位数。仅七个赛季，训练窗口重叠，且已在同一批预测中选优，区间仅描述历史敏感度，无法证明泛化收益。命中率按比例计。",
        "",
        *[
            f"- {label} {lo:+.6f} 至 {hi:+.6f}"
            for label, (lo, hi) in zip(["对数损失", "Brier", "命中率"], intervals)
        ],
        "",
        "## 变量对照",
        "",
        "每族列出验证损失最低的正则设置。所有参数和结果见 [明细](../site/rotation.json)。",
        "",
        "|模型|损失|Brier|命中率|",
        "|---|---:|---:|---:|",
    ]
    seen = set()
    for name, values in sorted(val.items(), key=lambda k: k[1][1]):
        family = name.split(" (C=")[0]
        if family in seen:
            continue
        seen.add(family)
        _, l, b, a = values
        text.append(f"|{name}|{l:.6f}|{b:.6f}|{a:.2%}|")
    text.extend(
        [
            "",
            "## 复算规则",
            "",
            "- 在仓库已有 2014–2026 的 model.py 特征缓存后，运行 python rotation_study.py。缺少的球员文件会从 [SportsDataverse 的 ESPN 球员统计](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_player_boxscores) 下载。沿用球队与赛程的 ESPN 来源，共享上游错误的风险仍在。",
            "- 2019 起逐季扩展训练，拟合只用此前赛季。场内变量先按整日生成再读取当日完赛数据。没有使用预测场的出场名单、当日训练情况或事后确认的伤病。这里是历史修订数据回放，实际更新可能有延迟。",
            "- Production 逐折重拟合原场地和净效率系数并校验既有结果。Venue 只用场地。其他模型从场地和同一净效率差开始，训练集标准差缩放，无截距 L2 逻辑回归，C 取 0.001、0.01、0.1、1。命中率以主队概率超过 50% 为主胜。",
            "- Timing 加入休息、节奏、场地随赛程的变化，以及场地与实力乘以 exp(−场次/10) 的交互项。Box 加入上场前的有效投篮率、失误、前场板、罚球率和罚球次数差。Ensemble 加入其他跨季权重、更新速度、稳健效率、Elo 和比分差。组合参数参考 [实现](../rotation_study.py)。",
            "- Continuity 计算同校球员两季分钟份额交集之和，以及本季已上场时间中由去年同校球员贡献的份额。Veterans 另加有去年记录的分钟占比、去年负荷、每分钟得分和综合产出。个人产出定义为得分加 0.7 倍篮板加助攻减失误，两项速率分别向 0.36 和 0.50 收缩 200 分钟，综合项缺字段时只用得分。",
            "- Rotation 再加入球员上季球队强度，以上季分差扣除 3 分主场后做对手调整岭回归，惩罚 5；按球员分钟收缩。若上季同一球员有多队记录，取分钟最多的队。上述经历与能力按本季截至昨日的分钟份额加权。Decay 将 Rotation 乘以 exp(−场次/尺度)，尺度取 5、12、24。",
            "- 只累计纳入样本的比赛，场均轮换分钟总和须在 185–355，球员 ID 不重复，球员得分总和与全队相差至多 3 分。2016 开始收集，2017 起可对照上年。任一方缺少新季或上季分钟时，双方球员差值均置零，比赛仍计入评价。球员 ID 变化、联盟筛选和转学覆盖不足可能使经验低估。",
            "",
            "## 球员数据覆盖和输入校验",
            "",
            "|赛季|可用球队场次|两队均有两季记录的赛前场次|球员文件 SHA-256|",
            "|---|---:|---:|---|",
            *[
                f"|{year}|{valid} / {total}|{both} / {total // 2}|{digest}|"
                for year, (valid, total, both, digest) in meta.items()
            ],
        ]
    )
    Path("analysis/rotation.md").write_text("\n".join(text) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()

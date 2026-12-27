"""Pregame availability proxies from prior participation, no diagnosis or current rosters."""

import json
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby, product
from pathlib import Path

import numpy as np

from form_study import adjust, boxes, metrics, paired, parse


def prep():
    cache = np.load("cache/form-study.npz")
    yr, d, y, base = [cache[k] for k in ("yr", "d", "y", "b")]
    folds = range(2019, 2027)
    poll = np.load("cache/third.npy")[: len(y), :3]
    n = np.load("cache/minutes.npz")["n"][: len(y), None]
    rotation = adjust(cache["1"][:, 2:6], base, yr, y, 1000, 3, folds)
    b = adjust(poll * np.exp(-n / 2), rotation, yr, y, 1000, 0, folds)
    ref = json.loads(Path("analysis/poll-study.json").read_text())
    for key, mask in [
        ("validation", (yr >= 2019) & (yr <= 2025)),
        ("diagnostic", yr == 2026),
    ]:
        assert metrics(y[mask], b[mask]) == ref["shift_" + key][1]
    return yr, d, y, b


def team(history, now, count, hits):
    if len(history) < 3:
        return None, []
    # Only previous contiguous games are accumulated. Reset on missing box.
    past = history[-16:]
    rec = defaultdict(list)
    for j, (_, players) in enumerate(past):
        for a, (m, p) in players.items():
            rec[a].append((j, m, p))
    output = np.zeros(12)
    exposed = []
    for a, stints in rec.items():
        j, m, _ = stints[-1]
        gap = len(past) - 1 - j
        if gap > 8 or j < 1:
            continue
        limit = max(j - 7, 0)
        work = sum(v for k, v, _ in stints if k >= limit) / (j - limit + 1)
        pts = sum(v for k, _, v in stints if k >= limit) / (j - limit + 1)
        if not gap:
            if len(stints) > 1:
                absence = j - stints[-2][0] - 1
                if absence > 0:
                    output[8] += m
                    output[9] += m * min(absence, 5)
                if work > 0.08:
                    output[10] += max(work * 0.6 - m, 0)
                    output[11] += max(m - 1.5 * work, 0)
            continue
        if work < 0.04:
            continue
        key = (min(gap, 4), work >= 0.1, min(2, (now - past[-1][0]) // 4))
        chance = (hits[key] + 4) / (count[key] + 12)
        exposed.append((key, a, chance))
        output[0 if gap == 1 else 1 if gap <= 3 else 2] += work
        output[3] += work * chance
        output[4] += pts * (1 - chance)
        output[5] += work * (1 - chance)
        output[6] += work * (1 - chance) * np.exp(-gap / 3)
        output[7] += work * min(30, now - past[j][0]) / 30
    return output, exposed


def features(rows, reader=boxes):
    X = np.zeros((len(rows), 13))
    count, hits = Counter(), Counter()
    checks = []
    for year, group in groupby(enumerate(rows), key=lambda p: p[1][0]):
        if year < 2016:
            continue
        data = reader(year)
        history = defaultdict(list)
        events = []
        for day, daily in groupby(group, key=lambda p: p[1][1]):
            now = date.fromisoformat(day).toordinal()
            batch = list(daily)
            pending = {}
            for idx, (_, _, _, h, a, *_) in batch:
                H, pending[idx, h] = team(history[h], now, count, hits)
                A, pending[idx, a] = team(history[a], now, count, hits)
                if H is not None and A is not None:
                    X[idx, :12] = H - A
                    X[idx, 12] = 1
            for idx, (_, _, i, h, a, _, x, z, _) in batch:
                if x is None:
                    continue
                for t, score in ((h, x), (a, z)):
                    game = parse(data.get((i, t), []), score)
                    if game is None:
                        history[t].clear()
                        continue
                    active = {a: (m, p) for a, m, p, s in game}
                    history[t].append((now, active))
                    for key, person, prob in pending[idx, t]:
                        events.append((key, prob, int(person in active)))
        for key, prob, back in events:
            count[key] += 1
            hits[key] += back
            checks.append((year, key[0], prob, back))
        print(year, len(events), flush=True)
    return X, np.array(checks)


def prepare():
    rows = []
    for year in range(2014, 2027):
        rows.extend(json.loads(Path(f"cache/{year}.json").read_text()))
    yr, d, y, b = prep()
    assert np.array_equal(d, [r[1] for r in rows])
    assert np.array_equal(y, [r[6] > r[7] for r in rows])
    X, checks = features(rows)
    np.savez("cache/availability.npz", yr=yr, d=d, y=y, b=b, X=X, checks=checks)


GROUPS = {
    "duration": [0, 1, 2, 7],
    "expected": [4, 5],
    "decay": [6],
    "return": [3, 8, 9],
    "partial": [10, 11],
    "status": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    "all": list(range(12)),
}


def run():
    cache = np.load("cache/availability.npz")
    yr, d, y, b, X, checks = [cache[k] for k in ("yr", "d", "y", "b", "X", "checks")]
    dev = (yr >= 2019) & (yr <= 2025)
    table = {}
    for group, penalty, half in product(GROUPS, [100, 1000, 10000], [0, 3]):
        pred = adjust(X[:, GROUPS[group]], b, yr, y, penalty, half)
        table[group, penalty, half] = metrics(y[dev], pred[dev])
    winner = min(table, key=lambda k: table[k][1])
    print(winner, table[winner], flush=True)
    group, penalty, half = winner
    pred = adjust(X[:, GROUPS[group]], b, yr, y, penalty, half, range(2019, 2027), True)
    np.testing.assert_allclose(pred[X[:, 12] == 0], b[X[:, 12] == 0], atol=1e-14)
    report = []
    for name, mask in [("2019–25", dev), ("2026", yr == 2026)]:
        row = (
            name,
            metrics(y[mask], b[mask]),
            metrics(y[mask], pred[mask]),
            paired(y[mask], b[mask], pred[mask], d[mask]),
            int(X[mask, 12].sum()),
        )
        report.append(row)
        print(row, flush=True)
    stats = []
    for k in range(1, 5):
        ev = checks[
            (checks[:, 0] >= 2019) & (checks[:, 0] <= 2025) & (checks[:, 1] == k)
        ]
        stats.append((len(ev), ev[:, 2].mean(), ev[:, 3].mean()))
    print(stats)
    return winner, table, report, stats


def write_report(winner, table, report, stats):
    lines = [
        "# 近期缺席与下一场出场",
        "",
        "保留原组合。连续缺席长度的增益很小，两段损失差的区间均跨零，2026 复查命中率反而下降。球员未出场可能是战术选择、轮休、停赛或数据问题，本文无法判断伤病。",
        "",
        "## 赛前资料实测",
        "",
        "- [NCAA 全国锦标赛规则](https://www.ncaa.org/news/media-center-ncaa-releases-penalty-and-process-details-for-march-madness-player-availability-reports/)从 2026 年试点。初报截止当地赛前一晚 21 时，更新截止开赛前两小时。2019–25 选型期没有该试点。以赛程 notes_headline 的男子全国锦标赛前缀筛选，2026 复查样本中只有 67 / 5,752 场属于范围，约 1.16%。这是潜在覆盖上限。",
        "- [SEC 官方往季报告](https://www.secsports.com/mbbreports-archive)显示 2025–26 男篮赛季。赛程中两队联盟 ID 均为 23 的有 159 场，含联盟锦标赛 15 场。以 Chrome 分别加载[报告组件](https://par.hdintelligence-app.com?source=SECarchiveMBB)与内嵌页面，等待 28 秒和 13.5 秒，两次均未取得可读报告链接。此环境有效匹配 0 场，实际已发布数量未知。",
        "- [媒体样本](https://www.on3.com/teams/kentucky-wildcats/news/availability-report-kentucky-full-roster-vs-alabama/)与 2026 年 1 月 3 日 Kentucky 客场对 Alabama 的 401808152 对应，页面可见报道日期与开赛日相同。未独立验证发布时刻早于美东正午开球，排除。正式回放未纳入任何医学标签或赛后补录的当场名单。",
        "",
        "## 对照",
        "",
        f"在[上场轮换加季前投票](poll-study.json)基础上比较 {len(table)} 组。按 2019–25 合并对数损失选择 {winner[0]}，惩罚 {winner[1]}，训练权重半衰期 {winner[2]} 季。2026 仅复查。以比赛日配对重抽 5,000 次，区间未校正多重选型。",
        "",
        "|区间|可用 / 总数|基线损失|修正损失|损失差 95% 区间|基线 Brier|修正 Brier|基线命中|修正命中|",
        "|---|---:|---:|---:|---|---:|---:|---:|---:|",
    ]
    for name, a, b, (_, lo, hi), coverage in report:
        lines.append(
            f"|{name}|{coverage:,} / {a[0]:,}|{a[1]:.6f}|{b[1]:.6f}|{lo:+.6f} 至 {hi:+.6f}|{a[2]:.6f}|{b[2]:.6f}|{a[3]:.2%}|{b[3]:.2%}|"
        )
    lines.extend(
        [
            "",
            "## 再次出场",
            "",
            "2019–25 按球员与下一场比赛计数，连续缺席会产生多次观察。仅在下一场有合格技术统计时核对该场是否有正出场分钟。",
            "",
            "|缺席场次|观察数|预测出场|实际出场|",
            "|---|---:|---:|---:|",
            *[
                f"|{k}|{n:,}|{p:.2%}|{r:.2%}|"
                for k, (n, p, r) in zip(["1", "2", "3", "4–8"], stats)
            ],
            "",
            "## 计算与复核",
            "",
            "- 只使用 [SportsDataverse 球员统计](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_player_boxscores)里此前比赛日的出场情况。每季清空历史。采用 [轮换研究](form-study.md) 的技术统计质量门槛，缺失时清空该队历史，双方各需至少三场连续有效记录，缺失特征维持基线。回放按本项目收录场次计数。",
            "- 观察最近 16 场，以截至球员上次出场的最近至多 8 场计算其分钟和得分份额，至少两场。缺席组要求平均分钟占比不低于 4%，缺席 1–8 场。按缺席场数、此前分钟份额是否达到 10%、距球队上场不足 4 天、4–7 天或更久分格，出场率用此前赛季的出场数加 4 除以观察数加 12。当天所有预测完成后才加入该日技术统计。",
            "- duration 按缺席 1、2–3、4–8 场汇总此前分钟份额，另加按距上次出场天数加权的份额。expected 为出场概率折算的缺席分钟与得分。decay 按缺席时长进一步指数衰减。return 衡量预期回归与上场已回归负荷，partial 衡量异常低或高分钟。status 合并除 partial 外全部特征，all 合并全部。",
            "- 在前序研究缓存就绪后运行 python availability.py。先逐项核对基线结果，再用向前扩展的固定偏移量逻辑回归，2016 起积累样本。独立 BFGS 复核胜出设置的逐折系数。以下为 2019–25 全部配置。",
            "",
            "|信号|惩罚|半衰期（季）|损失|Brier|命中率|",
            "|---|---:|---:|---:|---:|---:|",
            *[
                f"|{group}|{p}|{h or '等权'}|{ll:.6f}|{br:.6f}|{acc:.2%}|"
                for (group, p, h), (_, ll, br, acc) in sorted(
                    table.items(), key=lambda r: r[1][1]
                )
            ],
        ]
    )
    Path("analysis/availability.md").write_text(
        "\n".join(lines) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    prepare()
    write_report(*run())

"""Dated preseason coaching transitions; lxml required only for research."""

import json
import re
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from itertools import product
from pathlib import Path

import numpy as np
import requests
from lxml import html

from details import rows
from form_study import adjust, metrics, paired
from study import load


def get(file, url):
    p = Path("cache", file)
    if not p.exists():
        time.sleep(4)
        r = requests.get(
            url,
            headers={
                "User-Agent": "CourtLabBasketball/1.0 (https://github.com/heimweh17/court-lab)"
            },
            timeout=25,
        )
        r.raise_for_status()
        p.write_bytes(r.content)
    return html.fromstring(p.read_bytes(), parser=html.HTMLParser(encoding="utf-8"))


def norm(s):
    return re.sub("[^a-z0-9]", "", unicodedata.normalize("NFKD", s.lower()))


def news(y, opening):
    url = f"https://en.wikipedia.org/wiki/{y - 2}%E2%80%93{(y - 1) % 100:02d}_NCAA_Division_I_men%27s_basketball_season"
    page = get(f"change{y}.html", url)
    refs = {e.get("id"): e for e in page.xpath("//li[@id]")}
    count = 0
    found = {}
    for table in page.xpath("//table"):
        header = table.text_content()[:75]
        if not ("Reason" in header and "New" in header):
            continue
        for tr in table.xpath(".//tr"):
            cells = tr.xpath("./td|./th")
            if len(cells) < 4 or "Reason" in cells[-1].text_content()[:20]:
                continue
            count += 1
            school = norm(cells[0].text_content())
            name = cells[-2].text_content().strip()
            last = norm(name.split()[-1]) if name else ""
            if len(last) < 3:
                continue
            for link in cells[-1].xpath(".//sup/a/@href"):
                ref = refs.get(link.split("#")[-1])
                if ref is None:
                    continue
                for attr in ref.xpath(".//@data-mw"):
                    for item in json.loads(attr).get("parts", []):
                        if not isinstance(item, dict):
                            continue
                        params = item.get("template", {}).get("params", {})
                        date = params.get("date", {}).get("wt", "")
                        title = params.get("title", {}).get("wt", "")
                        source = params.get("url", {}).get("wt", "")
                        if not source.startswith("http") or last not in [
                            norm(s) for s in title.split()
                        ]:
                            continue
                        if not re.search(
                            r"hir|coach|nam|appoint|head|lead|pick|select|promot|take|introduc|join",
                            title,
                            re.IGNORECASE,
                        ):
                            continue
                        for fmt in ("%B %d, %Y", "%Y-%m-%d", "%d %B %Y", "%b %d, %Y"):
                            try:
                                dt = (
                                    datetime.strptime(date.strip(), fmt)
                                    .date()
                                    .isoformat()
                                )
                            except ValueError:
                                continue
                            if f"{y - 1}-03-01" <= dt < opening:
                                found[school] = (norm(name), dt, source)
                            break
    return found, count


def registry(year):
    page = get(
        f"coaches{year}.html",
        f"https://www.sports-reference.com/cbb/seasons/men/{year}-coaches.html",
    )
    ans = defaultdict(list)
    for tr in page.xpath('//table[@id="coaches"]/tbody/tr'):
        teams = tr.xpath('.//*[@data-stat="school"]/a/text()')
        names = tr.xpath('.//*[@data-stat="coach"]/a/text()')
        if teams and names:
            ans[norm(names[0])].append(norm(teams[0]))
    return ans


def build(games, yr):
    result = np.zeros((len(games), 5))
    past = {}
    coverage = {}
    examples = []
    for year in range(2014, 2027):
        idx = np.flatnonzero(yr == year)
        names = defaultdict(set)
        for team, name in rows("mbb_schedule", year, "home_id home_location"):
            if name:
                names[norm(name)].add(team)
        teams = {
            next(iter(v)): k
            for k, v in names.items()
            if len(v) == 1 and k not in ("miami", "usc", "stfrancis", "charleston")
        }
        if year > 2014:
            data, total = news(year, games[idx[0]][1])
            reg = registry(year - 1)
            new = {}
            for t, k in teams.items():
                if k not in data:
                    continue
                coach, dt, url = data[k]
                other = reg.get(coach, [])
                old = other[0] if len(other) == 1 and other[0] != k else None
                new[t] = np.array(
                    [
                        1,
                        past.get(k, 0),
                        int(old is not None),
                        past.get(old, 0),
                        int(old is None),
                    ]
                )
                if year >= 2024 and len(examples) < 5:
                    examples.append((year, k, dt, url))
            coverage[year] = [
                total,
                len(data),
                len(new),
                sum(int(v[2]) for v in new.values()),
            ]
            for i in idx:
                h, a = games[i][3:5]
                result[i] = new.get(h, np.zeros(5)) - new.get(a, np.zeros(5))
            print(year, coverage[year], flush=True)
        margins = defaultdict(list)
        for i in idx:
            _, _, _, h, a, v, x, z, _ = games[i]
            margins[h].append(x - z - 3 * v)
            margins[a].append(z - x + 3 * v)
        past = {teams[t]: np.mean(vals) for t, vals in margins.items() if t in teams}
    return result, coverage, examples


def run():
    c = np.load("cache/form-study.npz")
    yr, d, y, b = [c[k] for k in ("yr", "d", "y", "b")]
    _, games = load(2026)
    np.testing.assert_array_equal([g[1] for g in games], d)
    X, coverage, examples = build(games, yr)
    n = np.load("cache/minutes.npz")["n"][: len(yr), None]
    pred = adjust(c["1"][:, 2:6], b, yr, y, 1000, 3, range(2019, 2027))
    base = adjust(
        np.load("cache/third.npy")[: len(yr), :3] * np.exp(-n / 2),
        pred,
        yr,
        y,
        1000,
        0,
        range(2019, 2027),
    )
    dev = (yr >= 2019) & (yr <= 2025)
    assert metrics(y[dev], base[dev])[1] == 0.528306
    scores = {}
    for cols, k, p in product((1, 2, 4), (3, 10, 10000), (100, 1000, 10000)):
        data = X[:, :cols] * np.exp(-n / k)
        pred = adjust(data, base, yr, y, p, 0)
        scores[cols, k, p] = metrics(y[dev], pred[dev])
    win = min(scores, key=lambda key: scores[key][1])
    print(win, scores[win], flush=True)
    cols, k, p = win
    pred = adjust(
        X[:, :cols] * np.exp(-n / k), base, yr, y, p, 0, range(2019, 2027), True
    )
    summary = []
    for label, mask in [
        ("2019–25", dev),
        ("2026", yr == 2026),
        ("2019–25 有差异", dev & (X[:, 0] != 0)),
    ]:
        effect = paired(y[mask], base[mask], pred[mask], d[mask])
        row = [
            label,
            metrics(y[mask], base[mask]),
            metrics(y[mask], pred[mask]),
            np.round(effect, 7).tolist(),
        ]
        print(ascii(row))
        summary.append(row)
    report(coverage, examples, summary, scores, win)


def report(coverage, examples, summary, scores, win):
    text = [
        "# 季前换帅与胜率",
        "",
        "27 种配置。以冻结组合叠加轮换和季前投票为对照，逐季只在更早赛季拟合。按 2019–25 对数损失选择，2026 只复查。最优参数为 "
        + str(win)
        + "。复查没有重现改善，暂不升级。",
        "",
        "|区间|比赛|原损失|新损失|原 Brier|新 Brier|原命中率|新命中率|损失变化 95% 区间|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for label, a, b, ci in summary:
        text.append(
            f"|{label}|{a[0]}|{a[1]:.6f}|{b[1]:.6f}|{a[2]:.6f}|{b[2]:.6f}|{a[3]:.3%}|{b[3]:.3%}|{ci[1]:+.7f} 至 {ci[2]:+.7f}|"
        )
    text += [
        "",
        "按日配对重抽 5,000 次，区间未修正多重选型。差异子样本只算一队有换帅标记的比赛。",
        "",
        "## 数据与局限",
        "",
        "逐年读取[上一季换帅表](https://en.wikipedia.org/wiki/2021%E2%80%9322_NCAA_Division_I_men%27s_basketball_season#Coaching_changes)对应参考文献的新闻标题与发布日期。要求标题含新帅姓氏及执教类关键词，发布日期介于上一年 3 月 1 日及新季首场前。大学另有正式公告，如 [Butler 于 2022 年 4 月 3 日任命 Thad Matta](https://butlersports.com/news/2022/4/3/mens-basketball-thad-matta-returns-to-the-sidelines-to-lead-butler-mens-basketball-program.aspx)。另核对 [ESPN 2023 Duke 教练](https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/2023/teams/150/coaches)，整季名册本身不证明赛前已知。额外参数只从[上一季 Sports Reference 名册](https://www.sports-reference.com/cbb/seasons/men/2023-coaches.html)按姓名匹配前东家。未使用当季教练战绩。",
        "",
        "这是历史汇编的保守代理。未逐条人工复查新闻，报道可能早于正式签约，学校简称或同姓仍可能误配。未匹配记零不等于留任，季中更替不更新。仅统计表格内行，未保证收录全部换帅。复算在已有研究缓存基础上安装 lxml，先运行 form_study.py、third_source.py，再运行 coach.py。网页修订会影响结果。",
        "",
        "|赛季|原始行|有日期及标题|学校匹配|匹配上季执教学校|",
        "|---|---:|---:|---:|---:|",
    ]
    text += [
        "|" + "|".join(map(str, [year, *counts])) + "|"
        for year, counts in coverage.items()
    ]
    text += ["", "### 参考文献抽样", ""] + [
        f"- [{year} {name} · {dt}]({url})" for year, name, dt, url in examples
    ]
    text += [
        "",
        "## 参数",
        "",
        "第 1 列仅换帅标记。前 2 列加入换帅球队上季平均分差。前 4 列再加上季主帅身份匹配与前东家平均分差。分差扣除主场 3 分。按双方平均已赛场次指数衰减，10000 近似不衰减。",
        "",
        "|列数|尺度|正则|损失|Brier|命中率|",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    text += [
        f"|{a}|{b}|{c}|{v[1]:.6f}|{v[2]:.6f}|{v[3]:.3%}|"
        for (a, b, c), v in sorted(scores.items(), key=lambda z: z[1][1])
    ]
    Path("analysis/coach.md").write_text("\n".join(text) + "\n", encoding="utf8")


if __name__ == "__main__":
    run()

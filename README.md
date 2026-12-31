# Court Lab

[在线访问 Court Lab](https://heimweh17.github.io/court-lab/) · 推送网站改动或每日数据刷新成功后自动部署。

独立的 NCAA 一级男篮英文分析站。公开数据通过 Python 离线分析，静态网页只加载所选赛季。赛季以结束年份命名。2026 为完整回测年，2027 为当前赛季。球队和单场使用稳定 ID，例如 `#team/2027/150`。单页路由适合静态托管，搜索引擎对单场页面的收录能力有限。

[第二轮模型研究与赛前跟踪](analysis/CHALLENGE.md) · [已锁定的对照预测](analysis/shadow.json)

[轮换变化、季前投票与节奏实验](analysis/REFINEMENT.md) · [轮换赛前跟踪](analysis/shift-shadow.json)

[比分、日更与每周重训](analysis/AUTOMATION.md) · [招募、换帅和缺阵 159 组实验](analysis/ROSTER.md)

## 预览与复现

Python 3.12。只预览无需安装依赖。双击运行下列第一条命令生成的 Court-Lab.html，或启动本地服务打开 http://127.0.0.1:38127/ 。

```powershell
python offline.py
python -m http.server 38127 --bind 127.0.0.1 --directory site
```

完整复算在仓库根目录按以下顺序运行。数据源若修订旧赛季，先检查差异，保留旧缓存。不要覆写校验清单来绕过检查。

```powershell
python -m pip install -r requirements.txt
python fetch.py
python verify.py
python model.py
python study.py 2025
python study.py 2026
python trends.py
python publish.py
python point_study.py
python details.py
python rotation_study.py
python -m unittest -v
python crosscheck.py
```

研究和更新分开。日常运行 `python fetch.py 2027`、`python verify.py`、`python publish.py`、`python details.py 2027` 和测试即可。仓库中已发布的 2026 和过去已锁定的比赛不会随研究自动重算。重建历史网页请在单独的临时副本中移出两个赛季 JSON 后执行完整复算。2027 时间戳无法通过事后计算重建。

## 数据来源和边界

- [SportsDataverse / hoopR](https://github.com/sportsdataverse/hoopR-mbb-data) 整理 ESPN 的[赛程](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_schedules)与[全队技术统计](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_team_boxscores)。每季两个 Parquet，下载 2014–2027 共 28 个。按比赛 ID 与球队 ID 连接。使用开源工具不代表自动获得上游数据的再分发许可，公开或商业使用前需核对条款。无可用性保证。
- 双方 ID 为正、联盟 ID 存在、场地属性已知，且状态为已排期或有有效比分的完赛。用联盟字段近似筛选一级球队，独立队和资料缺失的场次可能漏计。战绩仅限纳入场次。取消、弃权、待定对手和进行中场次不进入榜单。未附加官方 NET 排名。
- [NCAA 记分板的非官方接口](https://github.com/henrygd/ncaa-api)作为交叉核对。六个日期 201 场中，英文短名不区分大小写、双方及日期精确匹配且唯一的 95 场比分全部一致。其余未核验。见 [抽查](analysis/crosscheck.json)。核对数据未进入训练。
- [CollegeBasketballData](https://collegebasketballdata.com/api-tiers) 有免费密钥和调用额度，可以补充逐回合、投篮和球员数据。首版避免依赖密钥或付费高级排名。球队转会、伤停、阵容、赔率均未建模。
- 原始文件保存在本地 cache，仓库只保存派生输出、首次 [SHA-256 清单](analysis/inputs.json)及[刷新清单](site/sources.json)。哈希能揭示上游修订，无法恢复消失的原始版本。回测使用本次可获得的修订数据，不能当作当年实时发布的预测。

## 更新和审计

[GitHub Actions](.github/workflows/refresh.yml) 在 11 月至次年 4 月每日 UTC 12:23 和 19:43 尝试正式刷新，支持手动触发。快比分独立运行。详见[自动更新手册](AUTOMATION.md)。只更新当前赛季和数据摘要，不重新选参数。旧输入变更、完赛记录减少、缺失技术统计过多等会阻止提交。Git 历史保留发布版本。本地离线文件为静态快照，拉取更新后重新运行 offline.py。下季需显式扩展年份、冻结 2027 并审查新回测。

美东日期距离开赛 1–3 天时首次记录锁定概率和 UTC 时间。过远的比赛显示可变预测，若当天仍无锁定则不补造。完赛后没有锁定记录的预测标为历史回放。变更日期、主客顺序或中立标记后视作新对阵。模型每天先生成所有特征，后处理当日结束的比赛。历史重放仅使用更早比赛日的结果。测试覆盖同日隔离、冻结、比赛关联和留出集指标复算。

[模型研究报告](analysis/REPORT.md) · [全部验证结果](site/selection.json) · [留出集及校准分箱](site/audit.json) · [正式模型](production.json)


## Varsity 界面

首页冠军旗展示所选赛季净效率前五。球队目录为 `#teams/2027/`。赛程搜索覆盖所选赛季，清空查询后回到当前比赛日。模拟链接如 `#compare/2027/150_248_0`，最后一项分别以 -1、0、1 表示第一队主场、中立场和第二队主场。模拟器使用所选赛季的最新评级，单场页保留已锁定或回放概率。

`site/logos/` 按 ESPN 球队 ID 保存校队标识，来源为原始技术统计中的 ESPN CDN 球队图标。各校标识归各自权利人所有。新增球队需补充对应 PNG，缺图时页面保留校名。Graduate 与 Anton 随站点本地加载，授权文本位于 `site/fonts/`。运行 `python offline.py` 会把队标、字体和数据嵌入单文件。

## 比赛中心与周排名

[比赛中心](https://heimweh17.github.io/court-lab/#game/2027/401921098) · [周排名](https://heimweh17.github.io/court-lab/#trends/2027/) · [攻防图](https://heimweh17.github.io/court-lab/#map/2027/150)

赛季补充文件按需加载。比赛时间为美东时间。逐节得分须合计为终场总分，球队投篮折算须匹配比分，[球员数据](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_mens_college_basketball_player_boxscores)仅在全队得分吻合时展示前三名。缺失项省略。交锋记录从 2021–22 赛季开始，仅显示比赛日前的对阵。历史排名按周一至周日分组，使用每周最后完赛日的模型状态，末周可以未完。净效率取两位小数，同分按球队 ID 升序。攻防图中防守失分越少位置越高，参照线为所有队的均值。

赛前状态从当天更新前的模型取得，节奏以 5 场 69 回合为先验。初次补录的快照和预计得分为重建值，原锁定时间只证明胜率已发布。后续更新保存锁定时的快照与预计得分。回放历史比赛请保留原文件。独立线性回归用调整后进攻、对方防守、场地与双方节奏估计含加时的单队得分。2019–25 每季用此前赛季训练，场均绝对误差从 8.48 降到 8.12 分。站点使用截至 2025 的训练系数。胜率与得分模型独立，接近五五开的比赛可能方向不同。

[轮换与赛程实验](analysis/rotation.md)另比较 86 组参数。2026 只作复查，未用于选择或拟合候选，2027 未参与实验。日常刷新不运行选模。

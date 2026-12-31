# Court Lab · 2026–27 自动更新

正式发布以 main 的 site/ 为准。GitHub Actions 是执行端。所有定时任务限于 11 月至 4 月。下一赛季先封存 2027 数据和已锁预测，复核上游字段与模型，调整年份、日期范围、缓存键和外部计划后再启用。

## 执行顺序

- scoreboard.yml 在 UTC 15–23 和 00–06 时段的第 7、22、37、52 分钟以及 09、12、13、14 时的第 37 分钟请求比分。GitHub 可能排队或延迟。只更新 site/live.json，已完赛的快比分不退回进行中。提交后单独派发 Pages。没有新比分也检查线上 JSON 和当天是否漏掉正式更新。
- ESPN 快比分向前检查两天。ID、双方、场地和实际日期都要匹配。发现跨日改期时标记 schedule-drift，保留原记录并请求正式刷新，受两小时冷却限制。正式源未更新时不会把新比赛结果硬塞进旧日期。
- refresh.yml 每日 UTC 12:23、19:43 尝试同步，按美东日期锁定未来 1–3 天的预测。正式刷新和快比分共用 court-data 排队组，任务启动后取 main，推送前再次比较输入并重试。工作流不替换正式模型参数。数据缺失、未审核历史变动及测试失败会阻断发布。
- 当天第一次成功检查点为美东 07:00 后的正式任务。07:50 后的比分任务检测缺失并补跑，冷却一小时。通过 Actions 的 workflow_dispatch 手动执行也有效。
- Pages 和 shadow.yml 在正式任务成功后各自启动。研究任务下载该次 formal-inputs 工件，按 site/sources.json 核对。每周使用上周日及以前可用的完整结果拟合候选，权重、训练样本数和来源摘要在 analysis/weekly/，周度工件保留 90 天，日常交接工件保留 3 天。研究结果不会自动替换 production.json。
- health.yml 每日 UTC 01:48、04:48、15:48、21:48 检查比分与正式任务、候选模型、过期赛程和每周产物。出现问题时排队补跑并标记检查失败，在 Actions 日志内报告原因。通知送达取决于 GitHub 账户的 Actions 通知设置。

## 独立时钟

篮球站已在 EU Region 建立计划，现用 GitHub 专用令牌于 2027-05-02 到期。使用 Authorization 头脱敏。维护时禁止直接把 REDACTED 值作为凭证提交。实际运行以控制台计划和 [Actions](https://github.com/heimweh17/court-lab/actions/workflows/scoreboard.yml) 的实际运行同时为准。部署脚本本身不等于启用。只对 court-lab 操作，禁止复用橄榄球站或本机 Git 的广权限令牌。

1. 在 GitHub 创建仅允许 heimweh17/court-lab 的 fine-grained PAT，权限仅 Actions 读写及必需的 Metadata 读取，按到期日提前轮换。确认使用的 QStash 区域和剩余配额。计划每个赛季日 68 次，另计失败重试。
2. 在 EU Region 的 Schedules 里核对目标结尾为 court-lab/actions/workflows/scoreboard.yml/dispatches，从 Meta 取得现有计划 ID，设为 QSTASH_SCHEDULE_ID。在可信终端执行 python qstash_setup.py。按提示隐藏输入 QStash Token、专用 PAT。区域地址可通过 QSTASH_URL 指定。不要把凭证放入聊天、命令行、Git、日志或截图。PAT 作为转发鉴权头提供给 QStash，QStash Token 仅用于向服务认证。脚本先派发一次并检查该次 Actions 是否成功，再按现有计划 ID 更新，不能换 ID 重复创建。
3. 计划为美东 00–01、08 和 10–23 时每 15 分钟一次。检查下一次自然触发的工作流标题以 qstash 结尾，事件为 workflow_dispatch，运行成功且比分发生变化时 Pages 随后成功。GitHub cron 始终保留。停用或轮换时只暂停本计划，撤销对应 PAT 并重新执行安装。不要更改 Saturday Lab。
4. 调度请求格式参见 [QStash 官方说明](https://upstash.com/docs/qstash/api-reference/schedules/create-a-schedule)，排队行为参见 [GitHub 官方说明](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)。

## 数据与恢复

- analysis/inputs.json 保留原始冻结摘要。2026-12-31 逐列比较了 9 份 team_box 文件。行数和字段顺序一致，所有差异限于模型未使用的 sc_、opp_sc_ 列。analysis/reviewed-inputs.json 记录精确版本与差异字段。任何其他历史版本需另行复核。缓存命中使用已验证历史文件。不要直接用新文件覆盖基线。
- site/lock-archive.json 保存被改期、撤回或替代的锁定记录及可用快照。仅在 ID、两队、主场条件和锁定时点有效时复用。研究账本按原始锁定关联改期比赛，赛后不能补录赛前预测。单场 details-2027.json 的 games[id][9][side][6] 是冻结近五场 [胜,负] 或 null。主队为 0，客队为 1。
- 快比分故障先检查 scoreboard.yml，再看 Pages 的取数版本。正式更新失败先检查 verify.py 的文件名与摘要、上游结果及单元测试。研究任务缺失工件时重新执行正式刷新。不要回滚整棵 site 或把前端工作区的数据复制到 main。必要时仅回退有问题的代码并重跑。
- 本地用独立副本运行 python fetch.py 2027、python verify.py、python publish.py、python details.py 2027、python -m unittest -v。实机验收比较线上与仓库的 2027.json、details-2027.json、sources.json、live.json，并比对旧锁定时间、概率、赛前快照、预测得分及三份评估场数。

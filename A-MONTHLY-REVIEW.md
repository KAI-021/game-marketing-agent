# A 链路复跑 · 2026 年 12 月 14 日

北京时间 22:56 复跑。应用默认按北京时间筛选**本月**，也可选择**本月及上月**。这次输入只包含 12 月 1–14 日抓到的样本。旧帖仍可用于授权明确的历史回看，但不进入本次结论。采集本身只在少数时点实际运行，月内样本不是对整个月讨论量的统计。

| 游戏 | 12 月入库 | 本轮送入模型 | 近重复基线 | 模型候选 | 审核后用于选题 |
|---|---:|---:|---|---|---|
| 原神 | 76（Bluesky 48、Mastodon 28） | 60（48、12） | 57 组，其中 1 组发生合并 | 6 组 | 剧情节奏为首支视频选题；7.3 宣发作为背景线索 |
| 第五人格 | 39（Bluesky 34、Mastodon 5） | 39（34、5） | 37 组，其中 2 组发生合并 | 3 组 | 保留剧情线个人反馈及聊天撤回单帖线索；转播类信息另归档 |

同一输入下，纯文字相似基线适合合并近重复文本。模型能把英文与日文的剧情偏好放到同一主题，也会把不同角色或事件过度归并。上表只比较组数与用途，没有人工标注的配对集，暂不报告准确率、召回率或 F1。

## 人工核对结论

**《原神》**

- 12 月 14 日的三帖为“剧情节奏怎么选”提供素材。英语帖提出少点对话或可跳过；一条日语帖想只读剧情；另一条说自己会少探索、多推进故事。**采为话题，并列三个个体偏好。** 不主张三人都要求跳过，也不说三条都在评价 7.3。[英语帖](https://bsky.app/profile/did:plc:opgaom4fdkyymrqggxcuh7yk/post/3n4n4oyo6222u) · [想读剧情的日语帖](https://bsky.app/profile/did:plc:bykupl3ouzanrgy4644u4hfo/post/3n4n53mtsyk2r) · [少探索的日语帖](https://bsky.app/profile/did:plc:dttvmbfjxnvwuh47iwexdf3f/post/3n4n4zqdd7s2h)
- Bluesky 与 Mastodon 都有 7.3 前瞻或预告类内容，可串成同一版本的宣传线索。部分条目是转发和导流，不能由此断言玩家期待度。维护时间以官方公告为准。[Bluesky 样本](https://bsky.app/profile/did:plc:do632dkxooedbeobhjlmgy2n/post/3n4n33g6qj4b4) · [Mastodon 样本](https://wakoka.com/@videos/117763076777244901) · [官方英文公告列表](https://genshin.hoyoverse.com/en/news/)
- 拒绝把不同角色数值评价写成一次事件。模型还把未注明版本的泄露视频抱怨归到 7.4 卡池，原帖不支持此归因。此组不入选；其余零散观点保留为未核实线索。

**《第五人格》**

- 12 月 13 日，一名日语发帖者提出希望看到未解谜题和墓守故事的进展。模型引用的三条帖子来自同一账户，不能按三位独立玩家计。可作为单人反馈继续观察。[剧情原帖](https://bsky.app/profile/did:plc:w2ir3vr4cgif2374zscyvyny/post/3n4kbdfleuc2r)
- 同一天，另一名玩家抱怨误发聊天后想删除。原帖只支持个人反馈，不能据此断言当前客户端各渠道都无法撤回，也不能称作多人诉求。[聊天原帖](https://bsky.app/profile/did:plc:t3oijdlugglo6bojk7syib6s/post/3n4ki36kww22b)
- 直播安排和实况视频仅表明有相关内容。人工另查看 12 月的 Reddit 社区讨论，排位体验、延迟与技能反馈可作为后续重点，未计入自动分析。[12 月 Reddit 社区讨论串](https://www.reddit.com/r/IdentityV/comments/1yfbhdq/ridentityv_weekly_rant_thread_december_07_2026/)

**两款游戏生命周期均标记证据不足。** 当前自动跑通的是补充平台的采集、去重、模型归并和引文校验。YouTube 评论仍缺 API key，Reddit 仍缺已批准的访问配置。这个状态不能作为跨平台同一事件和持续趋势的最终验收。

交给 B 的内容见[《原神》第一支分镜与官方素材清单](GENSHIN-V01-STORYBOARD.md)。

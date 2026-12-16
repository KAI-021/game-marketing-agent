# 任务一｜AI 游戏海外营销 Agent

## 业务问题与人机边界

海外游戏社区的版本讨论分散在多个平台和语种。运营需要把玩家反馈还原到原帖，区分想玩新内容、功能诉求和猜测，然后把一个可验证角度变成英文短视频。Web 工作台监测《原神》和《第五人格》。当前选定的生产案例是《第五人格》版本三看点，覆盖《分歧点》、罗伊和新模式《救赎的歧路》。

运营确认选题及成片。Agent 负责采集、提取和归并、参考片分析、分镜、素材匹配、配音、字幕与粗剪。规则代码处理时间窗、原文引文检查、音轨和时长。开发过程分操作和验收两轮。

## A｜实际样本、玩家诉求和生命周期

- 12 月 14 日首次复跑的窗口内，《原神》读取 60 条真实讨论，《第五人格》读取 39 条。文字近重复基线分别输出 57 组和 37 组。基线只看字面相似，模型能提出跨语种候选，但第一次过度合并角色数值和转播标题。审核将该类结果降为线索或驳回。没有人工标注全集，不声称模型有某个准确率。详见 [本月热点复跑](A-MONTHLY-REVIEW.md)。
- 追加复跑加入了《分岐点》的英日文名称。DeepSeek 从本月公开样本和标明来源的人工引用中推荐该支线，操作者明确确认。官方公告核定支线内容和五日条件。日语 Bluesky 帖中有人担心罗伊被操纵，也有人表示反复观看某场景。这说明有角色动机和剧情走向的兴趣，不能归为社区共同的功能诉求。相比之下，《原神》关于主线对话的原帖确实提出“减少点击或允许跳过”，仍只代表该发帖者。
- 生命周期比较同一事件前后两个互不重叠的 24 小时窗口。仅计自动获取、去重后的事件讨论。要求两窗具有连续且可比较的采集记录，覆盖最长中断为 4 小时，总样本至少 6 条。覆盖满足后，单窗至少是另一窗的 1.5 倍时标为上升或衰退，否则显示样本内平稳。《分岐点》当前样本为前窗 0、后窗 1，且缺乏连续覆盖，最终结果为 **Insufficient evidence**。测试夹具验证了上升、下降、平稳、缺覆盖和低样本五种分支。夹具不混入真实采集数据。
- 12 月 15 日 11:59（北京时间）复跑了两款游戏的真实采集。原神新增 Bluesky 38 条、Mastodon 2 条，第五人格新增 Bluesky 3 条、Mastodon 0 条。本机去重后累计 243 条自动采集记录，其中原神 154 条、第五人格 89 条。两平台最近 48 小时内对每款游戏各有 5 次成功记录，当前覆盖仍不足以判定长期趋势。YouTube 评论等待接口项目审批。语言标签为来源侧标记，样本只代表已采讨论。

### 同一批真实样本的对照

12 月 15 日固定《原神》60 条与《第五人格》50 条输入，比较纯文字相似规则和两版分析提示词。规则组数衡量近重复分组，模型候选数衡量提供给运营的选题，两者统计对象不同。第二个 AI 审核器逐候选核对主题、玩家诉求和情绪是否被附引文支持。

| 游戏 | 规则近重复组数 | 原提示词审核（支持 / 部分 / 缺乏） | 修订后审核（支持 / 部分 / 缺乏） | 修订后核对通过的原文引文 |
| --- | ---: | --- | --- | ---: |
| 原神 | 58 | 1 / 5 / 0 | 1 / 2 / 1 | 8 |
| 第五人格 | 48 | 0 / 5 / 1 | 2 / 4 / 0 | 16 |

修订后明确了目标游戏、同一事件与同一主题的区别、单帖和群体判断的边界，以及诉求和情绪的引文要求。第五人格上一版误归因的抽卡讨论消失。《原神》仍有一条缺少足够语境的角色修复诉求。《第五人格》还出现多作者主题被标记为单条信号，以及同一作者的多条意见被写成玩家争论的问题。本轮是两个版本各一次运行的 AI 复核，尚无人工标注准确率或可外推的改善幅度。修订后有 3 个候选引用了不同语言标签的帖子，未找到同一候选由两个自动平台共同支持的样例。

## B｜参考拆解与成片

Agent 的参考分析实际完成了对项目自制校准片的抽帧、前三秒语音转写、字幕与节奏提取。画面观察附时间点，程序限制开场证据只可来自前三秒。对标爆款仍需有可用文件及可核验的视频表现作为输入。

早期单剧情预览实际运行了分镜生成、事实核对、原创信息卡渲染、Tide 英文配音和字幕，输出 40.02 秒竖屏 MP4。当前三看点案例有 [42 秒分镜](IDENTITY-V-VERSION-SHORT.md)、42 秒 Tide 音轨和七句英文字幕。素材库当前有 6 条官方参考链接、0 条可剪游戏文件。该案例的游戏画面匹配和正式 MP4 仍待有来源及使用依据的原片。

B now downloads catalogued original clips and records source, credit, and reuse terms. An openly licensed test clip passed live download, hash verification, FFmpeg decoding, scene matching, and cache reuse. Point of Divergence still has reference links only. See [Source media catalog](ASSET-CATALOG.md).

## 交付与验收

Web 包含两款游戏的来源状态、样本小时分布、候选证据、确认选题入口、参考视频拆解、分镜与自动出片。源码交付包排除密钥、数据库和语音缓存。[部署说明](DEPLOYMENT.md) 提供托管步骤。线上 HTTPS、评委权限和线上运行需在最终地址复验。

## Media library update

The operator workspace now supports persistent uploads, separate source references, scheduled catalog refresh, and topic and shot coverage checks. The December 15 refresh found six official references and zero reusable game files. YouTube channel discovery needs a Data API key for a live run. See [verification and remaining work](WORKFLOW-SCOPE.md).

## Multi-agent workflow verification

The trend analysis, reference analysis, script writing, and independent script review roles now have separate structured boundaries. Streamlit logs the workflow stages. The writer can revise once after review. The visual matcher proposes source in-points from timestamped frame samples and reports gaps. An isolated Streamlit and FFmpeg test covered a blocked review, successful rewrite, accepted frame citations, a 32-second rough cut, and approval before export. Model responses and source footage in those tests were fixtures. The approved 42-second Identity V update still requires real source media.

### Genshin sampling and editorial feasibility

The operator reported 8,410 posts in the observed window: roughly 8,173 YouTube (97.2%), 198 Bluesky (2.4%), and 39 Mastodon (0.5%). Reported language shares were approximately 37% English, 32% Japanese, 22% undetermined, and 1% Chinese. These are rounded observations from the operator's dashboard, not a platform census. Language uncertainty alone does not indicate spam. The editorial sample caps each video at 12 comments and each platform at 80 posts. Full-window coverage counts can therefore look different from the editorial sample.

Both games use the same collection and analysis entry points with separate queries, tags and channel lists. This revision changed shared grouping, filtering, ranking and caching as well as the Genshin configuration. The 7.3 family and character aliases come from the reviewed sample and are editorial grouping labels. Verify the official release, spelling and availability against the original announcement before scripting. For a pre-release character use an authorized official PV with publisher/channel, PV title, link and timecode in the shot credits. Self-recorded footage is feasible only for content the operator can actually access.

The optional GitHub Actions workflow prepares a monthly-window snapshot for each game. Configure the selected model credentials and authorized source credentials in Actions. Set ENABLE_SCHEDULED_TOPICS=true to enable daily runs at 09:23 Beijing time. A successful run commits dated analysis results in prepared/ for Streamlit to read. The first run requires working credentials and repository write access. A dashboard click can still collect locally when a prepared snapshot is unavailable.

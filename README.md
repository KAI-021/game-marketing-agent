# 海外营销Agent｜原神与第五人格

[打开海外营销Agent](https://game-marketing-agent-navbrs4ynxmlzyrlufndxh.streamlit.app/)

**[直接下载 9 段实机录屏（约 621 MB）](https://github.com/KAI-021/game-marketing-agent/releases/download/demo-assets-v1/gameplay-clips.zip)　·　[打开 Releases 发布页](https://github.com/KAI-021/game-marketing-agent/releases/tag/demo-assets-v1)**

在仓库首页右侧找到 **Releases**，点击 **海外营销Agent · 实机录屏素材**，展开 **Assets**，选择 **`gameplay-clips.zip`**。标为 **Source code** 的压缩包只含源码。仅查看在线应用无需下载素材。

若应用处于休眠状态，请点击页面上的唤醒按钮。首次进入时，选择游戏并采集或导入讨论。

两款游戏共用同一套热点监测流程。运营从候选里确认一个选题后，可以把它交给短视频流程，生成英文分镜、配音、字幕和粗剪，修改镜头后预览并导出。

## 复现视频生成

素材包内含《原神》5 段、《第五人格》4 段录屏及操作说明。解压后按游戏选择素材，在“视频生成”环节分批上传实机录屏。每批不超过 500 MB，请勿直接上传 ZIP。背景音乐可留空或另选有权使用的音频。

## 本地启动

在本目录打开 PowerShell：

```powershell
python -m pip install -r requirements.txt
Copy-Item -LiteralPath .env.example -Destination .env
python -m streamlit run app.py
```

已有 `.env` 时跳过复制。使用 DeepSeek 时，在本机编辑器里设置 `CAPSTONE_TEXT_PROVIDER=deepseek` 并填入 `DEEPSEEK_API_KEY`。默认文本模型是 `deepseek-flash`，配音跟随文本供应商。若使用 OpenAI，则保留 `CAPSTONE_TEXT_PROVIDER=openai` 并填 `OPENAI_API_KEY`。需要混用时以 `CAPSTONE_VOICE_PROVIDER` 指定配音供应商。保存配置后重新启动应用。采集不需要模型密钥。如果缺少模型额度，可从原始证据中建立明确标为人工的候选。

首次采集和持续更新入口：

```powershell
python -X utf8 pipeline.py all
python -X utf8 pipeline.py all --interval 3600
```

第二条命令在前台持续运行，按 Ctrl+C 停止。应用也可以手动采集。源角色和 Mastodon 实例条款记录在 `sources.json`。Bluesky 和 Mastodon 是补充数据源。Bluesky 凭据为空时使用匿名单页，设置账号和 应用专用密码 后每个查询最多抓三页。日志记录 429 及服务端提供的等待秒数。Mastodon 的 `instance` 表示实际查询实例。

YouTube 是自动评论采集候选。配置 `YOUTUBE_API_KEY` 后，可执行 `python -X utf8 pipeline.py all --probe-youtube` 做只读连通性测试；探针不会保存评论。正式采集还需通过 YouTube 评论接口的项目审批，并设置 `YOUTUBE_COMMENTS_APPROVED=true`。Bluesky 与 Mastodon 也会自动采集，并在 `sources.json` 中配置来源角色及 Mastodon 实例。


SQLite 位于 `data/`，不随源代码提交。正式公网部署请为数据库配置持久卷，并将采集进程与 Web 服务一起运行。会话中的剪辑草稿在下载前依赖当前浏览器会话。

钩子页会按选题类型和原帖证据自动生成个性化英文开场，分别检查屏幕大字、配音和首镜，并给出中文释义。新角色与剧情话题要求具体能力、角色动作、场景或玩家问题；缺少细节时展示原因，不套通用问句。运营可修改并再次核查。

## A · 热点监测

1. 切换游戏并采集，展开“采集状态与时间”查看 YouTube、Bluesky 和 Mastodon 各来源是否成功。
2. 按最近一天、七天、一个月、半年或一年筛选讨论。系统最多分析最近采集的 60 条帖子，页面显示实际采集日期和样本量。
3. 运行模型归并，或建立一条人工候选。应用校验逐字引文是否存在，运营还需核对引文是否支撑结论。样本或采集历史不足时，生命周期显示“证据不足”。
4. 查看、修改切入角度并确认，或驳回候选。确认后的选题进入短视频制作流程。

## B · 短视频制作

1. 在“热点分析”中核对原始出处并确认选题。
2. 在“钩子拆解”中上传参考视频，分析开场和节奏。每批最多 5 段，单文件不超过 200 MB，每批总计不超过 500 MB。
3. 在“分镜编写”中生成英文脚本。修改时长并保存后，页面会显示修改前后的旁白与句数。核对后手动进入“脚本质检”。
4. 质检通过后进入“视频生成”，按游戏分批上传实机录屏并注明来源。检查每个镜头匹配的素材、起点和时长。
5. 背景音乐在“视频生成”中单独上传，文件上限 20 MB。留空时仅使用配音。请使用有权用于该项目的音乐。
6. 预览配音、字幕和画面，确认后导出粗剪及制作记录。

实机录屏通过发布页单独提供，背景音乐可自行选择。参考视频用于分析，制作素材用于剪辑，请分别上传。

更多信息见[工作流范围](WORKFLOW-SCOPE.md)和[部署说明](DEPLOYMENT.md)。

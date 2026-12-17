# 原神 × 第五人格 | AI 游戏海外营销 Agent

两款游戏共用同一套热点监测流程。运营从候选里确认一个选题后，可以把它交给短视频流程，生成英文分镜、配音、字幕和粗剪，修改镜头后预览并导出。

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

第二条命令在前台持续运行，按 Ctrl+C 停止。应用也可以手动采集。源角色和 Mastodon 实例条款记录在 `sources.json`。Bluesky 和 Mastodon 是补充数据源。Bluesky 凭据为空时使用匿名单页，设置账号和 App Password 后每个查询最多抓三页。日志记录 429 及服务端提供的等待秒数。Mastodon 的 `instance` 表示实际查询实例。

YouTube 是自动评论采集候选。配置 `YOUTUBE_API_KEY` 后，可执行 `python -X utf8 pipeline.py all --probe-youtube` 做只读连通性测试；探针不会保存评论。正式采集还需通过 YouTube 评论接口的项目审批，并设置 `YOUTUBE_COMMENTS_APPROVED=true`。Bluesky 与 Mastodon 也会自动采集，并在 `sources.json` 中配置来源角色及 Mastodon 实例。

在“开场钩子”页可点击“查找并拆解三张封面”：使用 YouTube 视频搜索与视频详情接口查找近 60 天、时长 3–90 秒的相关视频，按日均播放量挑选最多三条，随后把三张封面合并为一次模型分析。页面显示原视频链接、播放量、采集日期和封面抓眼手法。日均播放量只是候选排序信号，不证明封面带来了播放量。此功能需要 `YOUTUBE_API_KEY` 和文本模型密钥；不下载或解析视频画面。

SQLite 位于 `data/`，不随源代码提交。正式公网部署请为数据库配置持久卷，并将采集进程与 Web 服务一起运行。会话中的剪辑草稿在下载前依赖当前浏览器会话。

## A · 热点监测

1. 切换游戏并采集，展开“采集状态与时间”查看 YouTube、Bluesky 和 Mastodon 各来源是否成功。
2. Discussion window supports the last day, 7 days, month, 6 months, or year. The trend analyst uses up to 60 recently captured posts, and the UI shows the actual captured dates and sample size.
3. 运行模型归并，或建立一条人工候选。应用校验逐字引文是否存在，运营还需核对引文是否支撑结论。样本或采集历史不足时，生命周期显示“证据不足”。
4. 查看、修改切入角度并确认，或驳回候选。只有确认的选题会交给 B。

## Production workflow

1. Open Trend Analyst to confirm a source-backed topic.
2. Hook Analyst accepts up to five reference clips per batch. Each clip can be up to 200 MB, with a 500 MB batch limit.
3. Script Writer creates the English storyboard. Open Script Reviewer to inspect feedback and download the cleared filming brief.
4. After review, upload reusable production clips in one or more batches. Each clip can be up to 200 MB, with a 500 MB batch limit. Add provenance per file.
5. Run visual matching and render the narrated rough cut. Review and export the final file with the production record.

See [workflow scope](WORKFLOW-SCOPE.md) and [deployment](DEPLOYMENT.md).

# 部署与访问

The application has one workflow page. Its four nodes open the agent tools. Provide the authorization settings below if hosting on a public address.

## 持续运行的方式

The container uses a protected operator workspace. Set a long random CAPSTONE_OPERATOR_CODE in the host's secret store for authorized users. An unauthenticated visitor sees only the workflow graph.

```bash
cp .env.example .env
docker compose --profile live-data up --build -d
```

用托管平台或反向代理提供 HTTPS。Web 监听 8501。健康检查为 `/_stcore/health`。容器共享 `app-data` 数据卷，采集进程每小时运行，两服务重启后仍保留数据。预览期间的字幕和剪辑表状态在当前 Web 会话内，提交包可下载保存。长期部署应对采集健康、磁盘持久化和各来源访问权限进行验收。

## Streamlit Community Cloud 快速入口

将源代码交付包解压到仓库根目录，在 Streamlit Community Cloud 选择该仓库与入口 `app.py`。`packages.txt` 声明 FFmpeg。启用网站访问前，在 **Advanced settings → Secrets** 配置以下顶层变量。下方均为占位值或运行选项。

```toml
CAPSTONE_MODE = "review"
CAPSTONE_OPERATOR_CODE = "<dedicated-review-code>"
CAPSTONE_TEXT_PROVIDER = "deepseek"
CAPSTONE_VOICE_PROVIDER = "deepseek"
DEEPSEEK_API_KEY = "<server-side-api-key>"
DEEPSEEK_VOICE = "tide"
```

评委通过网站链接及单独设置的验收口令操作。验收口令由应用校验，与模型及采集凭据独立。提交仓库应可由项目组读取，私有仓库需要事先授予读取权限。仅通过托管平台的 Secrets 填写真实凭据。

可选配置 `YOUTUBE_API_KEY`。部署后，解锁工作台，进入「热点分析 → 采集状态与时间 → 测试 YouTube 连接」。测试读取评论列表并显示计数，不保存评论；普通 API Key 不代表项目已获准使用评论接口。正式采集需取得 YouTube 评论接口项目审批，并在 Secrets 中设置 `YOUTUBE_COMMENTS_APPROVED=true`。Bilibili 在来源表中显示为「仅支持人工导入」：经人工核验的评论可用 JSON 快照导入，暂不自动抓取。未配置的来源会显示状态，Bluesky 和 Mastodon 可独立采集。

用未登录开发者账号的浏览器打开 HTTPS 链接，检查口令验证、两款游戏采集和视频导出，再交给项目组。Community Cloud 适合快速演示，休眠或重启后需要检查样本与上传素材是否保留。需要后台持续采集和持久存储时，使用上面的独立采集进程和持久卷方案。

官方步骤见 [Streamlit 部署文档](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) 和 [Secrets 文档](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)。

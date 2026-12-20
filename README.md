# GitHub Actions 并行渲染

将自包含的 Canvas 动画 `film.html` 并行渲染为无声的 `final.mp4`。默认以 60 fps 渲染 90 秒，共 5400 帧，分给 12 个 GitHub 托管的 Ubuntu runner job。实际同时运行的段数取决于账号的并发配额与 runner 可用性。

## 运行和下载

将这套文件推到 GitHub 仓库，确保 `.github/workflows/render.yml` 已在默认分支上。用已登录的 GitHub CLI 在仓库目录下运行以下命令，也可以从网页的 **Actions → Render film → Run workflow** 触发。

```bash
# 使用默认参数
gh workflow run render.yml

# 自定义时长、帧率、分段数和输出尺寸
gh workflow run render.yml -f duration=30 -f fps=60 -f segments=6 -f width=1080 -f height=1920

# 在列表中找到本次运行的 ID，替换下面的 RUN_ID
gh run list --workflow render.yml
gh run watch RUN_ID --exit-status
gh run download RUN_ID -n final -D ./output
```

下载后的文件是 `output/final.mp4`。成片在 Actions 中保留 7 天，分段 MP4 和耗时记录保留 1 天。每个渲染 job 打印截图进度和该段截图加编码的耗时。合并 job 汇总各段耗时，并打印从准备开始到成片上传结束的总耗时，包含中途排队时间。

## 参数

| 参数 | 默认值 | 说明 |
| --- | ---: | --- |
| `duration` | 90 | 时长，单位为秒。可以用小数，`duration × fps` 必须是正整数。 |
| `fps` | 60 | 输出帧率，须为正整数。 |
| `segments` | 12 | 分段数，须为正整数，且不能超过总帧数或 256。余下的帧依次分给前几段，每段最多多一帧。 |
| `width` | 1080 | 浏览器视口和视频宽度，单位为像素，须为正偶数。 |
| `height` | 1920 | 浏览器视口和视频高度，单位为像素，须为正偶数。 |

换新片子只需替换 `film.html`。新页面须能通过 `file://` 独立加载，识别 `?render=1` 以关闭自动播放，并提供 `window.__seek(t)`，接收以秒为单位的时间并确定性地绘制该帧。按新片子的时长和画幅调整运行参数即可。宽高参数改变视口，Canvas 在其中的缩放和留边由 HTML 样式决定。

## 编码与合并

每段按全局帧号截图，时间为 `frame / fps`。脚本的 `--start-frame` 包含起始帧，`--end-frame` 排除结束帧。Chrome 截图为质量 95 的 JPEG，随后用 FFmpeg 将全范围转换到视频有限范围，再编码为 H.264、CRF 18、`yuv420p`。缓存以 Playwright 固定版本和 runner 平台为键，复用 Chromium 下载文件。

合并 job 按数字段号用 FFmpeg concat demuxer 和 `-c copy` 拼接，保留各段已编码的视频。若拼接命令失败，或帧数、时间戳校验未通过，日志会打印警告，再按输出帧率重建时间戳并重新编码一次。重编码也必须通过校验才能上传。

## GitHub Actions 费用

公开仓库使用标准 GitHub 托管 runner 免费，运行分钟数不限量。GitHub Free 的私有仓库每月包含 2,000 分钟。并行 job 的运行分钟数分别计入私有仓库配额，缩短等待时间并不会等量减少计费分钟。并发、单次运行时长和 artifact 存储仍受 GitHub 的限制。

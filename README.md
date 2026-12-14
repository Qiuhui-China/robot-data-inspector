# Robot Data Inspector

[English](README.en.md) · [下载离线包](https://github.com/Qiuhui-China/robot-data-inspector/archive/refs/heads/main.zip) · [网页源码](index.html) · [相关上游 PR #129](https://github.com/D-Robotics/robot-learning-platform/pull/129)

**总帧数对了，为什么第二个动作配错了画面？** 某次示范少一帧，另一次多一帧，只看合计就会漏掉问题。这个只读命令行工具在合并数据之前，按示范编号检查单个相机的动作行数和视频帧数。

| 两段独立录像 | 示范 A | 示范 B | 合计 |
| --- | ---: | ---: | ---: |
| 动作行数 | 2 | 2 | 4 |
| 实际帧数 | 1 | 3 | 4 |
| 差额 | −1 | +1 | 0 |

```text
逐段应有的画面     A   A  │  B   B
拼接后按行数切分   A   B  │  B   B
                       ↑
                A 的第二个动作拿到了 B 的第一帧
```

如果此时再导出，两段文件会各有两帧，最初的计数异常就消失了。在本地打开 `index.html`，切换独立视频、正常对照和共享分片，观察同样的 1 + 3 为什么有时完全合理。页面只做合成演示，不读取文件。

## 一分钟复现

在仓库根目录运行。Python 3.10+，CSV 模式只用标准库。下方第二条命令按设计返回 1。

```bash
python3 robot_inspect.py examples/actions.csv --counts examples/aligned.csv
python3 robot_inspect.py examples/actions.csv --counts examples/mismatch.csv
```

第一组按相反顺序列出录像，仍按编号匹配。第二组会精确报出两处问题。

```json
{
  "ok": false,
  "action_rows": 4,
  "video_frames": 4,
  "issues": [
    {"episode_index": 0, "rows": 2, "frames": 1, "issue": "frame_count"},
    {"episode_index": 1, "rows": 2, "frames": 3, "issue": "frame_count"}
  ]
}
```

## 换成自己的数据

1. 导出动作表为 UTF-8 CSV，保留表头 `episode_index`，每行动作一个编号。允许额外列，顺序不限。若原始数据为 Parquet，只需先导出这一列，工具不直接读 Parquet。
2. 每次选一个相机。已有解码帧数时，参考 [帧数清单](examples/aligned.csv) 制作 `episode_index,frames` 两列，每个编号一行。计数应来自原始视频，若直接从动作表复制，就失去了独立检查的意义。
3. 有原始录像时，安装 FFmpeg 并确保 `ffprobe` 在 PATH 中。将同一相机的独立录像放在一个目录，文件名形如 `episode_000000.mp4`。运行下列两种方式之一。

```bash
python3 robot_inspect.py actions.csv --counts counts.csv
python3 robot_inspect.py actions.csv --videos camera_front/
```

CSV 的编号与帧数使用非负十进制整数，`001` 与 `1` 视为相同编号。视频模式只读取指定目录顶层的 MP4，逐个解码第一路视频流计帧，单文件超时 300 秒。多个相机请分别运行。

| 退出码 | 意义 | 下一步 |
| --- | --- | --- |
| 0 | 编号集合和各段计数一致 | 单独检查时间戳和内容 |
| 1 | `frame_count`、`missing_video` 或 `extra_video` | 按 JSON 中的编号回查原始录制，缺失侧显示 `null` |
| 2 | 输入或探测出错，如重复编号、混合命名、空表、视频无法解码 | 读标准错误，先处理输入问题 |

## 常见问题

**为什么不能把共享分片当成独立视频？** 分片可以跨示范。若第一份文件是 A，第二份文件是 A、B、B，按 2 + 2 切分就完全正确。此时需要原始索引或时间戳。不应把分片重命名成示范文件，或把分片计数填入清单。

**能判断画面与动作同步吗？** 计数相等也可能存在延时、重复帧或整段互换。工具不修改数据，不补帧，也不评估模型表现。

## 测试与来源

```bash
python3 -m unittest -v
```

8 项基础测试和 1 项可选集成测试。后者需要 `ffmpeg` 和 `ffprobe`，会在临时目录生成 1 帧红色和 3 帧蓝色的 MP4，核对视频与 CSV 模式给出的报告。

本工具从 [D-Robotics 转换器的逐段对齐要求](https://github.com/D-Robotics/robot-learning-platform/blob/62f628b7f9c6e3c1478b06b470be811d78c34ee6/docs/engines/lerobot-converter.md#L111-L113) 和我提交的 [PR #129](https://github.com/D-Robotics/robot-learning-platform/pull/129) 中提炼问题，独立实现了预检查。PR 中的 57 项测试属于上游转换器。本仓库使用合成样本，代码、测试和文档编写有 AI 辅助。

反馈问题时欢迎附上脱敏后的最小 CSV、运行命令、工具版本和预期结果。请勿上传真实录像或设备标识。

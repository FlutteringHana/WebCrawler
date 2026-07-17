# GenesCloud WebCrawler

一个用于批量扫描并下载 GenesCloud 文件的 Python 爬虫。脚本支持 BFS 目录遍历、异常重试、进度保存、断点续跑，并在下载完成后输出本地下载目录的树状结构。

## 功能

- 按远端目录结构保存下载文件
- 扫描目录时自动重试网络异常和 5xx 错误
- 下载失败后自动重新获取下载链接并重试
- 自动保存扫描状态到 `scan_state.json`
- 自动保存下载进度到 `download_progress.json`
- 自动记录异常到 `crawler_errors.jsonl`
- 下载完成后输出并保存目录树到 `download_tree.txt`

## 环境要求

- Python 3.10+
- requests

安装依赖：

```bash
pip install -r requirements.txt
```

## 配置

首次使用时复制配置模板：

```bash
copy config.example.json config.json
```

在 macOS / Linux 中使用：

```bash
cp config.example.json config.json
```

然后编辑 `config.json`：

```json
{
  "root_path": "data/user/your-username/work/",
  "headers": {
    "authorization": "Bearer YOUR_TOKEN_HERE"
  }
}
```

也可以不把 token 写进文件，改用环境变量：

```bash
set GENESCLOUD_AUTHORIZATION=Bearer YOUR_TOKEN_HERE
```

PowerShell：

```powershell
$env:GENESCLOUD_AUTHORIZATION="Bearer YOUR_TOKEN_HERE"
```

## 运行

```bash
python crawler.py
```

运行过程中会生成：

- `downloads/`：下载文件目录
- `scan_state.json`：扫描状态，用于断点续跑
- `download_progress.json`：下载进度
- `crawler_errors.jsonl`：异常日志
- `download_tree.txt`：下载目录树


## 主要配置项

| 配置项 | 说明 |
| --- | --- |
| `root_path` | GenesCloud 远端根目录 |
| `download_dir` | 本地下载目录 |
| `request_delay` | 每个文件下载后的等待秒数 |
| `scan_request_delay` | 每次目录扫描后的等待秒数 |
| `max_download_retries` | 单个文件下载失败后的最大重试次数 |
| `max_scan_retries` | 单个目录扫描失败后的最大重试次数 |
| `retry_delay` | 重试基础等待秒数，会按尝试次数递增 |
| `resume` | 是否从 `scan_state.json` 恢复扫描 |
| `preserve_remote_tree` | 是否保留远端目录结构 |

## 文件说明

- `crawler.py`：主入口，负责读取配置、扫描文件、下载文件和输出目录树
- `BFS.py`：BFS 目录扫描、扫描状态保存、扫描异常重试
- `download.py`：下载链接获取和文件流式下载
- `config_loader.py`：读取并合并 `config.json`
- `config.example.json`：可提交到仓库的配置模板

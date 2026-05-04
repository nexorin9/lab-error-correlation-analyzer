# LIS/PACS/RIS 报错传导链分析器

收集 HIS/LIS/PACS/RIS 报错日志，用滑动窗口 Pearson 互相关分析查找时间相关错误对，层次聚类生成「错误传导链」，输出根因清单和排查顺序，替代信息科逐条排查的人工工时。

## 功能特性

- **多格式日志解析**：支持文本日志（正则）、JSON Lines、syslog 三种格式
- **时间对齐**：滑动窗口切分，统一 UTC 时间戳
- **互相关分析**：Pearson 相关系数找出时间相关的错误类型对
- **传导链构建**：单链接层次聚类，生成根因→派生错误的树状结构
- **多端输出**：ASCII 树（CLI）、HTML 交互图（pyvis）、Markdown 报告、CSV 工单
- **假阳性警告**：识别单向相关、弱相关等需人工复核的情况
- **批量分析**：支持目录/glob 模式多文件合并分析

## 技术栈

- Python 3.10+
- numpy / scipy（互相关计算、层次聚类）
- click（CLI）
- pyvis（HTML 可视化）
- jinja2（模板渲染）
- pytest（测试）

## 目录结构

```
lab-error-correlation-analyzer/
├── .gitignore
├── .env.example
├── requirements.txt
├── pyproject.toml
├── README.md
├── buymeacoffee.png          # 打赏图片
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py               # 命令行入口
│   ├── tui.py               # 交互式 TUI
│   ├── config.py            # 配置管理
│   ├── logging_config.py    # 日志配置
│   ├── time_utils.py       # 时间戳处理
│   ├── event_store.py       # 事件存储
│   ├── correlation.py       # 互相关引擎
│   ├── chain_builder.py     # 传导链构建
│   ├── warning.py           # 假阳性警告
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base.py          # BaseParser 抽象类
│   │   ├── text_parser.py   # 文本日志解析
│   │   ├── json_parser.py   # JSON Lines 解析
│   │   ├── syslog_parser.py # syslog 解析
│   │   └── factory.py       # ParserFactory
│   ├── renderers/
│   │   ├── __init__.py
│   │   ├── ascii_renderer.py # ASCII 树输出
│   │   └── html_renderer.py  # HTML 可视化
│   └── reporters/
│       ├── __init__.py
│       ├── markdown_reporter.py  # Markdown 报告
│       ├── csv_reporter.py       # CSV 导出
│       └── workorder_reporter.py # 工单格式
├── templates/
│   └── chain_graph.html     # HTML 模板
├── data/
│   ├── sample_chain_log.txt     # 传导链示例
│   ├── sample_independent_log.txt  # 独立错误示例
│   └── sample_mixed_log.txt     # 混合场景
├── examples/
│   ├── run_analysis.sh     # Linux/Mac 运行脚本
│   └── run_analysis.bat     # Windows 批处理
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_text_parser.py
    ├── test_json_parser.py
    ├── test_syslog_parser.py
    ├── test_time_utils.py
    ├── test_event_store.py
    ├── test_correlation.py
    ├── test_chain_builder.py
    ├── test_ascii_renderer.py
    ├── test_csv_reporter.py
    └── test_warning.py
```

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 配置

```bash
cp .env.example .env
# 编辑 .env 配置日志目录、阈值、窗口大小等参数
```

### 运行分析

```bash
# 基本分析
python -m src.cli analyze data/sample_mixed_log.txt --threshold 0.7

# 导出 Markdown 报告
python -m src.cli export data/sample_mixed_log.txt --format markdown

# 导出 CSV（可直接导入工单系统）
python -m src.cli export data/sample_mixed_log.txt --format csv

# 启动本地 HTML 可视化服务
python -m src.cli serve data/sample_mixed_log.txt

# 交互式 TUI 模式
python -m src.cli tui

# 批量分析（目录或 glob 模式）
python -m src.cli analyze "data/*.txt" --threshold 0.6

# 复制排查路线图到剪贴板
python -m src.cli export data/sample_mixed_log.txt --format workorder --copy
```

### CLI 参数说明

| 参数 | 说明 |
|------|------|
| `analyze` | 分析日志文件，输出传导链 |
| `--threshold` | Pearson 相关系数阈值（默认 0.7） |
| `--window` | 滑动窗口大小（分钟，默认 5） |
| `export` | 导出分析结果 |
| `--format` | 导出格式：markdown / csv / html / workorder |
| `--copy` | 复制到剪贴板（仅 workorder 格式） |
| `serve` | 启动本地 HTTP 服务预览 HTML |
| `tui` | 交互式 TUI 模式 |

## 输出示例

### ASCII 树输出

```
传导链 #1（影响面评分: 847.3）
└── [根因] NETWORK_TIMEOUT:30s → 派生错误
    ├── LIS_CONN_ERROR（相关度 0.92，12次）
    └── PACS_RETRIEVE_FAIL（相关度 0.88，8次）

传导链 #2（影响面评分: 523.1）
└── [根因] DB_DEADLOCK:15s → 派生错误
    └── HIS_QUERY_TIMEOUT（相关度 0.79，5次）
```

### 假阳性警告

```
⚠️ 单向相关警告：A→B 相关（0.85）但 B→A 不相关（0.12）
  提示：可能是因果关系，但也可能是共同原因导致，建议优先排查 A

⚠️ 弱相关警告：相关系数 0.68 在阈值 0.7 附近
  提示：建议人工复核，该错误对可能无实际关联
```

## 开发

```bash
# 运行测试
pytest -v

# 运行测试并查看覆盖率
pytest --cov=src --cov-report=term-missing

# 生成基准测试数据
python data/generate_synthetic.py
```

## 已知局限性

- **互相关 ≠ 因果**：Pearson 相关仅表示时间相关性，不代表因果关系，最终根因需人工确认
- **阈值需调优**：不同系统的错误频率不同，建议根据实际数据调整 threshold 参数
- **数据质量依赖**：若日志时间戳不准确，互相关分析结果会受影响

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAUqvbWW92zabJdCmN3CSwpsVM6sd` |
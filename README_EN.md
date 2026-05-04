# LIS/PACS/RIS Error Propagation Chain Analyzer

Collects error logs from HIS/LIS/PACS/RIS, uses sliding-window Pearson cross-correlation analysis to discover time-correlated error pairs, generates hierarchical "error propagation chains", and outputs root cause lists with investigation order — replacing the manual work of IT department staff checking errors one by one.

## Features

- **Multi-format log parsing**: Supports plain text logs (regex), JSON Lines, and syslog formats
- **Time alignment**: Sliding window segmentation, unified UTC timestamps
- **Cross-correlation analysis**: Pearson correlation coefficient to identify time-correlated error type pairs
- **Propagation chain construction**: Single-link hierarchical clustering to generate tree structures of root cause → derived errors
- **Multi-format output**: ASCII tree (CLI), HTML interactive graph (pyvis), Markdown report, CSV work order
- **False positive warnings**: Identifies one-way correlations, weak correlations, and other cases requiring manual review
- **Batch analysis**: Supports directory/glob pattern for multi-file merged analysis

## Tech Stack

- Python 3.10+
- numpy / scipy (cross-correlation calculation, hierarchical clustering)
- click (CLI)
- pyvis (HTML visualization)
- jinja2 (template rendering)
- pytest (testing)

## Directory Structure

```
lab-error-correlation-analyzer/
├── .gitignore
├── .env.example
├── requirements.txt
├── pyproject.toml
├── README.md
├── buymeacoffee.png          # Donation image
├── src/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py               # CLI entry point
│   ├── tui.py               # Interactive TUI
│   ├── config.py            # Configuration management
│   ├── logging_config.py    # Logging configuration
│   ├── time_utils.py       # Timestamp handling
│   ├── event_store.py       # Event storage
│   ├── correlation.py       # Cross-correlation engine
│   ├── chain_builder.py     # Propagation chain builder
│   ├── warning.py           # False positive warnings
│   ├── parsers/
│   │   ├── __init__.py
│   │   ├── base.py          # BaseParser abstract class
│   │   ├── text_parser.py   # Plain text log parser
│   │   ├── json_parser.py   # JSON Lines parser
│   │   ├── syslog_parser.py # syslog parser
│   │   └── factory.py       # ParserFactory
│   ├── renderers/
│   │   ├── __init__.py
│   │   ├── ascii_renderer.py # ASCII tree output
│   │   └── html_renderer.py  # HTML visualization
│   └── reporters/
│       ├── __init__.py
│       ├── markdown_reporter.py  # Markdown report
│       ├── csv_reporter.py       # CSV export
│       └── workorder_reporter.py # Work order format
├── templates/
│   └── chain_graph.html     # HTML template
├── data/
│   ├── sample_chain_log.txt     # Propagation chain example
│   ├── sample_independent_log.txt  # Independent errors example
│   └── sample_mixed_log.txt     # Mixed scenario
├── examples/
│   ├── run_analysis.sh     # Linux/Mac run script
│   └── run_analysis.bat     # Windows batch file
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

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Configuration

```bash
cp .env.example .env
# Edit .env to configure log directory, thresholds, window size, etc.
```

### Run Analysis

```bash
# Basic analysis
python -m src.cli analyze data/sample_mixed_log.txt --threshold 0.7

# Export Markdown report
python -m src.cli export data/sample_mixed_log.txt --format markdown

# Export CSV (can be imported directly into work order system)
python -m src.cli export data/sample_mixed_log.txt --format csv

# Start local HTML visualization server
python -m src.cli serve data/sample_mixed_log.txt

# Interactive TUI mode
python -m src.cli tui

# Batch analysis (directory or glob pattern)
python -m src.cli analyze "data/*.txt" --threshold 0.6

# Copy investigation roadmap to clipboard
python -m src.cli export data/sample_mixed_log.txt --format workorder --copy
```

### CLI Parameters

| Parameter | Description |
|------|------|
| `analyze` | Analyze log file, output propagation chain |
| `--threshold` | Pearson correlation coefficient threshold (default 0.7) |
| `--window` | Sliding window size in minutes (default 5) |
| `export` | Export analysis results |
| `--format` | Export format: markdown / csv / html / workorder |
| `--copy` | Copy to clipboard (workorder format only) |
| `serve` | Start local HTTP server to preview HTML |
| `tui` | Interactive TUI mode |

## Output Examples

### ASCII Tree Output

```
Propagation Chain #1 (Impact Score: 847.3)
└── [Root Cause] NETWORK_TIMEOUT:30s → Derived Errors
    ├── LIS_CONN_ERROR (Correlation 0.92, 12 occurrences)
    └── PACS_RETRIEVE_FAIL (Correlation 0.88, 8 occurrences)

Propagation Chain #2 (Impact Score: 523.1)
└── [Root Cause] DB_DEADLOCK:15s → Derived Errors
    └── HIS_QUERY_TIMEOUT (Correlation 0.79, 5 occurrences)
```

### False Positive Warnings

```
⚠️ One-way Correlation Warning: A→B correlated (0.85) but B→A not correlated (0.12)
  Hint: May be causal relationship, but could also be caused by a common source — investigate A first

⚠️ Weak Correlation Warning: Correlation coefficient 0.68 near threshold 0.7
  Hint: Manual review recommended — this error pair may have no actual connection
```

## Development

```bash
# Run tests
pytest -v

# Run tests with coverage
pytest --cov=src --cov-report=term-missing

# Generate benchmark test data
python data/generate_synthetic.py
```

## Known Limitations

- **Cross-correlation ≠ Causality**: Pearson correlation only indicates temporal correlation, not causation — final root cause requires manual confirmation
- **Threshold tuning required**: Error frequencies vary across systems — adjust threshold parameter based on actual data
- **Data quality dependent**: If log timestamps are inaccurate, cross-correlation analysis results will be affected
# ScenicAtlas 数据处理

Excel 景区数据批量读取、DeepSeek 补全和 JSON 批量落盘工具。

## 文件结构

- `main.py`: 命令行入口，只负责串联流程
- `scenic_pipeline\scenic_api.py`: DeepSeek 调用、并发、限速、token 统计
- `scenic_pipeline\scenic_io.py`: `.env` 读取、Excel 扫描、批次切分、原子写盘、文件锁、dry-run 预览
- `scenic_pipeline\scenic_prompts.py`: 单条和批量 prompt
- `scenic_pipeline\scenic_schema.py`: 输出 schema、归一化、清洗和 token 统计结构

## 默认输入输出

- 输入 Excel 默认路径: 仓库根目录下的 `4e3502fa3f1a4eb789125de752035fea.xlsx`（即 `Data_processing/` 的上一级）；可用环境变量 `SCENIC_INPUT` 或 `--input` 覆盖
- 默认输出 JSON: `outputs\scenic.json`

## 环境变量

复制 `.env.example` 为 `.env`，至少配置:

```env
DEEPSEEK_API_KEY=your_deepseek_api_key_here
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_BASE_URL=https://api.deepseek.com
BAIDU_AK=your_baidu_geocoding_ak_here
BAIDU_QPS=3
```

## 常用命令

### 预检

只扫描 Excel、切批次、预估调用次数和耗时，不发起接口请求:

```bash
python main.py --dry-run
```

### 批量处理

推荐默认批量模式:

```bash
python main.py --submit-mode batch --batch-size 10 --workers 4 --min-request-interval 0.8
```

### 断点续跑

```bash
python main.py --resume --flush-every-batch
```

### 自测

快速检查 `.env`、Excel 扫描、dry-run 和 schema 清洗是否正常:

```bash
python scenic_pipeline\smoke_test.py
```

## 参数说明

- `--submit-mode`: `single`、`batch`、`all`
- `--batch-size`: 每批处理数量
- `--workers`: 批次并发数
- `--min-request-interval`: 两次 API 请求之间最小间隔秒数
- `--dry-run`: 仅预览，不请求接口
- `--resume`: 跳过已有输出文件里已经处理过的 `id`
- `--flush-every-batch`: 每批结束后原子写盘

经纬度会优先通过百度地理编码回填，模型不再负责经纬度判断。百度地理编码默认按 `3 次/秒` 节流，可通过 `BAIDU_QPS` 调整。地理编码结果会写入 `cache\geo_cache.json`，后续重跑同名景区会直接命中缓存。

自测脚本同样支持:

- `--input`
- `--sheet`
- `--limit`
- `--batch-size`
- `--submit-mode`
- `--workers`
- `--min-request-interval`

## 输出说明

输出文件是一个 JSON 数组，每条记录包含:

- 基础字段: `id`、`name`、`city`、`level`、`province`
- 补全字段: `tags`、`summary`、`playTime`、`bestSeason`、`suitableFor`、`reason`、`address`、`lng`、`lat`、`ticketPrice`、`openingHours`
- 元信息: `dataConfidence`、`dataSource`

运行结束后会打印:

- token 统计
- 输出路径

## 维护建议

- prompt 改动放 `scenic_pipeline\scenic_prompts.py`
- schema 和清洗逻辑放 `scenic_pipeline\scenic_schema.py`
- IO、恢复、预览放 `scenic_pipeline\scenic_io.py`
- API、限速、并发放 `scenic_pipeline\scenic_api.py`

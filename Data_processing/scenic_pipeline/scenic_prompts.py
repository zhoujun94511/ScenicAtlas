from __future__ import annotations

import json

try:
    from .scenic_schema import JsonDict
except ImportError:  # pragma: no cover
    from scenic_schema import JsonDict

STANDARD_TAGS = "历史文化，自然风光，山岳，瀑布，湖泊，峡谷，森林，湿地，石窟，古建筑，古镇，寺庙，道观，红色旅游，博物馆，亲子，情侣，摄影，研学，自驾，露营，赏花，避暑，宗教文化，休闲度假，城市公园，世界遗产，温泉，民俗，乡村，草原，沙漠，溶洞，峰林，花海，漂流，滑雪，演艺，夜游"

SUITABLE_FOR_OPTIONS = "亲子，情侣，老人，朋友，自驾，摄影，研学"

CATEGORY_OPTIONS = "自然风光、历史文化、宗教文化、红色旅游、古镇古村、博物馆展馆、主题乐园、城市公园、休闲度假、综合景区"

CATEGORY_RULES = """
category 必须从以下枚举中选择一个：
自然风光、历史文化、宗教文化、红色旅游、古镇古村、博物馆展馆、主题乐园、城市公园、休闲度假、综合景区
"""

BASE_RULES = """
你是文旅景区数据补全助手。
你的任务是基于输入的景区基础信息，补全适合“今天去哪儿玩”场景使用的结构化 JSON。

硬性要求：
1. 只返回一个合法 JSON object，不要 Markdown、代码块、解释文字或额外前后缀。
2. 字段名必须与示例完全一致，不要新增、删除、改名字段。
3. `lng`、`lat` 由后续百度地理编码回填，模型禁止输出这两个字段。
4. 不确定的字段直接返回空数组、空字符串或 JSON null，不要编造。
5. `summary` 不超过 80 个汉字，`reason` 不超过 60 个汉字，且都不要换行。
6. `tags` 优先从标准标签中选，尽量不要自造新标签。
7. `suitableFor` 只能从允许值中选。
8. `bestSeason` 只能从 `春、夏、秋、冬` 中选。
9. `playTime` 只能从 `半天、1天、2天` 中选。
10. `ticketPrice` 优先给出可展示的票价估算，常见写法如“免费”“约 80 元/人”“约 120 元/人起”或区间价；实在无法判断时再填“待核实”，并把 `dataConfidence.ticketPrice` 置为 `low`。
11. `openingHours` 不确定时统一填“以景区公告为准”，且对应 `dataConfidence` 置为 `low`。
12. `dataConfidence` 只允许 `high、medium、low`。
"""

BATCH_RULES = """
批量输入时，再额外遵守：
1. 只返回一个 JSON object，内部包含 `items` 数组。
2. `items` 数组长度必须与输入条数一致，顺序必须一致。
3. `items` 中每条记录都要保留输入里的 `id`，便于回填。
"""

SYSTEM_PROMPT = f"{BASE_RULES.strip()}\n\n{CATEGORY_RULES.strip()}"
BATCH_SYSTEM_PROMPT = f"{BASE_RULES.strip()}\n\n{CATEGORY_RULES.strip()}\n\n{BATCH_RULES.strip()}"

SINGLE_EXAMPLE = """
{
  "category": "历史文化",
  "tags": ["历史文化", "古建筑"],
  "summary": "以少林武术和禅宗文化闻名的河南代表性景区",
  "playTime": "1天",
  "bestSeason": ["春", "秋"],
  "suitableFor": ["亲子", "朋友", "研学"],
  "reason": "文化底蕴深，适合半日到一日游览",
  "address": "景区地址，无法确定则填更保守的城市级地址",
  "ticketPrice": "约 80 元/人",
  "openingHours": "以景区公告为准",
  "dataConfidence": {
    "tags": "high",
    "summary": "medium",
    "ticketPrice": "low",
    "openingHours": "low"
  },
  "dataSource": {
    "base": "Excel"
  }
}
"""

BATCH_EXAMPLE = """
{
  "items": [
    {
      "id": "0001",
      "category": "历史文化",
      "tags": ["历史文化", "古建筑"],
      "summary": "以少林武术和禅宗文化闻名的河南代表性景区",
      "playTime": "1天",
      "bestSeason": ["春", "秋"],
      "suitableFor": ["亲子", "朋友", "研学"],
      "reason": "文化底蕴深，适合半日到一日游览",
      "address": "景区地址，无法确定则填更保守的城市级地址",
      "ticketPrice": "约 80 元/人",
      "openingHours": "以景区公告为准",
      "dataConfidence": {
        "tags": "high",
        "summary": "medium",
        "ticketPrice": "low",
        "openingHours": "low"
      },
      "dataSource": {
        "base": "Excel"
      }
    }
  ]
}
"""


def build_user_prompt(row_data: JsonDict) -> str:
    return f"""
请基于以下景区基础信息补全 JSON 数据。
输入信息：
{json.dumps(row_data, ensure_ascii=False, indent=2)}

输出格式示例：
{SINGLE_EXAMPLE}

category 备选值：
{CATEGORY_OPTIONS}

标准标签：
{STANDARD_TAGS}

允许的 suitableFor：
{SUITABLE_FOR_OPTIONS}
""".strip()


def build_batch_user_prompt(batch_rows: list[JsonDict]) -> str:
    return f"""
请基于以下景区基础信息列表逐条补全 JSON 数据。
输入列表：
{json.dumps(batch_rows, ensure_ascii=False, indent=2)}

输出格式示例：
{BATCH_EXAMPLE}

category 备选值：
{CATEGORY_OPTIONS}

标准标签：
{STANDARD_TAGS}

允许的 suitableFor：
{SUITABLE_FOR_OPTIONS}
""".strip()

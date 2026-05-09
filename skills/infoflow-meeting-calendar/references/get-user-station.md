# get-user-station — 查询参会人工位信息

**核心用途**：查询用户工位号，解析楼宇和楼层，为 `query-room` 智能推荐提供数据。

[必读] 调用 `query-room` 前必须先调用本工具查询组织者工位。严禁在未调用本工具的情况下直接询问用户楼宇。

## [必填] 参数

| 参数 | 必填 | 格式 | 来源 |
|-----|------|------|------|
| `usernames` | 是 | 逗号分隔的用户名列表 | 邮箱前缀（如 zhangsan） |
| `username` | 否 | 邮箱前缀 | 当前操作用户（用于读取 ugate-token 缓存，未提供则取第一个查询用户名） |
| `token` | 否 | ugate-token | 未提供则从缓存读取 |

```bash
python3 scripts/get_user_station.py --usernames "zhangsan,lisi"
```

## 返回示例

```json
{
  "success": true,
  "count": 2,
  "participants": [
    {
      "username": "zhangsan",
      "name": "张三",
      "station_number": "BD-F2-AE-167",
      "success": true,
      "station_parsed": {
        "building_code": "BD",
        "building": "百度大厦",
        "floor": 2,
        "raw": "BD-F2-AE-167"
      }
    }
  ]
}
```

**工位号格式**：`{楼宇代码}-F{楼层}-{区域}-{工位编号}`

## 楼宇代码映射

| 代码 | 楼宇名称 |
|------|----------|
| BD | 百度大厦 |
| K1~K5 | 科技园1~5号楼 |
| PH | 鹏寰大厦 |
| KK | 奎科大厦 |
| FZ | 方舟大厦 |
| DT | 电通大厦 |
| SY | 上研大厦 |
| SZ | 深研国际大厦 |

## 输出模板

无（本工具结果由 AI 内部使用，不直接展示给用户）

**工位未找到**（`station_parsed` 为 null 时输出）：

```
未获取到您的工位信息，您希望在哪个楼宇预订会议室？

1. 百度大厦
2. 科技园1号楼(K1)
3. 科技园2号楼(K2)
4. 科技园3号楼(K3)
5. 科技园4号楼(K4)
6. 科技园5号楼(K5)
7. 科技园6号楼(K6)
8. 奎科大厦
9. 鹏寰大厦
10. 方舟大厦
11. 上研大厦
12. 深研国际大厦

可以回复我对应的序号（例如：1），若未推荐需要的楼宇可以直接告诉我楼宇名称。
```

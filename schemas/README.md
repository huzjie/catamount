# JSON Schema

配置与运行时产物的机器可校验 schema。用它们做编辑器补全、CI 校验、外部工具集成。

| Schema | 校验对象 |
|---|---|
| [config.schema.json](config.schema.json) | `config.yaml` 的完整结构 |
| [server.schema.json](server.schema.json) | 单台 MCP server 的声明 |
| [catalog.schema.json](catalog.schema.json) | `catalog --stats --json` 的输出 |
| [node.schema.json](node.schema.json) | 单个 catalog 节点的序列化形态 |
| [event.schema.json](event.schema.json) | obs 事件流的单行 |
| [snapshot.schema.json](snapshot.schema.json) | 快照文件的元数据头 |
| [tool.schema.json](tool.schema.json) | MCP tool 描述（对齐 MCP 规范） |
| [resource.schema.json](resource.schema.json) | MCP resource 描述 |
| [eval-report.schema.json](eval-report.schema.json) | `eval --json` 的报告 |
| [bench-report.schema.json](bench-report.schema.json) | `bench --json` 的报告 |

## 用法

在 `config.yaml` 顶部加一行就能让编辑器补全：

```yaml
# yaml-language-server: $schema=./schemas/config.schema.json
```

CI 里校验：

```bash
python -m catamount --config config.yaml config --validate
catamount --config config.yaml config --schema-check   # 走 JSON Schema
```

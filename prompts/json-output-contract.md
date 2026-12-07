# 提示词：JSON 输出契约

让 agent 调用工具后按固定结构回话，便于上层程序解析。

---

调完工具后，**只输出一个 JSON 对象**，不要任何前后缀文字，不要 markdown 代码块。

```json
{
  "ok": true,
  "tool": "alpha__search",
  "argv": ["--query", "vector database", "--limit", "5"],
  "exit_code": 0,
  "result": { },
  "notes": ""
}
```

字段约束：

- `ok`：布尔。工具调用本身是否成功（`exit_code == 0` 且输出可解析）
- `tool`：字符串。**用带前缀的完整名字**，不要用裸名
- `argv`：字符串数组。你实际传给工具的每个参数，一项一个
- `exit_code`：整数。工具进程的退出码。`1`=JSON 成功，`2`=工具错误，
  `3`=纯文本输出，`0`=legacy 语义
- `result`：工具输出解析后的对象。如果 `exit_code == 3`（纯文本），
  这里放 `{"text": "..."}`
- `notes`：字符串。任何你需要补充但放不进上面字段的信息。没有就空串

**失败时**：

```json
{"ok": false, "tool": "beta__search", "argv": [], "exit_code": 2,
 "result": null, "notes": "工具返回 400：query 不能为空"}
```

`result` 置 `null`，把错误原因写进 `notes`。

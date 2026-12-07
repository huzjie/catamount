# 搜索策略手册

工具多的时候怎么找。这是给"要在 200 个工具里找到对的 3 个"的场景。

---

## 原则：先收敛，再展开

不要 `ls tools/` 之后逐个 `--help`。40 个工具逐个看是 40 次调用。

**先按名字收敛到 3~5 个，再看参数。**

## 三种收敛手段

### 1. 按名字 grep

```bash
ls tools/ | grep -i page
ls tools/ | grep -iE "search|query|find"
```

名字是最强的信号。`fetch_page`、`crawl_site`、`get_html` 都跟"取网页"有关。

### 2. 按资源反查

如果 `resources/` 里有 API 文档，先 grep 文档：

```bash
grep -ril "endpoint" resources/ | head
```

文档里常常直接写着"用 xxx 工具"。

### 3. 按技能

```bash
ls skills/
grep -l "fetch\|retrieve" skills/*/SKILL.md
```

技能文件是为"怎么用这套工具"写的，比工具 description 更有上下文。

## 一个具体的例子

任务："把这个网页的正文抓下来，转成 markdown"

```bash
# 1. 收敛
ls tools/ | grep -iE "page|html|fetch|markdown"
# fetch_page
# html_to_md

# 2. 看参数（只两个，不是 40 个）
./tools/fetch_page --help
./tools/html_to_md --help

# 3. 串起来
./tools/fetch_page --url=https://example.com > /tmp/page.html
./tools/html_to_md --input=/tmp/page.html
```

总共 4 次调用。如果逐个 `--help` 看 40 个工具，是 40+ 次。

## 反模式

**反模式 1：先 `--help` 全部。** 40 次调用换 3 条有用信息。

**反模式 2：只看第一个匹配。** `grep page` 命中 `fetch_page` 就停了，
可能还有 `pagination_helper` 更合适。至少看完全部命中。

**反模式 3：忽略 `resources/`。** 很多服务器把 API 文档放在资源里，
读一段文档比试错 5 次便宜。

**反模式 4：不看 `skills/`。** 技能文件常常直接写着"标准流程是 1→2→3"。

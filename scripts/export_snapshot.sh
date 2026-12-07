
#!/usr/bin/env bash
# 把挂载结果导出成静态文件树，并校验 digest。
#
#   bash scripts/export_snapshot.sh [config] [out]
#
# 产物：out/ 下是真实文件，另有一个 digest.txt 记录每个文件的哈希。
# 用途：把"需要服务器才能查的东西"变成"离线也能查的快照"。

set -euo pipefail

PY="${PY:-python}"
CFG="${1:-config.yaml}"
OUT="${2:-./artifacts/tree}"

echo "挂载并导出：$CFG -> $OUT"
"$PY" -m catamount export --config "$CFG" --out "$OUT"

echo
echo "文件数：$(find "$OUT" -type f | wc -l | tr -d ' ')"
echo "目录数：$(find "$OUT" -type d | wc -l | tr -d ' ')"
echo
echo "前 10 个文件："
find "$OUT" -type f | head -10 | sed "s|^$OUT/|  |"

echo
echo "校验 digest："
"$PY" -m catamount export --config "$CFG" --out "$OUT" --verify
echo "OK"

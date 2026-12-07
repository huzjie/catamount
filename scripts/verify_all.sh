
#!/usr/bin/env bash
# 一键全流程验证。CI 跑的就是这些。
#
#   bash scripts/verify_all.sh
#
# 退出码：0 = 全绿，1 = 有失败项。

set -uo pipefail

PY="${PY:-python}"
CFG="${CFG:-config.yaml}"
FAIL=0

step() {
    printf '\n\033[1m=== %s ===\033[0m\n' "$1"
}

run() {
    if "$@"; then
        printf '  \033[32mOK\033[0m  %s\n' "$*"
    else
        printf '  \033[31mFAIL\033[0m %s\n' "$*"
        FAIL=1
    fi
}

step "1/6 语法检查"
run $PY -m compileall -q catamount

step "2/6 导入冒烟"
run $PY -c "import catamount; print('  version', catamount.__version__)"

step "3/6 doctor"
run $PY -m catamount doctor --config "$CFG"

step "4/6 预设配置全部可加载"
for f in configs/*.yaml; do
    run $PY -m catamount --config "$f" config --validate
done

step "5/6 eval 全部套件"
for s in smoke core naming runtime; do
    out=$($PY -m catamount eval --suite "$s" 2>&1 | tail -1)
    if echo "$out" | grep -qE "通过 ([0-9]+)/\1"; then
        printf '  \033[32mOK\033[0m  %-8s %s\n' "$s" "$out"
    else
        printf '  \033[31mFAIL\033[0m %-8s %s\n' "$s" "$out"
        FAIL=1
    fi
done

step "6/6 bench 4 套件"
run $PY -m catamount bench --suites small,wide,deep,collide

printf '\n'
if [ "$FAIL" -eq 0 ]; then
    printf '\033[32m全部通过\033[0m\n'
else
    printf '\033[31m有失败项，见上\033[0m\n'
fi
exit "$FAIL"

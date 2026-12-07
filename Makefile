# -*- coding: utf-8 -*-

.PHONY: help doctor eval bench test compile clean mount export demo lint

PY ?= python
CFG ?= config.yaml

help:
	@echo "catamount — 常用目标"
	@echo ""
	@echo "  make doctor     自检 10 项"
	@echo "  make eval       跑 core 评测（10 个任务）"
	@echo "  make eval-all   跑全部 4 个套件"
	@echo "  make bench      跑 4 套基准"
	@echo "  make compile    compileall 语法检查"
	@echo "  make mount      挂载内置 fixture 并列出根目录"
	@echo "  make export     导出成真实文件到 ./artifacts/tree"
	@echo "  make demo       一键演示（doctor + mount + ls + tool-run）"
	@echo "  make clean      清理 __pycache__ / mnt / artifacts"

doctor:
	$(PY) -m catamount doctor --config $(CFG)

eval:
	$(PY) -m catamount eval --suite core

eval-all:
	@for s in smoke core naming runtime; do \
		echo "--- $$s ---"; \
		$(PY) -m catamount eval --suite $$s; \
	done

bench:
	$(PY) -m catamount bench --suites small,wide,deep,collide

compile:
	$(PY) -m compileall -q catamount && echo "compileall OK"

mount:
	$(PY) -m catamount mount --config $(CFG)
	$(PY) -m catamount ls --config $(CFG) /

export:
	$(PY) -m catamount export --config $(CFG) --out ./artifacts/tree

demo:
	$(PY) -m catamount doctor --config $(CFG)
	$(PY) -m catamount mount --config $(CFG)
	$(PY) -m catamount ls --config $(CFG) /
	$(PY) -m catamount cat --config $(CFG) tools/fetch_page

clean:
	$(PY) -c "import os,shutil;[shutil.rmtree(os.path.join(r,d),True) for r,ds,_ in os.walk('.') for d in ds if d=='__pycache__']"
	$(PY) -c "import shutil;[shutil.rmtree(p,True) for p in ('mnt','artifacts')]"
	@echo "cleaned"

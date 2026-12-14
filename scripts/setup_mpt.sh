#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
git submodule update --init --recursive vendor/MoneyPrinterTurbo
expected=7f2ab08431a6c2c867852418a40554f37c1830f5
test "$(git -C vendor/MoneyPrinterTurbo rev-parse HEAD)" = "$expected"
python3.11 -m venv .venv-mpt
.venv-mpt/bin/python -m pip install --upgrade pip
.venv-mpt/bin/python -m pip install -r vendor/MoneyPrinterTurbo/requirements.txt
echo "Stock engine dependencies installed. Configure stock API key."

@echo off
chcp 65001 >nul
title ÉIDOLON LAB — Agente Operativo de Telegram
cd /d "%~dp0"
echo ================================================================================
echo 🏛️  ÉIDOLON LAB ∃ — Verificando dependencias e iniciando Bot de Telegram...
echo ================================================================================
python -m pip install -q -r requirements.txt
python bot_eidolon.py
pause

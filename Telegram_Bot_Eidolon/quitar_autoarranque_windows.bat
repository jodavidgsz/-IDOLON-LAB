@echo off
chcp 65001 >nul
title ÉIDOLON LAB — Quitar Autoarranque en Windows
set "SHORTCUT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Eidolon_Bot_Telegram.lnk"

if exist "%SHORTCUT%" (
    del /f /q "%SHORTCUT%"
    echo ✅ Acceso directo de autoarranque eliminado correctamente.
) else (
    echo ℹ️ No había ningún acceso directo de autoarranque instalado.
)
pause

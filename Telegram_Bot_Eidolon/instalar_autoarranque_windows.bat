@echo off
chcp 65001 >nul
title ÉIDOLON LAB — Instalar Autoarranque en Windows
set "SCRIPT_DIR=%~dp0"
set "VBS_PATH=%SCRIPT_DIR%iniciar_bot_silencioso.vbs"
set "STARTUP_DIR=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
set "SHORTCUT=%STARTUP_DIR%\Eidolon_Bot_Telegram.lnk"

powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('%SHORTCUT%'); $s.TargetPath = 'wscript.exe'; $s.Arguments = '\"%VBS_PATH%\"'; $s.WorkingDirectory = '%SCRIPT_DIR%'; $s.Description = 'Agente Operativo de Telegram - Eidolon Lab'; $s.Save()"

echo ================================================================================
echo ✅ Autoarranque de Windows configurado:
echo    %SHORTCUT%
echo.
echo Cada vez que enciendas e inicies sesión en tu PC, el bot arrancará en silencio.
echo Los registros quedan guardados en: Telegram_Bot_Eidolon\bot_eidolon.log
echo ================================================================================
pause

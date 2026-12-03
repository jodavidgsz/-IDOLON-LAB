Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
botDir = fso.GetParentFolderName(WScript.ScriptFullName)
WshShell.CurrentDirectory = botDir
WshShell.Run "pythonw.exe """ & botDir & "\bot_eidolon.py""", 0, False

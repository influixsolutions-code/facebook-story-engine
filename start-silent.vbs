' Starts Story Engine with no console window and opens the browser.
' The first time, it runs run.bat once so the setup is visible.
Option Explicit
Dim sh, fso, base, pyw
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
pyw = base & "\.venv\Scripts\pythonw.exe"

If Not fso.FileExists(pyw) Then
    MsgBox "First run: double-click run.bat once to set things up.", 64, "Story Engine"
    WScript.Quit
End If

sh.CurrentDirectory = base
sh.Run Chr(34) & pyw & Chr(34) & " " & Chr(34) & base & "\app.py" & Chr(34), 0, False

' Steam Review Downloader — silent launcher
' Double-click this file to open the GUI with no console window.
'
' Uses pythonw.exe (the no-console Python runtime bundled with your Python
' installation) so nothing flashes on screen.
'
' If you ever move your Python installation, update PYTHONW_PATH below.

Dim fso, shell, scriptDir, pythonw, script, cmd

PYTHONW_PATH = "C:\Users\Bhavil\miniconda3\pythonw.exe"

Set fso   = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

' Run from the folder this .vbs lives in, so ui.py can find steam_reviews.py
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
script    = scriptDir & "\ui.py"

' Verify both files exist before trying to launch
If Not fso.FileExists(PYTHONW_PATH) Then
    MsgBox "Could not find pythonw.exe at:" & vbCrLf & PYTHONW_PATH & vbCrLf & vbCrLf & _
           "Open 'Steam Review Downloader.vbs' in a text editor and update PYTHONW_PATH.", _
           vbExclamation, "Steam Review Downloader"
    WScript.Quit 1
End If

If Not fso.FileExists(script) Then
    MsgBox "Could not find ui.py in:" & vbCrLf & scriptDir, _
           vbExclamation, "Steam Review Downloader"
    WScript.Quit 1
End If

shell.CurrentDirectory = scriptDir
cmd = """" & PYTHONW_PATH & """ """ & script & """"

' 0 = hidden window, False = don't wait
shell.Run cmd, 0, False

Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

projectRoot = fso.GetParentFolderName(WScript.ScriptFullName)
launcherPath = fso.BuildPath(projectRoot, "start_holyhub_electron.bat")
bootstrapPath = fso.BuildPath(projectRoot, "bootstrap.ps1")

shell.CurrentDirectory = projectRoot

If fso.FileExists(launcherPath) Then
    shell.Run """" & launcherPath & """", 0, False
Else
    shell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & bootstrapPath & """", 1, False
End If

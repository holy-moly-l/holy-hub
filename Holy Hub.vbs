Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

projectRoot = fso.GetParentFolderName(WScript.ScriptFullName)
pythonwExe = fso.BuildPath(projectRoot, ".venv\Scripts\pythonw.exe")
guiPath = fso.BuildPath(projectRoot, "gui.py")
bootstrapPath = fso.BuildPath(projectRoot, "bootstrap.ps1")
modelPath = fso.BuildPath(projectRoot, "models\vosk-model-small-ru-0.22")

shell.CurrentDirectory = projectRoot

If fso.FileExists(pythonwExe) And fso.FolderExists(modelPath) Then
    shell.Run """" & pythonwExe & """ """ & guiPath & """", 0, False
Else
    shell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & bootstrapPath & """", 1, False
End If

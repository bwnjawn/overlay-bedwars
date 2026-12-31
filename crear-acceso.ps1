# Pone "Overlay BedWars" en el escritorio. Se puede ejecutar de nuevo si mueves la carpeta.
$ErrorActionPreference = "Stop"
$escritorio = [Environment]::GetFolderPath('Desktop')
$acceso = (New-Object -ComObject WScript.Shell).CreateShortcut("$escritorio\Overlay BedWars.lnk")
$acceso.TargetPath = "$PSScriptRoot\.venv\Scripts\pythonw.exe"
$acceso.Arguments = '-m overlay'
$acceso.WorkingDirectory = $PSScriptRoot
$acceso.IconLocation = "$PSScriptRoot\overlay\isla.ico"
$acceso.Save()
Write-Output "Listo: $escritorio\Overlay BedWars.lnk"

$ErrorActionPreference = 'Continue'
$os = Get-CimInstance Win32_OperatingSystem
$cpu = @(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors)
$ram = Get-CimInstance Win32_ComputerSystem
$gpu = @(Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion)
$disks = @(Get-PSDrive -PSProvider FileSystem | Where-Object {$null -ne $_.Free} | Select-Object Name,Used,Free)
$nvidia = $null
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    $nvidia = @(nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,temperature.gpu --format=csv,noheader,nounits)
}
$ollama = $null
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    $ollama = @{version=(@(ollama --version 2>&1) | ForEach-Object {"$_"}) -join ' '; installed=@(ollama list); running=@(ollama ps)}
}
[ordered]@{schema_version='1.0';os=@{name=$os.Caption;version=$os.Version;architecture=$os.OSArchitecture};cpu=$cpu;ram_bytes=$ram.TotalPhysicalMemory;available_ram_bytes=([long]$os.FreePhysicalMemory * 1024);gpu=$gpu;nvidia_csv=$nvidia;disks=$disks;ollama=$ollama} | ConvertTo-Json -Depth 6

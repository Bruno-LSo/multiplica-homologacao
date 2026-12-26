# ferramentas/na_vez.ps1
# Roda um comando só quando não há outro navegador de teste em uso, há 3 GB livres e 5 GB de memória confirmada livre
# (sem ela o Windows recusa memória e o Chromium cai com "Page crashed"). 1 coisa pesada por vez.
# Navegador esquecido (o processo que o abriu já terminou) não conta como em uso; ele não é encerrado aqui.
# Desiste em 1 minuto e diz o motivo, para quem chamou decidir. Uso: powershell -File ferramentas/na_vez.ps1 py -3.12 ferramentas/conferir.py navegacao
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Comando)

$limite = (Get-Date).AddSeconds(60)
while ($true) {
    $todos = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, Name, CommandLine, CreationDate)
    $porId = @{}
    foreach ($p in $todos) { $porId[[int]$p.ProcessId] = $p }
    $raizes = @($todos | Where-Object { $_.Name -in 'chrome.exe', 'chrome-headless-shell.exe' -and $_.CommandLine -match 'playwright' -and $_.CommandLine -notmatch '--type=' })
    $emUso = @($raizes | Where-Object { $pai = $porId[[int]$_.ParentProcessId]; $pai -and $pai.CreationDate -le $_.CreationDate }).Count
    $so = Get-CimInstance Win32_OperatingSystem
    $livre = $so.FreePhysicalMemory / 1MB
    $confirmada = $so.FreeVirtualMemory / 1MB
    if ($emUso -eq 0 -and $livre -ge 3 -and $confirmada -ge 5) { break }
    if ((Get-Date) -gt $limite) { Write-Output ("Sem vez: {0} navegadores em uso, {1:N1} GB livres, {2:N1} GB de confirmada livre." -f $emUso, $livre, $confirmada); exit 2 }
    Start-Sleep -Seconds 10
}
Write-Output ("{0:HH:mm:ss} na vez: {1} navegadores esquecidos, {2:N1} GB livres, {3:N1} GB de confirmada livre" -f (Get-Date), $raizes.Count, $livre, $confirmada)
& $Comando[0] $Comando[1..($Comando.Length - 1)]
exit $LASTEXITCODE

# ferramentas/na_vez.ps1
# Roda um comando só quando nenhum outro navegador de teste está trabalhando, há 3 GB livres e 4 GB de memória confirmada livre
# (sem ela o Windows recusa memória e o Chromium cai com "Page crashed"). 1 coisa pesada por vez.
# Navegador esquecido (o processo que o abriu já terminou) ou parado (menos de 0,3 s de processador em 5 s) não conta como em uso.
# Ele não é encerrado aqui. Desiste em 1 minuto e diz o motivo, para quem chamou decidir.
# Uso: powershell -File ferramentas/na_vez.ps1 py -3.12 ferramentas/conferir.py navegacao
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Comando)

function Get-Navegador {
    # navegadores de teste com dono vivo, com o tempo de processador da árvore inteira (em segundos)
    $todos = @(Get-CimInstance Win32_Process -Property ProcessId, ParentProcessId, Name, CommandLine, CreationDate, KernelModeTime, UserModeTime)
    $porId = @{}
    foreach ($p in $todos) { $porId[[int]$p.ProcessId] = $p }
    foreach ($r in $todos) {
        if ($r.Name -notin 'chrome.exe', 'chrome-headless-shell.exe' -or $r.CommandLine -notmatch 'playwright' -or $r.CommandLine -match '--type=') { continue }
        $pai = $porId[[int]$r.ParentProcessId]
        if (-not $pai -or $pai.CreationDate -gt $r.CreationDate) { continue }
        $arvore = @($r) + @($todos | Where-Object { $_.ParentProcessId -eq $r.ProcessId })
        [pscustomobject]@{ Id = $r.ProcessId; Segundos = ($arvore | ForEach-Object { $_.KernelModeTime + $_.UserModeTime } | Measure-Object -Sum).Sum / 1e7 }
    }
}

$limite = (Get-Date).AddSeconds(60)
while ($true) {
    $antes = @{}
    $abertos = @(Get-Navegador)
    foreach ($n in $abertos) { $antes[$n.Id] = $n.Segundos }
    if ($abertos.Count) { Start-Sleep -Seconds 5; $abertos = @(Get-Navegador) }
    $emUso = @($abertos | Where-Object { -not $antes.ContainsKey($_.Id) -or ($_.Segundos - $antes[$_.Id]) -ge 0.3 }).Count
    $so = Get-CimInstance Win32_OperatingSystem
    $livre = $so.FreePhysicalMemory / 1MB
    $confirmada = $so.FreeVirtualMemory / 1MB
    if ($emUso -eq 0 -and $livre -ge 3 -and $confirmada -ge 4) { break }
    if ((Get-Date) -gt $limite) { Write-Output ("Sem vez: {0} navegadores trabalhando, {1:N1} GB livres, {2:N1} GB de confirmada livre." -f $emUso, $livre, $confirmada); exit 2 }
    Start-Sleep -Seconds 5
}
Write-Output ("{0:HH:mm:ss} na vez: {1} navegadores parados, {2:N1} GB livres, {3:N1} GB de confirmada livre" -f (Get-Date), $abertos.Count, $livre, $confirmada)
& $Comando[0] $Comando[1..($Comando.Length - 1)]
exit $LASTEXITCODE

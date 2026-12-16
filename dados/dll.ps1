# Traduz os textos que ficam no codigo do jogo (Assembly-CSharp.dll), com o Mono.Cecil.
# Chamado pelo instalador; nao precisa rodar a mao.
param([string]$Cecil, [string]$Origem, [string]$Destino, [string]$Managed, [string]$Mapa)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -Path $Cecil
$sha = [System.Security.Cryptography.SHA1]::Create()
function Chave([string]$s) { (-join ($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($s)) | ForEach-Object { $_.ToString('x2') })).Substring(0, 16) }

# mapa: { "Tipo::Metodo#n": { "<hash do ingles>": "portugues" } }
$raw = [IO.File]::ReadAllText($Mapa, [Text.Encoding]::UTF8) | ConvertFrom-Json
$map = @{}
foreach ($pr in $raw.PSObject.Properties) {
  $d = @{}
  foreach ($par in $pr.Value.PSObject.Properties) { $d[$par.Name] = [string]$par.Value }
  $map[$pr.Name] = $d
}
$rp = New-Object Mono.Cecil.DefaultAssemblyResolver
$rp.AddSearchDirectory($Managed)
$p = New-Object Mono.Cecil.ReaderParameters; $p.AssemblyResolver = $rp
$a = [Mono.Cecil.AssemblyDefinition]::ReadAssembly($Origem, $p)
$mod = $a.MainModule
$OC = [Mono.Cecil.Cil.OpCodes]

# 1) Seletor de jogos (GameSwitcher): idioma sempre portugues (SystemLanguage.Portuguese = 28 no lugar de Application.systemLanguage)
$ty = $mod.GetTypes() | Where-Object { $_.FullName -eq "DuckLife.GameSwitcher" }
$m = $ty.Methods | Where-Object { $_.Name -eq "GetLanguageCode" } | Select-Object -First 1
$i0 = $m.Body.Instructions[0]
if ($i0.OpCode.Code -eq 'Call' -and $i0.Operand.Name -eq 'get_systemLanguage') {
  $i0.OpCode = $OC::Ldc_I4_S; $i0.Operand = [sbyte]28; Write-Output "seletor de jogos em portugues"
} else { Write-Output "aviso: codigo inesperado em GetLanguageCode (o jogo foi atualizado?)" }

# 2) Rotulos de habilidade do fim dos minijogos: so o overload typeToString(string) (exibicao). O overload (int) e chave de PlayerPrefs e NAO muda.
$hab = @{ "CLIMB" = "ESCALADA"; "SWIM" = ("NATA" + [char]0xC7 + [char]0xC3 + "O"); "INTELLIGENCE" = ("INTELIG" + [char]0xCA + "NCIA"); "FLY" = "VOO"; "JUMP" = "SALTO"; "RUN" = "CORRIDA" }
$ty = $mod.GetTypes() | Where-Object { $_.FullName -eq "AccessData" }
$tr = 0
foreach ($m in ($ty.Methods | Where-Object { $_.Name -eq "typeToString" -and $_.Parameters.Count -eq 1 -and $_.Parameters[0].ParameterType.Name -eq "String" })) {
  foreach ($ins in $m.Body.Instructions) { if ($ins.OpCode.Code -eq 'Ldstr' -and $hab.ContainsKey([string]$ins.Operand)) { $ins.Operand = $hab[[string]$ins.Operand]; $tr++ } }
}
$ty = $mod.GetTypes() | Where-Object { $_.FullName -eq "minigame_endscene" }
$lv = 0
foreach ($m in $ty.Methods) { if (-not $m.HasBody) { continue }; foreach ($ins in $m.Body.Instructions) { if ($ins.OpCode.Code -eq 'Ldstr' -and [string]$ins.Operand -eq ": LV ") { $ins.Operand = ": NV "; $lv++ } } }
$ty2 = $mod.GetTypes() | Where-Object { $_.Name -like "*DisplayClass*" -or $_.Name -eq "<>c" } | Where-Object { $_.DeclaringType -and $_.DeclaringType.FullName -eq "minigame_endscene" }
foreach ($t2 in $ty2) { foreach ($m in $t2.Methods) { if (-not $m.HasBody) { continue }; foreach ($ins in $m.Body.Instructions) { if ($ins.OpCode.Code -eq 'Ldstr' -and [string]$ins.Operand -eq ": LV ") { $ins.Operand = ": NV "; $lv++ } } } }
Write-Output "$tr rotulos de habilidade e $lv ': LV' trocados"

# 3) Textos do codigo, casando pelo metodo, pela ordem do texto dentro dele e pelo hash do original
$feitas = 0
foreach ($t in $mod.GetTypes()) { foreach ($mm in $t.Methods) {
  if (-not $mm.HasBody) { continue }
  $i = 0
  foreach ($ins in $mm.Body.Instructions) {
    if ($ins.OpCode.Code -eq 'Ldstr') {
      $id = "$($t.FullName)::$($mm.Name)#$i"
      if ($map.ContainsKey($id)) {
        $h = Chave ([string]$ins.Operand)
        if ($map[$id].ContainsKey($h)) { $ins.Operand = $map[$id][$h]; $feitas++ }
      }
      $i++
    } } } }
$a.Write($Destino)
$a.Dispose()
Write-Output "$feitas textos do codigo do jogo"

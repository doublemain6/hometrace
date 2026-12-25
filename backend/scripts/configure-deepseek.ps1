$ErrorActionPreference = 'Stop'
$backendRoot = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $backendRoot '.env'
if (!(Test-Path -LiteralPath $envFile)) { throw '请先按 README 建立后端 .env。' }
Write-Host 'DeepSeek 官方 API 本机配置。密钥不会显示，也不需要发到聊天。'
Write-Host '本配置使用 deepseek-flash 处理文字和图片；调用会从你自己的 DeepSeek 账号扣费。'
$secureKey = Read-Host '请粘贴 DeepSeek API Key（输入隐藏）' -AsSecureString
$pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try { $apiSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim() }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
if ($apiSecret.Length -lt 16 -or $apiSecret -match '[\s"''#]') { throw '密钥格式不正确，未修改配置。' }
$updates = @{
  'LLM_PROVIDER'='deepseek'; 'LLM_BASE_URL'='https://api.deepseek.com'; 'LLM_MODEL'='deepseek-flash'; 'LLM_API_KEY'=$apiSecret
  'VISION_PROVIDER'='openai-compatible'; 'VISION_BASE_URL'='https://api.deepseek.com'; 'VISION_MODEL'='deepseek-flash'; 'VISION_API_KEY'=$apiSecret
  'LLM_INPUT_PRICE'='2'; 'LLM_CACHE_INPUT_PRICE'='0.04'; 'LLM_OUTPUT_PRICE'='8'
  'VISION_INPUT_PRICE'='2'; 'VISION_OUTPUT_PRICE'='8'
  'AI_DAILY_CALL_LIMIT'='100'; 'AI_MAX_OUTPUT_TOKENS'='1800'; 'MOCK_AI'='false'
  'EMBEDDING_MODEL_PATH'=((Join-Path $backendRoot 'local-data/models/bge-m3') -replace '\\','/')
}
$lines = [Collections.Generic.List[string]]::new()
foreach ($line in [IO.File]::ReadAllLines($envFile)) {
  $keyName = ($line -split '=',2)[0]
  if (!$updates.ContainsKey($keyName)) { $lines.Add($line) }
}
$lines.Add('')
$lines.Add('# DeepSeek 官方；费用按高峰单价保守估算，实际账单可能更低。')
foreach ($keyName in ($updates.Keys | Sort-Object)) { $lines.Add("$keyName=$($updates[$keyName])") }
[IO.File]::WriteAllLines($envFile, $lines, [Text.UTF8Encoding]::new($false))
$apiSecret = $null
$updates.Clear()
Write-Host '已保存到本机忽略的 .env。没有显示密钥或发起任何付费请求。'
Write-Host '请回到聊天告知“已配置”，然后由开发者重启后端并进行小规模联调。'

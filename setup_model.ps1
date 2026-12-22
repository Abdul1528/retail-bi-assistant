$ErrorActionPreference = 'Stop'
$folder = Join-Path $PSScriptRoot '.local-llm'
New-Item -ItemType Directory -Force -Path $folder | Out-Null

function Get-VerifiedAsset($url, $name, $expected) {
    $target = Join-Path $folder $name
    if (-not (Test-Path -LiteralPath $target)) {
        curl.exe -fsSL --retry 2 -o "$target.partial" $url
        if ($LASTEXITCODE -ne 0) { throw "Download failed for $name" }
        if ((Get-FileHash "$target.partial").Hash -ne $expected) { throw "Checksum mismatch for $name" }
        Move-Item -LiteralPath "$target.partial" -Destination $target
    }
    if ((Get-FileHash $target).Hash -ne $expected) { throw "Checksum mismatch for $name" }
}

Get-VerifiedAsset 'https://github.com/ggml-org/llama.cpp/releases/download/b13580/llama-b13580-bin-win-cpu-x64.zip' 'runtime.zip' '227b0c48d9f150eaa96b9fe5f62cd58809cb7075fe365225db90bdf5d8e51159'
Get-VerifiedAsset 'https://huggingface.co/bartowski/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/Qwen2.5-0.5B-Instruct-Q4_K_M.gguf' 'model.gguf' '6eb923e7d26e9cea28811e1a8e852009b21242fb157b26149d3b188f3a8c8653'
if (-not (Test-Path "$folder/bin/llama-completion.exe")) {
    Expand-Archive "$folder/runtime.zip" "$folder/bin" -Force
}
Write-Output 'Local model and runtime archives verified.'
Get-VerifiedAsset 'https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model_quint8_avx2.onnx' 'minilm.onnx' 'B941BF19F1F1283680F449FA6A7336BB5600BDCD5F84D10DDC5CD72218A0FD21'
Get-VerifiedAsset 'https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json' 'tokenizer.json' 'BE50C3628F2BF5BB5E3A7F17B1F74611B2561A3A27EEAB05E5AA30F411572037'

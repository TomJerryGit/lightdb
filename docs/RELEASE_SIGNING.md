# Release signing status (Windows)

## Current state

LightDB Studio 4.0.11 安装包当前**未签名**（Authenticode: NotSigned）。
本项目没有代码签名证书，按未签名 beta 发布；SmartScreen 可能提示，
发布说明与 README 已明确写出，不应宣称“已签名”。下载后请核对
`SHA256SUMS`/发布说明中的 SHA256。

## How to sign when a certificate exists

```powershell
$env:LIGHTDB_SIGN_CERT = 'C:\certs\codesign.pfx'
$env:LIGHTDB_SIGN_PASSWORD = '***'
.\scripts\sign_windows.ps1 -Exe 'dist\studio\LightDB-Studio\LightDB-Studio.exe'
```

要求：

- Windows SDK `signtool.exe` 可用；
- 证书含代码签名用途；
- 时间戳服务可访问（默认 DigiCert）。

## Verify

```powershell
Get-AuthenticodeSignature 'dist\studio\LightDB-Studio\LightDB-Studio.exe' |
  Format-List Status,StatusMessage,SignerCertificate
```

只有 `Status = Valid` 才能写“已签名”；否则继续写“未签名”。

## No certificate in this environment

本次会话没有可用证书/密钥，因此未执行签名。脚本在无证书时显式跳过并提示
SmartScreen，不会伪装签名成功。

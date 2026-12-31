# Solta

Converta arquivos no Windows sem abrir um conversor: arraste, aperte **Ctrl+Shift** e solte no formato.

![Solta convertendo uma imagem e um vídeo](docs/demo.gif)

## O que faz

| Você arrasta | Opções |
|---|---|
| Imagem (JPG, PNG, WebP) | PNG, JPG, WebP, PDF, cortar, redimensionar, editar, comprimir, ver e apagar metadados |
| PDF | PNG, JPG (uma imagem por página), TXT, DOCX |
| Documento (DOCX, DOC, ODT, RTF) | PDF |
| Vídeo (MP4, MOV, MKV, WebM, AVI, WMV, M4V) | MP4, WebM, MP3, comprimir |
| Áudio (MP3, WAV, M4A, FLAC, OGG, OPUS, AAC, WMA) | MP3, M4A, WAV, comprimir |

Várias imagens soltas em **PDF** viram um só arquivo, uma por página, em ordem de nome.

O resultado é salvo ao lado do original, que nunca é alterado. Tudo roda no seu computador: nenhum arquivo é enviado para a internet.

![Editor com anotações e fundo](docs/editor.png)

Conversões de áudio e vídeo mostram o progresso e podem ser canceladas:

![Janela de progresso com botão de cancelar](docs/progresso.png)

## Instalar

**Sem Python:** baixe `Solta-windows.zip` na página de Releases deste repositório, extraia a pasta inteira e abra `Solta.exe`. Ele não tem assinatura digital, então o Windows pode mostrar um aviso na primeira vez.

**Pelo código:** você precisa do Windows 10 ou 11 e do [Python 3.12](https://www.python.org/downloads/).

Nos dois casos, para áudio e vídeo, instale também o FFmpeg; para converter documentos em PDF, é preciso ter o Microsoft Word.

```powershell
winget install Gyan.FFmpeg
```

Para rodar pelo código, baixe o projeto, abra o PowerShell na pasta dele e rode:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe solta.py
```

A instalação ocupa cerca de 670 MB. O Solta fica na bandeja, perto do relógio; para fechar, clique no ícone com o botão direito e escolha **Sair**.

## Usar

1. Comece a arrastar um ou mais arquivos.
2. Aperte **Ctrl+Shift** sem soltar o mouse.
3. Solte na opção desejada.

Para abrir junto com o Windows, aperte Win+R, digite `shell:startup` e crie ali um atalho para o `Solta.exe`.

## Limites

- PDF para DOCX tem layout aproximado, e PDF digitalizado não vira texto.
- Imagens animadas viram só o primeiro quadro.
- Soltar fora do menu com Ctrl+Shift faz o Windows criar um atalho do arquivo.
- Não recebe arquivos arrastados de programas abertos como administrador.

## Testes

```powershell
.\.venv\Scripts\python.exe -m unittest
```

## Gerar o executável

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller solta.spec
```

O resultado fica em `dist\Solta`.

## Feito com

[PySide6](https://doc.qt.io/qtforpython-6/), [Pillow](https://python-pillow.org/), [pdf2docx](https://github.com/ArtifexSoftware/pdf2docx) e [FFmpeg](https://ffmpeg.org/).

## Licença

Software livre, sob a [AGPL-3.0](LICENSE), a mesma licença do PyMuPDF, usado para converter PDF em DOCX. Você pode usar, estudar, modificar e compartilhar, mantendo o código aberto.

Projeto pessoal de portfólio, oferecido sem garantia. Guarde uma cópia dos arquivos importantes antes de usar. O Solta não tem ligação com a Microsoft nem com os autores das ferramentas citadas.

# Editor de anexos PDF

Aplicação local e offline para incorporar um PDF dentro de outro PDF e colocar um ícone clicável na página.

## O que faz

1. Abre o PDF principal.
2. Mostra as páginas na aplicação.
3. Um duplo clique na página abre a janela para escolher o PDF que será incorporado.
4. Cria uma anotação PDF do tipo `FileAttachment`, com um ícone de clipe, pino, etiqueta ou gráfico.
5. Guarda uma nova cópia do PDF. O ficheiro anexado passa a estar dentro dessa cópia e deixa de depender da pasta original ou de uma storage externa.

## Instalação no Windows

### Opção simples

1. Instalar Python 3.10 ou superior. Durante a instalação, ativar `Add Python to PATH`.
2. Fazer duplo clique em `INSTALAR_E_INICIAR.bat`.

Na primeira execução, o ficheiro cria um ambiente Python local e instala as dependências. Depois da instalação, a aplicação funciona offline.

### Instalação manual

1. Abrir o Terminal ou PowerShell nesta pasta.
2. Executar:

```powershell
python -m pip install -r requirements.txt
python editor_anexos_pdf.py
```

Se o comando `python` não estiver disponível, experimentar `py`:

```powershell
py -m pip install -r requirements.txt
py editor_anexos_pdf.py
```

## Utilização

1. Premir **Abrir PDF** e escolher o PDF final produzido a partir do Word.
2. Navegar até à página pretendida.
3. Fazer duplo clique no ponto onde deve ficar o ícone.
4. Escolher o PDF do fluxo.
5. Antes do duplo clique, pode alterar no topo a descrição, por exemplo `Fluxo`.
6. Premir **Guardar como...**.
7. Testar o resultado num leitor de PDF de escritório com suporte para ficheiros anexados.

## Atalhos

- `Ctrl+O`: abrir PDF
- `Ctrl+S`: guardar
- `Ctrl+Shift+S`: guardar como
- `Ctrl+Z`: remover o último anexo adicionado nesta sessão
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir

## Criar um executável Windows opcional

Depois de confirmar que a aplicação funciona:

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconsole --onefile --name EditorAnexosPDF editor_anexos_pdf.py
```

O executável será criado na pasta `dist`.

## Limites importantes

- O comportamento ao abrir o ícone é decidido pelo leitor de PDF. Alguns leitores abrem com duplo clique; outros pedem confirmação ou mostram o ficheiro no painel de anexos.
- Os visualizadores integrados em navegadores podem ignorar ou bloquear anexos. Para validar, usar um leitor de PDF instalado no computador.
- Alterar um PDF assinado digitalmente pode invalidar a assinatura.
- O ícone é uma anotação PDF normalizada. A descrição `Fluxo` aparece como informação do anexo, mas o aspeto exato e controlado pelo leitor.
- O PyMuPDF é software livre sob a licença AGPL. Para uso e distribuição da aplicação, devem ser respeitadas as condições dessa licença.

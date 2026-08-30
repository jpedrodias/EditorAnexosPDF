# Editor e visualizador de anexos PDF - versão 2.1

## Correção da versão 2.1

Ao abrir um PDF incorporado, o zoom inicial é agora calculado apenas depois de a nova janela ter recebido a sua largura real. Isto evita aberturas incorretas, por exemplo a 38%, causadas pelo cálculo prematuro sobre um `Canvas` ainda não dimensionado. O PDF incorporado abre ajustado à largura da respetiva janela.


Aplicação local e offline para incorporar PDFs dentro de outro PDF e para visualizar os PDFs incorporados sem depender do Adobe Acrobat Reader ou de outro leitor externo.

## Correção da versão 2.1

A janela de um PDF incorporado espera agora que a área de visualização tenha a sua largura real antes de calcular o zoom inicial. Assim, o documento abre efetivamente com **Ajustar largura**, em vez de usar uma largura temporária muito pequena durante a criação da janela, que podia originar valores próximos de 34% a 38%.

O botão **Ajustar largura** continua disponível para voltar a aplicar o cálculo manualmente.

## Comportamento do duplo clique

A aplicação distingue automaticamente dois casos:

1. **Duplo clique sobre um ícone de anexo existente**: extrai o PDF da anotação e abre-o numa nova janela do visualizador interno.
2. **Duplo clique fora de um ícone de anexo**: abre a janela de seleção para incorporar um novo PDF nessa posição.

Quando o cursor passa sobre um ícone reconhecido, muda para uma mão e a barra de estado mostra o nome do ficheiro incorporado.

## O que faz

- Abre e apresenta um PDF principal.
- Deteta anotações PDF do tipo `FileAttachment`.
- Abre PDFs incorporados diretamente em memória, sem criar ficheiros temporários.
- Permite navegar, ampliar, reduzir e ajustar à largura o PDF incorporado.
- Permite guardar uma cópia local do PDF incorporado.
- Permite abrir anexos dentro de outros PDFs incorporados.
- Incorpora novos PDFs com os ícones `Paperclip`, `PushPin`, `Tag` ou `Graph`.
- Mantém a função para anular o último anexo inserido na sessão.
- Guarda o resultado num novo PDF, sem substituir o original.

## Instalação no Windows

### Opção simples

1. Instalar Python 3.10 ou superior.
2. Durante a instalação do Python, ativar `Add Python to PATH`.
3. Extrair todo o conteúdo do ficheiro ZIP.
4. Fazer duplo clique em `INSTALAR_E_INICIAR.bat`.

Na primeira execução, o instalador cria um ambiente Python local e instala as dependências. Depois da instalação, a aplicação pode funcionar offline.

### Instalação manual

Abrir o Terminal ou PowerShell nesta pasta e executar:

```powershell
python -m pip install -r requirements.txt
python editor_anexos_pdf.py
```

Caso o comando `python` não esteja disponível:

```powershell
py -m pip install -r requirements.txt
py editor_anexos_pdf.py
```

## Utilização como editor

1. Premir **Abrir PDF** e escolher o PDF principal.
2. Navegar até à página pretendida.
3. Fazer duplo clique numa posição sem ícone.
4. Escolher o PDF que será incorporado.
5. Alterar previamente a descrição e o tipo de ícone, quando necessário.
6. Premir **Guardar como...**.

## Utilização como visualizador

1. Abrir na aplicação um PDF que contenha ícones de ficheiros incorporados.
2. Passar o cursor sobre o ícone. O cursor muda para uma mão.
3. Fazer duplo clique no ícone.
4. O PDF incorporado abre numa nova janela da própria aplicação.
5. Nessa janela, usar **Guardar cópia...** quando for necessário extrair o ficheiro.

O PDF incorporado é aberto diretamente a partir dos seus bytes internos. Não é necessário instalar um leitor de PDF adicional e não são criados ficheiros temporários para a visualização.

## Atalhos

Na janela principal:

- `Ctrl+O`: abrir PDF
- `Ctrl+S`: guardar
- `Ctrl+Shift+S`: guardar como
- `Ctrl+Z`: remover o último anexo adicionado nesta sessão
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir

Na janela de visualização de um PDF incorporado:

- `Ctrl+S`: guardar uma cópia do anexo
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir
- `Esc`: fechar a janela

## Criar um executável Windows opcional

Depois de confirmar que a aplicação funciona:

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconsole --onefile --name EditorAnexosPDF editor_anexos_pdf.py
```

O executável será criado na pasta `dist`.

## Limites importantes

- O duplo clique interno funciona com anotações do tipo `FileAttachment`, que é o mesmo tipo criado pela aplicação.
- Um anexo de outro tipo, sem ícone na página, não pode ser ativado por coordenadas. Esta versão centra-se nos anexos representados por ícones.
- Se uma anotação contiver um ficheiro que não seja um PDF válido, a aplicação permite guardar uma cópia, mas não o consegue apresentar como PDF.
- Alterar um PDF assinado digitalmente pode invalidar a assinatura.
- O PyMuPDF é disponibilizado sob a licença AGPL. A utilização e distribuição da aplicação devem respeitar essa licença.

## Ficheiro de teste incluído

A pasta `EXEMPLO` contém `EXEMPLO_COM_ANEXOS.pdf`.

1. Abrir esse PDF na aplicação.
2. Fazer duplo clique no ícone amarelo do documento principal.
3. Na janela que se abre, fazer duplo clique no segundo ícone amarelo.

Este exemplo permite testar a abertura de um PDF incorporado e de um segundo PDF incorporado dentro do primeiro.

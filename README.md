# Editor e visualizador de anexos PDF - versão 2.3

Aplicação local e offline para incorporar PDFs dentro de outro PDF e visualizar os PDFs incorporados sem depender do Adobe Acrobat Reader ou de outro leitor externo.

## Alteração da versão 2.3

A aplicação passou a utilizar o ícone próprio incluído no ficheiro:

```text
editor_visualizador_anexos_pdf.ico
```

O ícone é aplicado:

- à janela principal;
- às janelas dos PDFs incorporados;
- à barra de tarefas do Windows, conforme o comportamento do sistema;
- ao executável criado com PyInstaller;
- ao ficheiro apresentado no Explorador do Windows.

O mesmo código funciona quando a aplicação é executada diretamente pelo Python e quando é empacotada num executável PyInstaller. No modo executável, o programa procura automaticamente o ícone na pasta temporária de recursos criada pelo PyInstaller.

O ficheiro do manual passou a chamar-se `README.md`.

### Conteúdo do ficheiro ICO

O ficheiro fornecido contém as seguintes resoluções:

- 16 x 16 px
- 20 x 20 px
- 24 x 24 px
- 32 x 32 px
- 40 x 40 px
- 48 x 48 px
- 64 x 64 px
- 128 x 128 px
- 256 x 256 px

Estas dimensões permitem ao Windows escolher a versão mais adequada para menus, janelas, barra de tarefas, atalhos e Explorador de Ficheiros.

## Alteração mantida da versão 2.2

A janela usada para apresentar um PDF incorporado é uma janela normal e totalmente redimensionável.

É possível:

- arrastar qualquer margem ou canto da janela;
- maximizar e restaurar a janela através dos controlos do Windows;
- mover livremente a janela para outro monitor;
- continuar a navegar e abrir anexos internos depois do redimensionamento;
- ajustar automaticamente o conteúdo à nova largura da janela.

A janela deixou de ser criada como `transient`, porque em determinados ambientes Windows uma janela transitória pode ser tratada como uma caixa de diálogo e perder os controlos normais de redimensionamento.

### Comportamento do zoom durante o redimensionamento

O PDF incorporado abre em modo **Ajustar largura**.

Enquanto esse modo estiver ativo:

1. o utilizador redimensiona ou maximiza a janela;
2. a aplicação aguarda brevemente pelo fim do gesto;
3. o zoom é recalculado com a nova largura disponível;
4. a página volta a ocupar a largura da janela.

A pequena espera evita renderizar novamente a página a cada píxel durante o arrastamento da moldura.

Quando se usam os botões `+` ou `-`, o ajuste automático é desativado para preservar o zoom manual. O botão **Ajustar largura**, ou o atalho `Ctrl+0`, volta a ativar o acompanhamento automático da largura da janela.

## Correção mantida da versão 2.1

O zoom inicial do PDF incorporado só é calculado depois de a nova janela receber a sua largura real. Isto evita aberturas incorretas, por exemplo a 38%, causadas por um cálculo prematuro sobre um `Canvas` ainda não dimensionado.

## Comportamento do duplo clique

A aplicação distingue automaticamente dois casos:

1. **Duplo clique sobre um ícone de anexo existente**: extrai o PDF da anotação e abre-o numa nova janela do visualizador interno.
2. **Duplo clique fora de um ícone de anexo**: abre a janela de seleção para incorporar um novo PDF nessa posição.

Quando o cursor passa sobre um ícone reconhecido, muda para uma mão e a barra de estado mostra o nome do ficheiro incorporado.

## Funcionalidades

- Abre e apresenta um PDF principal.
- Deteta anotações PDF do tipo `FileAttachment`.
- Abre PDFs incorporados diretamente em memória, sem ficheiros temporários.
- Permite redimensionar e maximizar a janela de um PDF incorporado.
- Permite navegar, ampliar, reduzir e ajustar à largura.
- Reajusta automaticamente o documento quando a janela muda de largura.
- Preserva o zoom escolhido manualmente durante posteriores redimensionamentos.
- Permite guardar uma cópia local do PDF incorporado.
- Permite abrir anexos dentro de outros PDFs incorporados.
- Incorpora novos PDFs com os ícones `Paperclip`, `PushPin`, `Tag` ou `Graph`.
- Mantém a função para anular o último anexo inserido na sessão.
- Guarda o resultado num novo PDF, sem substituir o original.
- Usa um ícone próprio na aplicação e no executável Windows.

## Ficheiros do projeto

```text
editor_anexos_pdf.py
editor_visualizador_anexos_pdf.ico
requirements.txt
INSTALAR_E_INICIAR.bat
README.md
EXEMPLO\EXEMPLO_COM_ANEXOS.pdf
```

O ficheiro `editor_visualizador_anexos_pdf.ico` deve permanecer na mesma pasta do script quando a aplicação é executada diretamente pelo Python.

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
5. Redimensionar ou maximizar a janela conforme necessário.
6. Usar **Guardar cópia...** quando for necessário extrair o ficheiro.

O PDF incorporado é aberto diretamente a partir dos bytes guardados no documento. Não é necessário instalar um leitor de PDF adicional.

## Atalhos

### Janela principal

- `Ctrl+O`: abrir PDF
- `Ctrl+S`: guardar
- `Ctrl+Shift+S`: guardar como
- `Ctrl+Z`: remover o último anexo adicionado na sessão
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir

### Janela de um PDF incorporado

- `Ctrl+S`: guardar uma cópia do anexo
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir e desativar o ajuste automático
- `Ctrl+0`: voltar a ajustar à largura e reativar o ajuste automático
- `Esc`: fechar a janela

## Criar um executável Windows com o ícone

A criação do executável deve ser feita no Windows. Confirme primeiro que estes três ficheiros estão na mesma pasta:

```text
editor_anexos_pdf.py
editor_visualizador_anexos_pdf.ico
requirements.txt
```

Instale as dependências e o PyInstaller:

```powershell
python -m pip install -r requirements.txt
python -m pip install pyinstaller
```

Crie o executável com o seguinte comando:

```powershell
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name EditorAnexosPDF --icon editor_visualizador_anexos_pdf.ico --add-data "editor_visualizador_anexos_pdf.ico:." editor_anexos_pdf.py
```

Caso seja necessário usar o comando `py`:

```powershell
py -m PyInstaller --noconfirm --clean --onefile --noconsole --name EditorAnexosPDF --icon editor_visualizador_anexos_pdf.ico --add-data "editor_visualizador_anexos_pdf.ico:." editor_anexos_pdf.py
```

### Função das opções relacionadas com o ícone

- `--icon editor_visualizador_anexos_pdf.ico` define o ícone do ficheiro executável e dos atalhos criados a partir dele.
- `--add-data "editor_visualizador_anexos_pdf.ico:."` inclui o ficheiro ICO dentro do pacote para que a aplicação o possa aplicar às janelas durante a execução.

As duas opções são necessárias. Usar apenas `--icon` altera o aspeto do executável no Explorador do Windows, mas não garante que o ficheiro ICO esteja disponível para o código da aplicação quando esta é executada no modo `--onefile`.

O executável será criado em:

```text
dist\EditorAnexosPDF.exe
```

As pastas `build`, `dist` e o ficheiro `EditorAnexosPDF.spec` podem ser removidos quando já não forem necessários. O executável final não precisa de ter o ficheiro `.ico` ao lado, porque o recurso foi incorporado através de `--add-data`.

## Limites importantes

- O duplo clique interno funciona com anotações do tipo `FileAttachment`, que é o mesmo tipo criado pela aplicação.
- Um anexo sem ícone na página não pode ser ativado por coordenadas.
- Se uma anotação contiver um ficheiro que não seja um PDF válido, a aplicação permite guardar uma cópia, mas não o consegue apresentar como PDF.
- Alterar um PDF assinado digitalmente pode invalidar a assinatura.
- O PyMuPDF é disponibilizado sob a licença AGPL. A utilização e distribuição da aplicação devem respeitar essa licença.

## Ficheiro de teste incluído

A pasta `EXEMPLO` contém `EXEMPLO_COM_ANEXOS.pdf`.

1. Abrir esse PDF na aplicação.
2. Fazer duplo clique no ícone amarelo do documento principal.
3. Redimensionar ou maximizar a janela que se abre.
4. Fazer duplo clique no segundo ícone amarelo para abrir o anexo interno.

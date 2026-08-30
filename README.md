# Editor e visualizador de anexos PDF - versão 2.7

Aplicação local e offline para incorporar PDFs dentro de outro PDF e visualizar os ficheiros incorporados sem depender do Adobe Acrobat Reader ou de outro leitor externo.

## Novidades da versão 2.7

### Preferências guardadas entre sessões

A aplicação cria automaticamente um ficheiro `EditorAnexosPDF.ini` no perfil do utilizador. As preferências são atualizadas após uma breve pausa e voltam a ser gravadas quando a janela é fechada normalmente.

São guardados:

- o conteúdo do campo **Descrição / texto visível**, incluindo um campo vazio;
- o estado da opção **Mostrar junto ao ícone ou snapshot**;
- a **Representação** selecionada;
- o último **Tamanho do ícone**;
- a última **Largura do snapshot**;
- a posição e as dimensões normais da janela principal;
- o estado normal, maximizado ou em ecrã inteiro da janela principal;
- a posição, as dimensões e o estado da janela do visualizador de PDFs incorporados.

O tamanho do ícone e a largura do snapshot são memorizados separadamente. Por exemplo, é possível usar um ícone de `56 pt`, mudar para um snapshot de `512 px`, fechar a aplicação e recuperar ambos os valores ao alternar novamente entre as representações.

### Localização do ficheiro `EditorAnexosPDF.ini`

No Windows, o ficheiro é normalmente criado em:

```text
%APPDATA%\EditorAnexosPDF\EditorAnexosPDF.ini
```

Noutras plataformas:

```text
Linux:  ~/.config/EditorAnexosPDF/EditorAnexosPDF.ini
macOS:  ~/Library/Application Support/EditorAnexosPDF/EditorAnexosPDF.ini
```

O ficheiro não é guardado junto ao executável. Esta localização permite conservar as preferências quando o `.exe` está numa pasta protegida, quando a aplicação é atualizada e quando diferentes utilizadores usam o mesmo computador.

O `EditorAnexosPDF.ini` contém apenas preferências da interface e geometria das janelas. Não guarda documentos PDF, anexos incorporados, palavras-passe nem alterações ainda não guardadas num documento.

Para repor todas as predefinições:

1. fechar a aplicação;
2. eliminar o ficheiro `EditorAnexosPDF.ini`;
3. voltar a abrir a aplicação.

Um ficheiro INI ausente, danificado ou com valores inválidos não impede o arranque. A aplicação utiliza valores seguros e cria novamente uma configuração válida na gravação seguinte.

### Estado das janelas e ecrã inteiro

A aplicação conserva a geometria normal da janela mesmo quando a sessão termina com a janela maximizada ou em verdadeiro modo de ecrã inteiro.

O atalho `F11` alterna o ecrã inteiro. Nesse modo, `Esc` regressa ao estado anterior. Fora do ecrã inteiro, `Esc` mantém o comportamento habitual da respetiva janela.

As janelas dos PDFs incorporados usam uma configuração própria. Quando são abertas várias janelas desse tipo, fica guardada a geometria da janela utilizada mais recentemente.

## Novidades da versão 2.6

### Mover e redimensionar anexos diretamente na página

Depois de inserir um PDF, o ícone ou snapshot fica automaticamente selecionado. A seleção é identificada por um contorno azul e por quatro quadrados nos cantos.

É possível:

- arrastar o ícone, o snapshot ou a descrição para mover o conjunto;
- arrastar qualquer um dos quatro quadrados para redimensionar;
- manter automaticamente a proporção do ícone ou snapshot;
- continuar a ajustar o mesmo anexo antes de guardar;
- clicar noutro anexo para o selecionar e editar;
- clicar numa zona vazia ou premir `Esc` para remover a seleção.

Quando existe uma descrição visível, esta é movida juntamente com o ícone ou snapshot. Durante um redimensionamento, a aplicação reposiciona a etiqueta junto ao objeto e procura mantê-la dentro dos limites da página.

O movimento ou redimensionamento só é aplicado ao PDF quando o botão do rato é libertado. O contorno azul e os quadrados são apenas controlos da aplicação e não aparecem no PDF guardado.

O comportamento do duplo clique não mudou:

- duplo clique sobre um anexo: abre o PDF incorporado;
- duplo clique numa zona vazia: insere um novo PDF.

O redimensionamento é proporcional para evitar deformar o snapshot ou o desenho do ícone. O objeto também é limitado às margens da página.

## Funcionalidades introduzidas na versão 2.5

### Descrição realmente opcional

O campo **Descrição / texto visível** pode agora ficar totalmente vazio.

Quando o campo está vazio:

- não é criada qualquer etiqueta de texto;
- não é usado automaticamente o nome do ficheiro como descrição;
- a descrição interna da anotação também fica vazia;
- fica visível apenas o ícone ou o snapshot escolhido.

A opção **Mostrar junto ao ícone ou snapshot** só produz uma etiqueta quando existe texto no campo de descrição. Assim, mesmo que a opção esteja ativada, um campo vazio não acrescenta nada à página.

### Representação por ícone ou snapshot

O menu **Representação** disponibiliza estas opções:

- `Paperclip`
- `PushPin`
- `Tag`
- `Graph`
- `Sem ícone (snapshot)`

Quando é escolhido um dos quatro ícones, a aplicação mantém o funcionamento anterior e permite selecionar o tamanho do ícone em pontos:

- 24 pt
- 32 pt
- 36 pt
- 40 pt
- 48 pt
- 56 pt
- 64 pt

Quando é escolhida a opção **Sem ícone (snapshot)**, a aplicação:

1. abre o PDF que será incorporado;
2. renderiza a primeira página;
3. cria uma imagem proporcional dessa página;
4. usa essa imagem como aparência da própria anotação `FileAttachment`;
5. mantém toda a área da imagem clicável dentro da aplicação.

O menu de tamanho muda automaticamente para **Largura do snapshot** e apresenta:

- 126 px
- 256 px
- 384 px
- 512 px

A altura é calculada automaticamente para preservar a proporção da primeira página. Se a imagem não couber na página principal, a aplicação reduz-a proporcionalmente.

O valor em píxeis determina a resolução do snapshot. A largura visual no PDF é calculada para uma apresentação nominal de 96 dpi, usando 0,75 pontos PDF por píxel.

### O snapshot continua a ser um anexo clicável

A imagem não é colocada como conteúdo solto da página. É guardada no `appearance stream` da própria anotação `FileAttachment`.

Isto permite que:

- o duplo clique sobre a imagem abra o PDF incorporado;
- a imagem e o ficheiro sejam sempre tratados como um único elemento;
- **Anular último** remova simultaneamente o snapshot, o anexo e a eventual descrição;
- o PDF incorporado continue a poder ser extraído integralmente;
- a aparência seja apresentada por diferentes motores de renderização PDF.

## Comportamento do duplo clique

A aplicação distingue automaticamente dois casos:

1. **Duplo clique sobre um ícone, snapshot ou descrição associada**: extrai o PDF da anotação e abre-o numa nova janela do visualizador interno.
2. **Duplo clique fora de um anexo existente**: abre a janela de seleção para incorporar um novo PDF nessa posição.

Quando o cursor passa sobre um ícone, snapshot ou descrição associada, muda para uma mão e a barra de estado apresenta a descrição, quando existe, ou o nome do ficheiro.

## Descrição visível

Quando existe texto no campo de descrição e a opção **Mostrar junto ao ícone ou snapshot** está ativada, a aplicação cria uma etiqueta clara e clicável.

A etiqueta:

- fica preferencialmente à direita ou à esquerda da representação;
- pode passar para cima ou para baixo quando não existe espaço lateral;
- ajusta a largura ao texto;
- quebra descrições longas em várias linhas;
- mantém a orientação correta em páginas rodadas;
- funciona como área clicável dentro desta aplicação.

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
- Permite substituir o ícone por um snapshot da primeira página do PDF incorporado.
- Permite escolher tamanhos diferentes para ícones e snapshots.
- Permite deixar a descrição completamente vazia.
- Apresenta uma descrição opcional numa etiqueta visível.
- Permite abrir o anexo através de duplo clique no ícone, snapshot ou etiqueta.
- Seleciona automaticamente o anexo acabado de inserir.
- Permite mover um ícone, snapshot e respetiva descrição por arrastamento.
- Permite redimensionar proporcionalmente através de quatro controlos nos cantos.
- Permite selecionar e editar também anexos existentes do tipo `FileAttachment`.
- Mantém a função para anular o último anexo e a respetiva aparência.
- Guarda o resultado num novo PDF, sem substituir o original.
- Usa um ícone próprio na aplicação e no executável Windows.
- Guarda automaticamente as opções de inserção num ficheiro INI por utilizador.
- Conserva separadamente o tamanho escolhido para ícones e snapshots.
- Restaura a posição, o tamanho e o estado das janelas entre sessões.
- Permite alternar o ecrã inteiro com `F11`.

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

O ficheiro `EditorAnexosPDF.ini` não faz parte do pacote e não precisa de ser incluído no executável. É criado automaticamente no perfil de cada utilizador na primeira gravação de preferências.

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
3. Escrever uma descrição ou deixar o campo vazio.
4. Manter ou desativar **Mostrar junto ao ícone ou snapshot**.
5. Em **Representação**, escolher um ícone ou **Sem ícone (snapshot)**.
6. Escolher o tamanho pretendido.
7. Fazer duplo clique numa posição sem anexo.
8. Escolher o PDF que será incorporado.
9. O novo anexo fica selecionado com um contorno azul.
10. Arrastar o objeto para o mover, quando necessário.
11. Arrastar um dos quatro quadrados dos cantos para o redimensionar.
12. Premir **Guardar como...**.

### Selecionar, mover e redimensionar

Para editar um anexo já colocado:

1. Fazer um único clique no ícone, snapshot ou descrição.
2. Arrastar dentro da área selecionada para mover todo o conjunto.
3. Arrastar um quadrado de canto para alterar o tamanho.
4. Libertar o botão do rato para aplicar a alteração ao PDF.
5. Fazer um clique numa área vazia, ou premir `Esc`, para retirar a seleção.

Durante o arrastamento, a aplicação apresenta uma pré-visualização através do contorno. A página é renderizada novamente quando o botão do rato é libertado.

A descrição visível mantém o seu tamanho durante o resize do ícone ou snapshot, mas é reposicionada automaticamente para evitar sobreposição e para permanecer, sempre que possível, dentro da página.

### Resultado com descrição vazia

```text
Campo de descrição vazio
        +
ícone selecionado
        =
apenas o ícone
```

ou:

```text
Campo de descrição vazio
        +
Sem ícone (snapshot)
        =
apenas a imagem da primeira página
```

### Resultado com descrição preenchida

```text
Ícone ou snapshot
        +
etiqueta com a descrição
```

## Utilização como visualizador

1. Abrir na aplicação um PDF que contenha ficheiros incorporados.
2. Passar o cursor sobre o ícone, snapshot ou descrição associada.
3. Fazer duplo clique nessa área.
4. O PDF incorporado abre numa nova janela da própria aplicação.
5. Redimensionar ou maximizar a janela conforme necessário.
6. Usar **Guardar cópia...** quando for necessário extrair o ficheiro.

O PDF incorporado é aberto diretamente a partir dos bytes guardados no documento. Não é necessário instalar um leitor de PDF adicional.

## PDFs protegidos

Um PDF protegido pode ser incorporado normalmente.

Quando é usada a opção de snapshot, a aplicação precisa de abrir a primeira página para gerar a imagem. Nesse caso, solicita a palavra-passe. A palavra-passe é utilizada apenas durante essa operação e não é guardada pela aplicação.

Se a introdução da palavra-passe for cancelada, a inserção do snapshot também é cancelada e o documento principal não é alterado.

## Zoom e redimensionamento do visualizador interno

O PDF incorporado abre em modo **Ajustar largura**.

Enquanto esse modo estiver ativo:

1. o utilizador redimensiona ou maximiza a janela;
2. a aplicação aguarda brevemente pelo fim do gesto;
3. o zoom é recalculado com a nova largura disponível;
4. a página volta a ocupar a largura da janela.

Quando são usados os botões `+` ou `-`, o ajuste automático é desativado para preservar o zoom manual. O botão **Ajustar largura**, ou o atalho `Ctrl+0`, volta a ativar o acompanhamento automático da largura da janela.

## Atalhos

### Janela principal

- `Ctrl+O`: abrir PDF
- `Ctrl+S`: guardar
- `Ctrl+Shift+S`: guardar como
- `Ctrl+Z`: remover o último anexo adicionado na sessão
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir
- `F11`: entrar ou sair do modo de ecrã inteiro
- `Esc`: sair do ecrã inteiro; fora desse modo, retirar a seleção do anexo atual

### Janela de um PDF incorporado

- `Ctrl+S`: guardar uma cópia do anexo
- `Page Up` e `Page Down`: mudar de página
- `Ctrl++` e `Ctrl+-`: ampliar e reduzir e desativar o ajuste automático
- `Ctrl+0`: voltar a ajustar à largura e reativar o ajuste automático
- `F11`: entrar ou sair do modo de ecrã inteiro
- `Esc`: sair do ecrã inteiro; fora desse modo, fechar a janela

## Estrutura aproximada do ficheiro INI

O ficheiro é gerido automaticamente pela aplicação. Um exemplo típico é:

```ini
[application]
version = 2.7

[insertion]
description = Fluxo
show_description = yes
representation = Paperclip
icon_size = 36
snapshot_width = 256

[main_window]
geometry = 1180x840+120+80
state = normal
fullscreen = no

[embedded_viewer]
geometry = 1040x780+160+110
state = zoomed
fullscreen = no
```

Não é necessário editar este ficheiro manualmente.

## Criar um executável Windows com o ícone

A criação do executável deve ser feita no Windows. Confirme primeiro que estes ficheiros estão na mesma pasta:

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

Não acrescente o `EditorAnexosPDF.ini` ao comando do PyInstaller. Esse ficheiro deve continuar fora do executável e é criado automaticamente no perfil de cada utilizador.

O executável será criado em:

```text
dist\EditorAnexosPDF.exe
```

As pastas `build`, `dist` e o ficheiro `EditorAnexosPDF.spec` podem ser removidos quando já não forem necessários. O executável final não precisa de ter o ficheiro `.ico` ao lado, porque o recurso foi incorporado através de `--add-data`.

## Limites importantes

- O snapshot utiliza apenas a primeira página do PDF incorporado.
- Um snapshot de maior resolução aumenta o tamanho do PDF final.
- Redimensionar um snapshot já inserido altera o seu tamanho visual, mas não volta a renderizar a imagem. Uma ampliação muito grande pode reduzir a nitidez; nesse caso, deve escolher inicialmente uma resolução maior.
- O redimensionamento mantém a proporção original e não permite deformação livre.
- O ícone ou snapshot e a descrição são mantidos dentro dos limites da página.
- A descrição mantém o seu tamanho quando o ícone ou snapshot é redimensionado.
- O resize de anotações criadas por outras aplicações depende da existência de um `appearance stream` PDF válido. Os anexos criados por esta aplicação são totalmente compatíveis.
- O duplo clique interno funciona com anotações do tipo `FileAttachment`, que é o mesmo tipo criado pela aplicação.
- Noutros leitores de PDF, o gesto exato para abrir um anexo depende do próprio leitor.
- A etiqueta de descrição é associada ao anexo pela aplicação. Em leitores externos, o ícone ou snapshot continua a ser a área principal da anotação.
- Se uma anotação contiver um ficheiro que não seja um PDF válido, a aplicação permite guardar uma cópia, mas não o consegue apresentar como PDF.
- Alterar um PDF assinado digitalmente pode invalidar a assinatura.
- O PyMuPDF é disponibilizado sob a licença AGPL. A utilização e distribuição da aplicação devem respeitar essa licença.

## Ficheiro de teste incluído

A pasta `EXEMPLO` contém `EXEMPLO_COM_ANEXOS.pdf`.

O exemplo inclui:

- um ícone grande sem descrição;
- um snapshot de 126 px sem descrição;
- um snapshot de 256 px com a descrição `Fluxo detalhado`;
- um snapshot numa página rodada a 90 graus.

Todos estes elementos contêm o mesmo PDF incorporado e podem ser abertos por duplo clique dentro da aplicação.

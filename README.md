# Anexos PDF

Incorpore PDFs noutro PDF e abra os anexos diretamente na página. A aplicação funciona localmente, sem ligação à Internet nem leitor externo. As alterações são guardadas numa cópia.

**[Transferir para Windows x64](https://github.com/jpedrodias/EditorAnexosPDF/releases/latest/download/EditorAnexosPDF.exe)** · [Novidades da versão 3.0.1](CHANGELOG.md) · [Releases e somas SHA-256](https://github.com/jpedrodias/EditorAnexosPDF/releases)

![Editor com um roteiro pelo Porto, dois PDFs incorporados e o painel de opções da próxima inserção](docs/editor.png)

## Experimentar sem usar um documento pessoal

1. Abra `EditorAnexosPDF.exe`. O executável inclui as dependências e o exemplo.
2. Escolha **Abrir exemplo** no ecrã inicial. Na primeira página, faça duplo clique no clipe, na descrição **Percurso a pé** ou na miniatura dos horários.
3. Na janela do anexo, escolha **Guardar cópia…** para extrair o PDF incorporado.
4. Volte ao editor e passe à segunda página. Selecione um anexo, arraste-o e experimente redimensioná-lo por um canto.

O [guia interativo](EXEMPLO/Guia.pdf) inclui duas páginas, uma delas rodada 90 graus. O [exemplo original](EXEMPLO/EXEMPLO_COM_ANEXOS.pdf) continua disponível no repositório para experimentar anexos dentro de outros anexos.

<details>
<summary>Ver o ecrã inicial</summary>

![Ecrã inicial com a área para arrastar um PDF e o botão Abrir exemplo](docs/inicio.png)

</details>

## Adicionar um anexo

1. Arraste um PDF para a janela ou use **Abrir PDF**. Este será o documento principal.
2. Em **Novo anexo**, escolha como apresentar o próximo ficheiro. O painel pode ser ocultado com o botão ao lado do ajuste à largura.
3. Preencha **Descrição** ou deixe o campo vazio. A opção **Mostrar descrição na página** acrescenta uma etiqueta clicável se houver texto. Com a opção desativada, o texto fica apenas nos metadados do anexo.
4. Faça **duplo clique num espaço livre da página** e escolha o PDF a incorporar. O anexo fica selecionado.
5. Arraste o ícone, a miniatura ou a etiqueta para mover o conjunto. Arraste um canto azul para redimensionar proporcionalmente. A alteração é aplicada quando larga o botão do rato. Os controlos de seleção não aparecem no ficheiro guardado.
6. Escolha **Guardar**. Na primeira gravação, indique um novo ficheiro. As gravações seguintes atualizam essa cópia. **Guardar como…** permite escolher outro destino.

| Representação | Opções |
| --- | --- |
| **Ícone** | `Paperclip`, `PushPin`, `Tag` ou `Graph` com 24, 32, 36, 40, 48, 56 ou 64 pt |
| **Miniatura** | Imagem da primeira página, com 126, 256, 384 ou 512 px de largura |

A miniatura, também chamada *snapshot*, é a aparência da anotação PDF `FileAttachment`. Toda a imagem é clicável. A largura inicial corresponde a 0,75 pt por píxel, ajustada ao espaço disponível. Uma resolução maior pode aumentar o tamanho do ficheiro. Ampliar uma miniatura já inserida não altera a resolução original da imagem.

**Anular último** remove o último anexo inserido na sessão e a respetiva etiqueta, mesmo que esteja noutra página. Não anula movimentos nem redimensionamentos.

## Localizar e ler anexos

- **Anexos na página** mostra os ficheiros da página atual. Clique numa entrada para localizar o anexo. Faça duplo clique na entrada ou diretamente no objeto para o abrir.
- O visualizador lê o PDF incorporado em memória e permite abrir outros PDFs que estejam dentro dele. Se o ficheiro não puder ser apresentado como PDF, pode extraí-lo na mesma.
- O modo **Ajustar à largura** acompanha o tamanho da janela. Ao ampliar ou reduzir manualmente, o nível de zoom mantém-se até voltar a ativar o ajuste.
- Um PDF protegido pode ser incorporado como ícone sem o desbloquear. Para o ler ou criar a miniatura é necessária a palavra-passe. Cancelar a criação da miniatura deixa o documento inalterado.
- Outros leitores podem apresentar as anotações ou abrir os anexos de forma diferente. A edição de anexos externos depende da aparência gravada pelo leitor que os criou. Alterações a PDFs assinados podem invalidar assinaturas.

## Atalhos

| Atalho | Editor | Visualizador |
| --- | --- | --- |
| `Ctrl+O` | Abrir PDF | — |
| `Ctrl+S` | Guardar | Guardar cópia do anexo |
| `Ctrl+Shift+S` | Guardar como | — |
| `Ctrl+Z` | Anular a última inserção | — |
| `Page Up` / `Page Down` | Página anterior / seguinte | Igual |
| `Ctrl++` / `Ctrl+-` ou `Ctrl` e roda do rato | Ampliar / reduzir | Igual |
| `Ctrl+0` | Ajustar à largura | Igual |
| `F11` | Alternar ecrã inteiro | Igual |
| `Esc` | Sair do ecrã inteiro ou retirar seleção | Sair do ecrã inteiro ou fechar |

## Preferências e privacidade

A versão 3.0 lê o `EditorAnexosPDF.ini` da versão 2.7. O ficheiro contém a última descrição, a visibilidade da etiqueta, a representação, os dois tamanhos e o estado de cada tipo de janela. Não armazena PDFs, palavras-passe nem alterações pendentes. Se a descrição contiver informação sensível, limpe o campo antes de fechar.

| Sistema | Localização do INI |
| --- | --- |
| Windows | `%APPDATA%\EditorAnexosPDF\EditorAnexosPDF.ini` |
| macOS | `~/Library/Application Support/EditorAnexosPDF/EditorAnexosPDF.ini` |
| Linux | `$XDG_CONFIG_HOME/EditorAnexosPDF/EditorAnexosPDF.ini` ou `~/.config/EditorAnexosPDF/EditorAnexosPDF.ini` |

Para repor as predefinições, feche todas as janelas e mude o nome do ficheiro INI. A aplicação cria uma configuração nova.

## Executar a partir do código

Em **Windows x64**, extraia o projeto para uma pasta com permissão de escrita e abra `INSTALAR_E_INICIAR.bat`. Pode usar o mesmo ficheiro em todos os arranques.

- Se já houver um ambiente `.venv` funcional de uma versão anterior, o programa reutiliza-o.
- Numa instalação nova, o arranque procura o Python 3.14 x64. Se faltar, transfere uma cópia portátil do NuGet. As bibliotecas em falta vêm do PyPI. O instalador verifica o SHA-256 de cada transferência antes de a utilizar.
- A pasta `EditorAnexosPDF.bin`, junto ao ficheiro BAT, guarda o ambiente local, os pacotes para reparação e, se necessário, o Python portátil. Pode voltar a abrir a aplicação sem Internet. Se faltar uma biblioteca, o instalador tenta primeiro recuperá-la a partir da cópia local.

As pastas `EditorAnexosPDF.bin` e `tmp` ficam fora do Git. O executável autónomo da release já inclui as bibliotecas e funciona offline desde o primeiro arranque.

Para preparar os componentes sem abrir a janela, execute `.\INSTALAR_E_INICIAR.bat --preparar`. Se quiser repor o ambiente automático, feche o programa e mude o nome de `EditorAnexosPDF.bin`. O arranque seguinte poderá precisar de Internet. As preferências ficam no perfil do utilizador.

Para desenvolver com um ambiente Python gerido manualmente, use os seguintes comandos em PowerShell na raiz do projeto.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe editor_anexos_pdf.py
```

Pode passar o caminho do PDF como argumento. Para testar, construir o executável e verificar as somas, consulte o [guia de desenvolvimento e publicação](AGENTS.md).

## Licenças

O código próprio do editor usa a [licença MIT](LICENSE). A distribuição inclui PyMuPDF, MuPDF, Qt, PySide6 e outros componentes com licenças próprias. Consulte os [avisos e as ligações para o código-fonte](licencas/COMPONENTES.md) e o arquivo `Licencas.zip` da release.

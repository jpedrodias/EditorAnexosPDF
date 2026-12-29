# Guia de desenvolvimento do Anexos PDF

Aplica-se a todo o repositório. O programa abre um PDF local, permite inserir e editar anotações `FileAttachment` e lê os ficheiros incorporados em memória. A interface e a documentação destinam-se a utilizadores de português europeu.

## Preparar um ambiente Windows x64

Use PowerShell na raiz de uma cópia do repositório. Para reproduzir a distribuição, use CPython 3.14 x64 com o instalador oficial e o respetivo `LICENSE.txt`. A primeira instalação requer acesso ao PyPI.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-exe.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe editor_anexos_pdf.py
```

Para desenvolvimento sem empacotamento, `requirements.txt` contém as dependências da aplicação. Após alterações às versões, volte a executar o comando de instalação correspondente.

## Preparação automática a partir do código

- `INSTALAR_E_INICIAR.bat --preparar` procura o ambiente gerido, uma instalação anterior funcional em `.venv` ou o Python 3.14 x64. Na ausência de um intérprete compatível, obtém o Python portátil do NuGet e valida o SHA-256 antes de extrair.
- `preparar.py` verifica as bibliotecas em `EditorAnexosPDF.bin/ambiente`. Os pacotes necessários são verificados e conservados em `EditorAnexosPDF.bin/wheels` para permitir reparações offline. O pip só instala a partir destes ficheiros. O EXE continua autónomo.
- Ao alterar as versões de distribuição, mantenha `PACKAGES` em `preparar.py` alinhado com `requirements-exe.txt`. Confirme os URLs e as somas no PyPI para Windows x64 e valide o arquivo do Python com o catálogo do NuGet antes de atualizar a soma no BAT.
- Teste `.\INSTALAR_E_INICIAR.bat --autoteste` numa extração limpa e repita sem rede. Verifique a recuperação de uma biblioteca em falta num ambiente descartável. Nunca inclua `EditorAnexosPDF.bin/`, `.venv/` ou `tmp/` no Git nem nos ficheiros publicados.

## Onde alterar

| Ficheiro | Responsabilidade |
| --- | --- |
| `editor_anexos_pdf.py` | Inicia Qt, aceita um caminho de PDF e executa `--autoteste` com um INI temporário. |
| `anexos/__init__.py` | Define a versão, o nome e os caminhos dos recursos distribuídos. |
| `anexos/pdf.py` | Processa metadados, conteúdo incorporado, etiquetas, aparência, geometria e gravação. Mantenha este módulo independente do Qt. |
| `anexos/canvas.py` | Renderiza a zona visível, converte eventos do rato e desenha a seleção. |
| `anexos/window.py` | Partilha a navegação, o zoom, o ecrã inteiro e as janelas de leitura. |
| `anexos/editor.py` | Gere o documento principal, o histórico de inserções e os destinos de gravação. |
| `anexos/sidebar.py` e `anexos/visual.py` | Definem as opções, a lista da página, os componentes, os símbolos e a folha de estilos. |
| `anexos/dialogs.py` e `anexos/settings.py` | Tratam a autenticação, os diálogos e as preferências por utilizador. |
| `construir.py` | Cria o EXE, testa o arranque e produz os avisos e as somas. |

## Comportamentos a preservar

- Proteja o documento de origem. Valide o destino em cada gravação, preserve a proteção do PDF e só substitua a cópia anterior quando a escrita tiver terminado. Peça confirmação ao abrir outro documento ou fechar com alterações pendentes.
- O processamento de documentos é local. Não guarde as palavras-passe nem os conteúdos dos PDFs no INI. A última descrição faz parte das preferências. Mantenha as chaves `insertion`, `main_window` e `embedded_viewer` compatíveis com a versão 2.7. O modo **Miniatura** continua a usar o valor interno `Sem ícone (snapshot)`.
- Um duplo clique sobre um anexo ou a etiqueta abre-o. No editor, um duplo clique numa área livre insere um PDF. A seleção e o arrastamento são temporários até o utilizador largar o botão. O visualizador incorporado é apenas de leitura.
- A miniatura pertence à aparência da anotação. A etiqueta `FreeText` partilha o identificador do anexo nos campos `Subject`. Uma descrição vazia não gera etiqueta. Remova os dois elementos ao anular uma inserção.
- Calcule a geometria visível em pontos da página rodada. Use as matrizes de rotação e desrotação na passagem entre o PDF e o ecrã. Não retenha objetos `Page` entre edições que chamem `reload_page`. Guarde o número da página e as referências das anotações.
- Mantenha o cabeçalho, os painéis, os controlos de zoom e a barra inferior coerentes entre janelas. Dê nomes acessíveis e sugestões aos botões sem texto. Confirme a leitura a 100% e 125% e com o painel lateral oculto.

## Verificar uma alteração

1. Trabalhe num branch e reveja `git status` antes de editar. Preserve ficheiros locais e alterações de outras pessoas.
2. Execute os testes de `tests/test_pdf.py` e `tests/test_ui.py` com o comando de descoberta acima. Use pastas temporárias para os PDFs e o INI. O modo Qt `offscreen` permite validar a interação em CI. Para avaliar a tipografia, abra a aplicação com a plataforma nativa do Windows.
3. Abra `EXEMPLO/Guia.pdf`. Teste o ícone, a descrição, a miniatura, a lista lateral e a página rodada. Insira um anexo, mova-o, redimensione-o, guarde uma cópia e reabra-a. Compare os bytes extraídos com os que inseriu. Em `EXEMPLO/EXEMPLO_COM_ANEXOS.pdf` verifique a abertura de anexos encadeados.
4. Confirme o ajuste à largura, o zoom manual, `F11`, `Esc`, o cancelamento de uma palavra-passe e a recuperação do INI. Para alterações visuais, reveja também a janela a 780 × 530 e atualize as capturas em `docs/` com os exemplos públicos.
5. Reveja `git diff --check` e a lista dos ficheiros a publicar. Exclua ambientes, resultados da construção, PDFs pessoais, credenciais e configurações locais.

## Construir e publicar

Atualize `APP_VERSION` em `anexos/__init__.py`, o histórico e o README. Se atualizar bibliotecas, reveja também `requirements-exe.txt` e `licencas/COMPONENTES.md`. Execute a partir do ambiente com as versões fixadas.

```powershell
.\.venv\Scripts\python.exe editor_anexos_pdf.py --autoteste
.\.venv\Scripts\python.exe construir.py
Get-FileHash .\dist\EditorAnexosPDF.exe, .\dist\Licencas.zip -Algorithm SHA256
Get-Content .\dist\SHA256SUMS.txt
```

O PyInstaller inclui o ícone, o guia e os avisos. A construção executa o EXE com `--autoteste` para verificar o arranque, o desenho da página e a extração em memória. O fluxo `.github/workflows/windows.yml` repete testes e construção nos pedidos de integração e em `main`.

Quando a publicação tiver sido solicitada, confirme o resultado do pedido de integração e a revisão exata em `main`. Crie a tag `v<APP_VERSION>` nesse commit. Prepare a release com as novidades e os ficheiros `EditorAnexosPDF.exe`, `Licencas.zip` e `SHA256SUMS.txt`. Verifique a correspondência entre as somas, os ficheiros disponibilizados e o código-fonte da tag.

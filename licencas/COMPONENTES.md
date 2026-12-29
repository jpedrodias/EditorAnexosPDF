# Componentes da distribuição Windows

O código próprio do editor mantém a licença MIT em [LICENSE](../LICENSE). A distribuição que integra o PyMuPDF inclui a [GNU AGPL v3](AGPL-3). A licença MIT do repositório não substitui as licenças dos componentes. A versão exata do código do editor está no arquivo de código-fonte da mesma [release](https://github.com/jpedrodias/EditorAnexosPDF/releases). As dependências de construção são enumeradas em [requirements-exe.txt](../requirements-exe.txt).

| Componente | Avisos e código-fonte |
| --- | --- |
| Python 3.14 | [CPython e licença PSF](https://www.python.org/downloads/source/) |
| PyMuPDF 1.28.2 e MuPDF 1.28.2 | Artifex Software, GNU AGPL v3. [PyMuPDF](https://github.com/pymupdf/PyMuPDF/tree/1.28.2) e [MuPDF](https://github.com/ArtifexSoftware/mupdf/tree/1.28.2) |
| Pillow 12.3.0 | [Código e licença MIT-CMU](https://github.com/python-pillow/Pillow/tree/12.3.0) |
| Qt 6.10.3, PySide6 Essentials e Shiboken6 6.10.3 | The Qt Company e colaboradores. [GNU LGPL v3](LGPL-3), [GNU GPL v3](GPL-3). [Fontes Qt](https://download.qt.io/archive/qt/6.10/6.10.3/submodules/) e [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.10.3) |
| PyInstaller 6.22.3 | [Bootloader e exceção de distribuição](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3) |

O ZIP de avisos contém também os textos fornecidos com o Python, Pillow e PyInstaller. Para usar outras versões compatíveis das bibliotecas dinâmicas Qt, instale os módulos pretendidos no ambiente Python do projeto. Pode executar o código diretamente ou voltar a criar o executável com esse ambiente. São permitidas a modificação das bibliotecas e a engenharia inversa para depurar essas modificações.

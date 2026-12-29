# Histórico de versões

## 3.0.1 · 29 de dezembro de 2026

- O arranque pelo código-fonte em Windows x64 prepara automaticamente as bibliotecas e, se necessário, o Python portátil em `EditorAnexosPDF.bin`.
- As transferências são verificadas por SHA-256. Os pacotes locais permitem reparar bibliotecas em falta sem repetir transferências.
- O executável continua a funcionar sem Internet desde a primeira utilização.

## 3.0 · 29 de dezembro de 2026

- Nova interface Qt para o editor e para os PDFs incorporados, com painel lateral recolhível, ícones vetoriais e ajuste à largura nas duas janelas.
- Abertura por arrastamento ou por argumento na linha de comandos. O ecrã inicial inclui um guia interativo com quatro anexos em duas páginas.
- A lista da página permite localizar e abrir anexos. O seletor de ícones mostra a aparência produzida pelo motor PDF.
- Correção dos nomes com acentos, proteção da cópia anterior em caso de falha de escrita e manutenção do histórico de inserções depois de guardar.
- Preferências compatíveis com a versão 2.7. A opção de snapshot passa a chamar-se **Miniatura**.
- Testes de regressão do motor PDF e da interface, construção automática para Windows x64 e publicação de avisos e somas SHA-256.

## 2.7

Preferências de inserção e estado das janelas guardados num ficheiro INI por utilizador. Suporte para ecrã inteiro.

## 2.6

Seleção, deslocação e redimensionamento proporcional dos anexos na página.

## 2.5

Descrição opcional e possibilidade de representar o anexo por uma imagem da primeira página.

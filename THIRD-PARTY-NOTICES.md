# Avisos de terceiros

Este projeto se apoia no trabalho abaixo. Nenhum desses códigos é copiado
para este repositório: os dois primeiros entram como submódulos do git e os
outros dois são baixados ou instalados na máquina de quem compila.

## ps2-web-recomp

- Origem: <https://github.com/snuri00/ps2-web-recomp>
- Onde fica: `thirdparty/ps2-web-recomp` (submódulo)
- Uso: o recompilador (`eerecomp`, `vurecomp`), o runtime e o executável
  nativo.
- Licença: MIT. Copyright (c) 2026 Samir Nuri. Texto completo em
  `thirdparty/ps2-web-recomp/LICENSE`.

## Digimon World Data Squad Recomp (port de referência)

- Origem: <https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp>
- Onde fica: `thirdparty/dwds-port` (submódulo)
- Uso: o patch do toolkit específico deste jogo, os hooks de widescreen e os
  endereços (`config/entries.txt` e `config/probes.txt`).
- Licença: MIT. Copyright (c) 2026 Lorran Aguiar. Texto completo em
  `thirdparty/dwds-port/LICENSE`.

## wgpu-native

- Origem: <https://github.com/gfx-rs/wgpu-native>
- Onde fica: baixado pelo script do toolkit para
  `thirdparty/ps2-web-recomp/third_party/wgpu-native`, fora do git.
- Uso: a implementação de WebGPU que desenha o vídeo do console pela GPU
  (Metal no macOS). É ligada estaticamente ao executável.
- Licença: MIT ou Apache-2.0, à escolha. Os textos acompanham o pacote
  baixado.

## SDL2

- Origem: <https://www.libsdl.org>
- Onde fica: instalada no sistema (por exemplo, pelo Homebrew).
- Uso: janela, áudio, teclado e controle.
- Licença: zlib. Copyright (C) 1997-2025 Sam Lantinga.

## O jogo

Digimon World Data Squad, seu código, dados, nomes e arte pertencem aos
respectivos donos. Este é um projeto de fãs, não oficial, sem vínculo com
Bandai Namco, Toei Animation ou Sony. Nada do jogo está neste repositório, e
o C++ gerado a partir do seu disco fica só na sua máquina.

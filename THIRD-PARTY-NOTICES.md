# Avisos de terceiros

Este projeto nasceu de dois projetos de código aberto. O código deles que
usamos está **copiado** neste repositório, com as licenças respeitadas, para
o projeto ser independente: não há submódulos, e os projetos de origem são só
referência, nunca alterados. As outras partes são baixadas ou instaladas na
máquina de quem compila. O app para macOS leva a SDL2, a `wgpu-native` e o
LLVM dentro dele, com o texto de cada licença em `Contents/Resources/licenses`
(menu do app, "Licenças").

## ps2-web-recomp

- Origem: <https://github.com/snuri00/ps2-web-recomp>, commit
  `36006f7001ed00bfb3db56916ec21c93274874c9`.
- Onde fica: `toolkit/`.
- Uso: o recompilador (`eerecomp`, `vurecomp`), o runtime e o executável
  nativo.
- O que mudou em relação ao original e o que ficou de fora:
  [toolkit/README.md](toolkit/README.md).
- Licença: MIT. Copyright (c) 2026 Samir Nuri. O texto acompanha a cópia em
  `toolkit/LICENSE` e está reproduzido no fim deste arquivo.
- Dentro dele, as tabelas do decodificador de MPEG
  (`toolkit/runtime/src/ipu/tables.hpp`) foram adaptadas do emulador
  [Play!](https://github.com/jpd002/Play-), sob a licença BSD de 2 cláusulas.
  Copyright (c) 2006-2026 Jean-Philip Desjardins. O aviso acompanha a cópia em
  `toolkit/runtime/src/ipu/NOTICE`.

## Digimon World Data Squad Recomp (port de referência)

- Origem: <https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp>,
  commit `82393874c620f05e05b49152d2e43f3ef3ef7ee9`.
- Onde fica: o hook de widescreen em `src/hooks/widescreen.cpp`, a lista de
  endereços com hook em `config/probes.txt` e as mudanças do runtime
  específicas deste jogo (o arquivo `patches/ps2recomp-dwds.patch` de lá), já
  incorporadas a 17 arquivos de `toolkit/`, listados em
  [toolkit/README.md](toolkit/README.md).
- Licença: MIT. Copyright (c) 2026 Lorran Aguiar. O texto está reproduzido no
  fim deste arquivo.

## wgpu-native

- Origem: <https://github.com/gfx-rs/wgpu-native>
- Onde fica: baixado pelo `./dwds setup` para
  `toolkit/third_party/wgpu-native`, fora do git.
- Uso: a implementação de WebGPU que desenha o vídeo do console pela GPU
  (Metal no macOS). É ligada estaticamente ao executável.
- Licença: MIT ou Apache-2.0, à escolha. O pacote baixado não traz os textos:
  eles estão em [launcher/licenses/wgpu-native.txt](launcher/licenses/wgpu-native.txt),
  junto com os das partes em Rust que a biblioteca embute.

## SDL2

- Origem: <https://www.libsdl.org>
- Onde fica: instalada no sistema (por exemplo, pelo Homebrew). Para o app, o
  `./dwds app` baixa e compila a versão 2.32.10, ligada estaticamente ao
  executável do jogo.
- Uso: janela, áudio, teclado e controle.
- Licença: zlib. Copyright (C) 1997-2025 Sam Lantinga.

## LLVM (clang e lld)

- Origem: <https://github.com/llvm/llvm-project>, versão 23.1.8.
- Onde fica: baixado e compilado pelo `./dwds app`, fora do git. O app leva os
  programas `clang` e `ld64.lld` em `Contents/Helpers`.
- Uso: converter, no Mac de quem joga, o C++ gerado a partir do disco em código
  nativo. Sem modificações no código do LLVM.
- Licença: Apache-2.0 com a exceção do LLVM. O texto vai dentro do app.

## O jogo

Digimon World Data Squad, seu código, dados, nomes e arte pertencem aos
respectivos donos. Este é um projeto de fãs, não oficial, sem vínculo com
Bandai Namco, Toei Animation ou Sony. Nada do jogo está neste repositório, e
o C++ gerado a partir do seu disco fica só na sua máquina.

## Textos das licenças

### ps2-web-recomp

> MIT License
>
> Copyright (c) 2026 Samir Nuri
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

### Digimon World Data Squad Recomp

> MIT License
>
> Copyright (c) 2026 Lorran Aguiar
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

# Toolkit

O recompilador (`recomp/`), o runtime que faz o papel do console
(`runtime/`), o executável nativo (`host/`) e os scripts que geram e compilam
o jogo (`scripts/`). É código deste projeto: pode ser editado direto, com
teste.

## Origem

Copiado do [ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp), de
Samir Nuri, no commit `36006f7001ed00bfb3db56916ec21c93274874c9`, sob a
licença MIT (`LICENSE`, nesta pasta). O projeto original é só referência:
nada é alterado nele, e este projeto não depende de ele continuar no ar.

## O que mudou em relação ao original

1. **Mudanças específicas do jogo**, vindas do
   [port de referência](https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp)
   (commit `82393874c620f05e05b49152d2e43f3ef3ef7ee9`, arquivo
   `patches/ps2recomp-dwds.patch`), de Lorran Aguiar, sob a licença MIT.
   Tocam 17 arquivos: `CMakeLists.txt`, `host/main.cpp`, `host/window.cpp`,
   `runtime/include/ps2/generated.hpp`, `runtime/include/ps2/gs_filter.hpp`
   (novo), `runtime/include/ps2/system.hpp`, `runtime/include/ps2/video.hpp`,
   `runtime/src/dispatch.cpp`, `runtime/src/gs/gif.cpp`,
   `runtime/src/gs/gpu/gpu.cpp`, `runtime/src/gs/gpu/gpu.hpp`,
   `runtime/src/gs/gs.cpp`, `runtime/src/gs/gs.hpp`,
   `runtime/src/gs/queue.cpp`, `runtime/src/iop/libs.cpp`,
   `runtime/src/iop/spu2.cpp` e `runtime/src/system.cpp`.
2. **Paralelismo do build da exploração.** `scripts/port.sh` respeita a
   variável `PS2_NINJA_JOBS`, para o build não esgotar a memória.
3. **Correção de macOS.** Em `runtime/src/gs/queue.cpp`, quem enfileira um
   comando do GS acorda a thread de desenho. O teste é
   `tests/render_queue_wake_test.cpp` (novo), registrado no `CMakeLists.txt`.
4. **Teste de estado.** `tests/gt3_state_test.cpp` segue a versão 8 do
   formato de estado, a que o runtime grava.
5. **Volume.** `runtime/src/iop/spu2.cpp` lê a variável `PS2_VOLUME` (0 a
   100; ausente ou inválida vale 100) e aplica o ganho nas amostras entregues
   ao host para tocar. O teste é `tests/spu2_volume_test.cpp` (novo),
   registrado no `CMakeLists.txt`.
6. **Desenho por GPU mais rápido em alta resolução.** Em
   `runtime/src/gs/gpu/gpu.cpp`, `gpu.hpp` e `gs.wgsl`: textura enviada pelo
   jogo é gravada uma vez só, e não uma por amostra; o programa de desenho é
   especializado para cada tipo de lote (`PS2_GPU_PROGRAMS=0` desliga); e
   dois erros herdados foram corrigidos (o cache de texturas se esvaziava
   sozinho, e textura desalinhada ignorava a última página). Os testes são
   `tests/gpu_pages_test.cpp`, `tests/gpu_programs_test.cpp` e
   `tests/gpu_sequences_test.cpp` (novos), registrados no `CMakeLists.txt` e
   pulados quando a máquina não tem placa de vídeo.
7. **Código do jogo numa biblioteca à parte**, para o app.
   `host/game_library.cpp` (novo) carrega a biblioteca indicada por
   `PS2_GAME_LIB`, e `host/main.cpp` registra o código antes de abrir a janela.
   O teste é `tests/game_library_test.py` (novo).
8. **Programas de VU1 por lista.** `recomp/vurecomp.cpp` ganhou `--describe` e
   `--programs`, que trocam os arquivos gravados por endereços e hashes. O
   teste é `tests/vu_programs_test.py` (novo).
9. **Memory card.** `runtime/src/iop/sio2.cpp` e `runtime/src/system.cpp`:
   uma gravação que falha não estraga mais o cartão, o que está pendente é
   gravado ao fechar, e cartão de outro tamanho é recusado. O teste é
   `tests/memory_card_test.cpp` (novo).
10. **Lista de controles durante o jogo.** `host/controls.cpp` (novo) guarda os
    nomes dos controles, as teclas padrão e a leitura do `PS2_KEYMAP`, que
    saíram de `host/window.cpp`. A tecla indicada por `PS2_HELP_KEY` mostra e
    esconde um painel por cima da janela, feito em `host/controls_panel.mm`
    (novo, só macOS). Os testes são `tests/controls_test.cpp` e
    `tests/controls_panel_test.mm` (novos).

A causa de cada mudança nossa está em `docs/STATUS.md`, na raiz do projeto.

## O que ficou de fora

A pasta `docs/` do original (um vídeo de demonstração e notas de outros
jogos) e o README dele, trocado por este.

## O que veio e este projeto não usa

O build para navegador (`host/web.cpp`, `web/`, `scripts/build_web.sh`,
`scripts/serve.py` e os trechos de Emscripten) e os scripts feitos para
outros jogos. Ficaram como vieram, para a cópia poder ser comparada arquivo a
arquivo com o original.

## O que é gerado aqui dentro

Tudo fora do git, pelo `.gitignore` desta pasta:

| Pasta | O que guarda |
|---|---|
| `build/tools/` | `eerecomp` e `vurecomp`, compilados pelo `./dwds setup` |
| `build/native-dwds/` | o build que a exploração (`./dwds regen --explore`) usa |
| `third_party/wgpu-native/` | a biblioteca de GPU baixada pelo `./dwds setup` |
| `games/dwds`, `generated/dwds` | links para `build/game-data/` e `build/generated/`, na raiz do projeto |

## Testes

`./dwds test`, na raiz do projeto, compila e roda os testes sintéticos desta
pasta (`tests/*_test.cpp` e `tests/gt3_core_test.py`), que não precisam de
dado nenhum do jogo. Os três scripts de regressão do recompilador
(`tests/analysis_tailcall.py`, `tests/elf_bss.py` e
`tests/codegen_fallthrough.py`) rodam à mão, como explica `tests/README.md`.

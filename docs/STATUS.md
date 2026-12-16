# Estado do port para macOS

## Estado

O jogo é gerado, compilado e aberto no macOS (Apple Silicon) a partir do
código e da imagem do disco, pela linha de comando `dwds`. Sem janela, ele vai
do boot aos diálogos da introdução do New Game. Com janela, abre pela GPU
(Metal) a 60 quadros por segundo nos logos e no vídeo de abertura.

O dono jogou uma sessão (novo jogo, primeira área, batalha e save) e disse
que tudo funcionou: imagem, som, controle e save. Houve quedas de quadros com
engasgos no som em animações de ataque na batalha, ao salvar e em lugares com
muita animação. A causa principal é o custo da resolução de 1080 linhas na
placa de vídeo; por isso o padrão do `run` passou para 720 linhas. A
investigação está em "Sessão jogada" e as medidas em "Desempenho", abaixo.

Commits fixados:

- toolkit `snuri00/ps2-web-recomp`: `36006f7001ed00bfb3db56916ec21c93274874c9`
- port de referência `lorransouzaaguiar/Digimon-World-Data-Squad-Recomp`:
  `82393874c620f05e05b49152d2e43f3ef3ef7ee9`

Disco aceito: `SLUS_215.98` (NTSC-U), SHA-1 do executável
`ad54eb85d167093ed3b765108735189b301eea64`.

## Conferido no Mac

Num Mac com chip Apple M4.

| O quê | Como | Resultado |
|---|---|---|
| Requisitos | `./dwds doctor` | 9 de 9 |
| Disco | `./dwds verify` | executável e SHA-1 conferem |
| Toolkit | `./dwds setup` | patch do port (17 arquivos) e os nossos aplicados; `eerecomp` e `vurecomp` compilados para arm64 |
| Geração | `./dwds regen --explore` | 95 unidades de C++ e 61 programas de VU1 (20 alvos de salto), os mesmos números do port de referência; nenhuma rodada extra de exploração foi necessária |
| Build | `./dwds build` | 142 passos, sem avisos; executável arm64 ligado a SDL2 e Metal |
| Boot sem janela | `./dwds smoke` | 3600 quadros, 12 imagens distintas, sem código faltando, sem chamada de sistema desconhecida e sem módulo do IOP faltando |
| Janela | `./dwds run -- --frames 900` | abre e fecha sozinha, desenha por WebGPU sobre Metal, 59,9 a 60,0 quadros por segundo em 16:9 a 1080 linhas; o memory card é montado vazio (o arquivo `save_data/dwds.ps2` só nasce quando o jogo grava no cartão) |
| Testes do toolkit | `./dwds test` | 7 de 7 no `ctest`, em arm64 |
| Testes do Python | `./dwds test` | todos passam, inclusive o do disco real |
| Instalação do zero | `git clone` da branch numa pasta nova: `./dwds doctor`, `./dwds install --iso`, `./dwds test --iso` | os três terminam com 0, baixando os submódulos e a `wgpu-native`; nada gerado aparece no `git status` do clone |

O que as imagens do `smoke` mostram, por quadro: 300 logo da Bandai Namco
Games; 600 logo da BEC; 900 vídeo de abertura; 1200 logo do título com o
aviso de copyright; 1500 tela título com o menu (Load, New Game, Option);
1800 "Now Loading"; 2100 a 3600 diálogos da introdução. A tela título bate
com a captura do port de referência.

## Não conferido

- Teclado e controle físico, um a um: a sessão jogada usou um deles e não
  foi dito qual.
- A velocidade com janela na primeira área, em batalha e no save: as medidas
  de "Desempenho" foram feitas sem janela, e as da sessão jogada se perderam.
- O jogo a 720 linhas visto por uma pessoa (a sessão jogada foi a 1080).
- Tela cheia, 4:3 e 21:9.
- O projeto numa pasta com espaços no caminho (a imagem com espaços no
  nome foi conferida).
- Macs com Intel.

## Sessão jogada

Jogada pelo dono, em 16:9 a 1080 linhas, com o roteiro: novo jogo, primeira
área, batalha, salvar, fechar, abrir de novo e carregar.

- **O que funcionou**, segundo o dono: tudo. O arquivo do memory card
  (`save_data/dwds.ps2`) foi criado no save, e a execução seguinte montou o
  cartão a partir dele.
- **O que incomodou.** Quedas de quadros com engasgos no som em animações de
  ataque na batalha, ao salvar e em lugares com muita animação.
- **Como foi investigado.** O log da sessão tinha sido sobrescrito por uma
  execução curta feita depois (o `run` agora guarda os logs anteriores em
  `build/runs/`). Os trechos foram então reproduzidos sem janela, a partir de
  uma cópia do memory card do dono: carregar o save, abrir o menu de Save no
  ponto de save, andar até cair numa batalha, atacar com "Pepper Breath" e
  vencer. Em cada trecho foi medido o tempo por quadro (`PS2_TIME`) em várias
  resoluções. O som marca o ritmo da emulação: quando um quadro custa mais que
  16,7 ms, o jogo anda mais devagar e o som engasga.
- **Causa principal: a resolução de 1080 linhas não cabe na placa de vídeo nas
  cenas pesadas.** O custo cresce com o número de pixels. Em 1080 linhas, o
  menu de comandos da batalha custa 24,6 ms por quadro e o menu de Save 24,8
  ms; o campo parado, 14,4 ms, quase no limite. Em 720 linhas tudo o que foi
  medido fica abaixo de 16,7 ms. A tabela está em "Desempenho". O perfil de
  GPU (`PS2_GPU_PROFILE`) mostra onde o tempo vai: no campo, a 1080 linhas,
  23 ms por quadro desenhado no passo `raster` e 4,8 ms no `upload` de
  texturas; a 480 linhas, 3,8 ms e 0,5 ms.
- **Causa secundária: programas de VU1 ainda não traduzidos.** A sessão gravou
  8 programas de VU1 que o build não tinha, e no build nativo programa que
  falta roda num interpretador. No ataque, a 480 linhas, o quadro custa 2,4 ms
  com os programas traduzidos e 6,7 ms com todos interpretados. Isso empurra
  para além do limite uma cena que a 1080 linhas já estava perto dele.
  `./dwds regen && ./dwds build` já traduziu os 8: são 70 programas agora
  (21 alvos de salto), e o `smoke` passa no build novo.
- **O que não é a causa.** A gravação do arquivo do cartão: é uma escrita
  única de 8 MB, feita 50 quadros depois da última escrita do jogo. O engasgo
  no save vem do menu de Save, que desenha o cenário 3D com painéis
  translúcidos por cima.
- **O que foi feito.** O padrão do `run` passou de 1080 para 720 linhas, como
  previa o design ("se não der em 1080, o padrão desce para a maior resolução
  que atingir").
- **O que não foi feito.** Tornar 1080 linhas ou mais viáveis neste hardware
  exigiria otimizar o desenho por GPU do toolkit (os passos `raster` e
  `upload`), que é mexer num subsistema do runtime: pela regra de parada, essa
  decisão é do dono.

## Patches no toolkit

Além do patch do port de referência, aplicado primeiro:

| Arquivo | O que é | Conta na regra de parada |
|---|---|---|
| `0001-port-sh-ninja-jobs.patch` | o `port.sh` passa a respeitar `PS2_NINJA_JOBS`, para o build da exploração não esgotar a memória | não: é limite de paralelismo |
| `0002-queue-post-wakes-render-thread.patch` | correção de macOS nº 1 (abaixo) | sim |
| `0003-state-test-follows-version-8.patch` | teste desatualizado do toolkit (abaixo) | não: não é de macOS |

## Correções de macOS

### 1. A thread de desenho não era acordada (`0002`)

- **Sintoma.** Com janela, o jogo ficava entre 55,9 e 57,3 quadros por
  segundo com CPU e GPU ociosas. Em thread única (`PS2_ONE_THREAD=1`) dava
  60,0.
- **Causa.** Em `runtime/src/gs/queue.cpp`, fora do Linux e do navegador, a
  thread de desenho espera trabalho numa `condition_variable`
  (`Ring::wait_for_work`), mas quem enfileira (`Ring::post`) avisava por
  `atomic::notify_all`, que não acorda quem espera numa `condition_variable`.
  A thread só acordava pelo tempo limite de 4 ms, e cada quadro podia atrasar
  até esse tanto.
- **Correção.** `Ring::post` passa a chamar `Ring::wake`, que já usava a
  `condition_variable`.
- **Teste.** `tests/render_queue_wake_test.cpp`, novo no toolkit: falhava
  antes ("a post wakes the thread waiting for work before its timeout") e
  passa depois.
- **Depois.** 59,9 a 60,0 quadros por segundo com as threads ligadas.
- **Genérico?** Sim: o defeito está no toolkit, no caminho de espera usado
  por todo sistema que não é Linux nem navegador. Isso inclui o Windows, onde
  o efeito não foi medido. Candidato a ser oferecido ao toolkit.

## Outros achados no toolkit

### O teste `gt3_state` estava desatualizado (`0003`)

No commit fixado, o teste espera a versão 7 do formato de estado e trata a 8
como inválida, mas o runtime grava a versão 8 (que guarda o nome do programa
ativo), e o teste não registra nenhuma unidade de código, o que o carregamento
da versão 8 exige. A falha vem do próprio texto do teste, em qualquer sistema:
não aponta para ponto flutuante nem para código gerado.

O patch atualiza o teste (versão 8, versões inválidas 0, 1 e 9, uma unidade
registrada) e mantém todas as outras conferências. Com ele, o teste confere
salvar e carregar estado em arm64 e passa. Rever quando o commit fixado subir.

## Regra de parada: contagem

Correções específicas de macOS feitas: **1 de 5**. O `smoke` já chegava à
tela título antes dela.

Nenhuma das outras condições apareceu: nenhuma correção exigiu reescrever um
subsistema, os testes sintéticos passam em arm64, e a 480 linhas, com os
programas de VU1 traduzidos, o trecho mais pesado medido custa 7,7 ms por
quadro, menos da metade do limite.

## Desempenho

Com janela, na GPU (Metal):

| Trecho | Proporção e resolução | Quadros por segundo |
|---|---|---|
| Logos e vídeo de abertura (900 quadros) | 16:9, 1080 | 59,9 a 60,0 |

Sem janela, tempo médio por quadro em milissegundos (`PS2_TIME`), com os
programas de VU1 traduzidos. O limite para a velocidade cheia é 16,7 ms. A
medida soma emulação, VU1 e desenho num fio só; com janela, esses trabalhos
correm em threads separadas, então o número com janela tende a ser igual ou
melhor, mas isso não foi medido.

| Trecho | 480 | 720 | 1080 | 1440 | 2160 (4K) |
|---|---|---|---|---|---|
| Campo de Walter Island, parado | 2,6 | 6,7 | 14,4 | 23,8 | 36,9 |
| Menu de Load | 4,2 | 10,6 | 22,1 | | |
| Menu de Save | 4,9 | 11,9 | 24,8 | | |
| Batalha: menu de comandos | 7,7 | 13,8 | 24,6 | 37,5 | 55,8 |
| Batalha: ataque "Pepper Breath" | 2,4 | 6,8 | 14,3 | | |
| Batalha: derrota do inimigo | 2,2 | 6,6 | 14,2 | | |
| Batalha: tela de resultado | 2,5 | 7,3 | 15,9 | | |

O que a tabela diz, para este hardware:

- **720 linhas** é a maior resolução em que tudo o que foi medido cabe no
  limite. É o padrão do `run`. O trecho mais apertado é o menu de comandos da
  batalha, com 13,8 ms.
- **1080 linhas** segura a velocidade nas cenas leves e cai nos menus de
  Load e de Save e no menu de comandos da batalha, para perto de dois terços
  da velocidade.
- **1440 e 2160 linhas** não chegam à velocidade cheia nem com o personagem
  parado no campo.

O jogo desenha 30 quadros por segundo no campo (um a cada dois quadros de
vídeo); os números acima são por quadro de vídeo.

Como repetir essas medidas sem janela, com o executável `build/game/dwds_recomp`
chamado direto (os argumentos são os do toolkit):

- Use sempre uma **cópia** do memory card em `--memcard`, nunca
  `save_data/dwds.ps2`.
- `--press QUADRO:BOTÃO` e `--axis QUADRO:ly:VALOR:DURAÇÃO` roteirizam o
  controle (o personagem anda pelo analógico esquerdo, não pelo direcional).
- `--save-state QUADRO:ARQUIVO` grava um estado e `--load-state ARQUIVO`
  parte dele; com `--load-state`, os quadros das outras opções contam a
  partir do estado.
- `--frames-dir PASTA --frame-every N` grava quadros para ver onde o roteiro
  chegou.
- `PS2_TIME=+INÍCIO,QUANTOS` imprime o tempo médio por quadro do trecho,
  `PS2_SCALE=1..5` escolhe a resolução e
  `PS2_GPU_PROFILE=DE,ATÉ,ARQUIVO` grava o tempo de cada passo da GPU.

## Pendências

- Segunda sessão jogada pelo dono, agora a 720 linhas e com os 8 programas
  de VU1 traduzidos: batalha com animações de ataque, save e um lugar com
  muita animação. As linhas `[speed]` do log confirmam ou não as medidas
  feitas sem janela.
- Decisão do dono: aceitar 720 linhas como o teto prático neste hardware, ou
  abrir uma frente para otimizar o desenho por GPU do toolkit.
- Launcher pedido pelo dono: `./dwds run` passa a abrir por um launcher com
  escolha de resolução (até 4K) e de volume.
- Oferecer o patch `0002` (e o `0003`) ao toolkit: fica para depois da sessão
  jogada, e só com o pedido do dono.
- Outras plataformas: o port de referência já cobre Linux e Windows.

Menores da revisão, adiados para depois da sessão jogada:

- `.env` fora de UTF-8 termina em erro do Python, não numa linha `dwds: …`.
- `regen --explore` só olha o código de saída da exploração: uma exploração
  que não chega ao fim não é avisada.
- `smoke` não olha o código de saída do jogo, só o log e os quadros.
- Sem bash 4, a mensagem aponta para o `doctor` em vez de dizer
  `brew install bash`, e o `regen` sem `--explore` exige bash sem precisar.
- O resumo de velocidade do `run` é da sessão inteira; para um trecho, valem
  as linhas `[speed]` de `build/last-run.log`.
- `.env` com `export DWDS_ISO=` ou comentário na mesma linha não é entendido.

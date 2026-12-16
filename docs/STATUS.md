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

O `./dwds run` abre um launcher: uma janela nativa do macOS onde se escolhe a
imagem do jogo, a resolução (até 4K), a proporção, a tela cheia e o volume. A
lógica e o layout foram conferidos sem abrir janela; a janela de verdade e o
som ainda não foram vistos por uma pessoa (ver "Launcher", abaixo).

O projeto é independente: o toolkit e as regras do jogo estão copiados neste
repositório, sem submódulos (ver "Projeto independente", abaixo). As cópias
saíram destes commits:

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
| Toolkit | `./dwds setup` | `eerecomp` e `vurecomp` compilados para arm64 a partir de `toolkit/` |
| Geração | `./dwds regen --explore` | 95 unidades de C++ e 61 programas de VU1 (20 alvos de salto), os mesmos números do port de referência; nenhuma rodada extra de exploração foi necessária |
| Build | `./dwds build` | sem avisos; executável arm64 ligado a SDL2 e Metal |
| Boot sem janela | `./dwds smoke` | 3600 quadros, 12 imagens distintas, sem código faltando, sem chamada de sistema desconhecida e sem módulo do IOP faltando |
| Janela | `./dwds run --no-launcher --res 1080 -- --frames 900` | abre e fecha sozinha, desenha por WebGPU sobre Metal, 59,9 a 60,0 quadros por segundo em 16:9 a 1080 linhas; o memory card é montado vazio (o arquivo `save_data/dwds.ps2` só nasce quando o jogo grava no cartão) |
| Testes do toolkit | `./dwds test` | 8 de 8 no `ctest`, em arm64 |
| Launcher sem janela | `./dwds test` | compila sem avisos; no autoteste, as escolhas enviadas voltam iguais nas 15 combinações de resolução e proporção, com imagem de nome com espaços, aspas e acentos |
| Jogo pelo fluxo novo | `./dwds run --no-launcher --volume 0 --no-fullscreen -- --frames 600` | abre e fecha sozinho com código 0, a 60,1 quadros por segundo, com o áudio ativo; nada é gravado nas preferências |
| Testes do Python | `./dwds test` | todos passam, inclusive o do disco real |
| Instalação do zero | cópia só dos arquivos versionáveis numa pasta nova, sem submódulos: `./dwds doctor`, `./dwds install --iso`, `./dwds test --iso` | os três terminam com 0, baixando só a `wgpu-native`; os 12 quadros do smoke são os mesmos de antes da migração; nada gerado aparece no `git status` da cópia e nenhum arquivo versionado é alterado |

O que as imagens do `smoke` mostram, por quadro: 300 logo da Bandai Namco
Games; 600 logo da BEC; 900 vídeo de abertura; 1200 logo do título com o
aviso de copyright; 1500 tela título com o menu (Load, New Game, Option);
1800 "Now Loading"; 2100 a 3600 diálogos da introdução. A tela título bate
com a captura do port de referência.

## Não conferido

- A janela do launcher vista por uma pessoa: abrir na frente das outras,
  Enter, Esc, "Procurar…" e o seletor de arquivos.
- O volume ouvido por uma pessoa: 0% mudo, 50% mais baixo, 100% como antes.
- As resoluções de 1440 e 2160 linhas com janela.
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
  exige otimizar o desenho por GPU do toolkit (os passos `raster` e
  `upload`), que é mexer num subsistema do runtime. O dono pediu para começar
  essa frente em 2026-12-16; o que já se sabe está em "Otimização do desenho
  por GPU", abaixo.

## Projeto independente

Até 2026-12-16 o toolkit e o port de referência entravam como submódulos, e o
`setup` aplicava quatro patches por cima da cópia local do toolkit. A pedido
do dono, tudo o que o projeto usa foi copiado para dentro dele, e os projetos
de origem passaram a ser só referência: nunca são alterados.

- **O que foi copiado.** O toolkit inteiro, no estado "commit de origem mais
  os quatro patches", para `toolkit/` (124 arquivos, 1,5 MB), menos a pasta
  `docs/` dele (11 MB de vídeo de demonstração e notas de outros jogos) e o
  README, trocado por um nosso. Do port de referência, os dois arquivos que
  usávamos: `src/hooks/widescreen.cpp` e `config/probes.txt`. A lista de
  endereços dele está vazia no commit de origem.
- **O que saiu.** Os submódulos, a pasta `patches/`, a opção `--force` do
  `setup` e todo o código do `dwds` que cuidava de submódulos e patches. O
  `setup` não chama mais o git, e o git deixou de ser requisito do `doctor`.
- **Licenças.** Os avisos dos autores acompanham as cópias; a origem e os
  textos estão em `THIRD-PARTY-NOTICES.md`.
- **Como foi conferido.** A pasta `toolkit/` foi comparada arquivo a arquivo
  com a exportação do commit de origem mais os patches: só diferem o README e
  a pasta `docs/`. O jogo recompilado a partir da pasta nova produz, no
  `smoke`, os mesmos 12 quadros de antes, byte a byte. Um teste do Python
  (`tests/test_standalone.py`) recusa `.gitmodules`, a pasta `patches/` e
  qualquer menção a checkout de outro projeto nos arquivos nossos.
- **Achado no caminho.** Os 16 testes de `tests/test_machine.py` nunca
  rodavam: um apoio do teste se chamava `run`, o mesmo nome do método que o
  `unittest` usa para executar cada teste. Renomeado; os 16 passam.

## Mudanças no toolkit em relação ao original

Além das mudanças específicas do jogo que vieram do port de referência (17
arquivos, listados em `toolkit/README.md`):

| Onde | O que é | Conta na regra de parada |
|---|---|---|
| `toolkit/scripts/port.sh` | passa a respeitar `PS2_NINJA_JOBS`, para o build da exploração não esgotar a memória | não: é limite de paralelismo |
| `toolkit/runtime/src/gs/queue.cpp` e `toolkit/tests/render_queue_wake_test.cpp` | correção de macOS nº 1 (abaixo) | sim |
| `toolkit/tests/gt3_state_test.cpp` | teste desatualizado do toolkit (abaixo) | não: não é de macOS |
| `toolkit/runtime/src/iop/spu2.cpp`, `spu2.hpp` e `toolkit/tests/spu2_volume_test.cpp` | volume do jogo pela variável `PS2_VOLUME` (ver "Launcher") | não: é recurso novo |

## Correções de macOS

### 1. A thread de desenho não era acordada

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
  o efeito não foi medido.

## Outros achados no toolkit

### O teste `gt3_state` estava desatualizado

No commit de origem, o teste espera a versão 7 do formato de estado e trata a 8
como inválida, mas o runtime grava a versão 8 (que guarda o nome do programa
ativo), e o teste não registra nenhuma unidade de código, o que o carregamento
da versão 8 exige. A falha vem do próprio texto do teste, em qualquer sistema:
não aponta para ponto flutuante nem para código gerado.

A mudança atualiza o teste (versão 8, versões inválidas 0, 1 e 9, uma unidade
registrada) e mantém todas as outras conferências. Com ela, o teste confere
salvar e carregar estado em arm64 e passa.

## Launcher

Pedido do dono: o jogo sempre abre por um launcher, com resolução até 4K,
volume e a opção de procurar o arquivo da imagem.

- **A janela** é um programa Swift/AppKit de um arquivo
  (`launcher/macos/main.swift`), compilado pelo `./dwds build` com o `swiftc`
  das Command Line Tools. Ela recebe os valores iniciais por argumentos e
  devolve as escolhas em uma linha de JSON; não lê nem grava arquivo nenhum.
- **O `dwds`** cuida do resto: lembra as escolhas em
  `save_data/settings.json`, confere a imagem escolhida antes de abrir o
  jogo (se não é o disco suportado, a janela volta com o motivo), grava a
  imagem nova no `.env` e abre o jogo.
- **O volume** é aplicado no runtime, nas amostras entregues para tocar, com
  ganho de (volume / 100)². Em 100 as amostras não são tocadas, e o som é o
  de antes, bit a bit. O que o jogo lê de volta do chip de som e a gravação
  de `PS2_DUMP_AUDIO` ficam sem o ganho.
- **Para scripts**, `./dwds run --no-launcher` abre o jogo direto, com as
  últimas escolhas mais as opções dadas, sem gravar nada.

Como foi conferido, sem abrir a janela do launcher:

- A conta do volume tem um teste sintético no toolkit (`spu2_volume`).
- A lógica do `dwds` tem testes do Python sem processo real: preferências,
  gravação do `.env`, protocolo com a janela e o fluxo inteiro do `run`
  (cancelar, imagem ausente, arquivo que sumiu, disco errado seguido de um
  certo, imagem trocada, `--no-launcher`).
- Não conseguir gravar as preferências ou o `.env` vira um aviso no terminal,
  e o jogo abre assim mesmo.
- O programa da janela roda no `./dwds test` com `--self-test`: monta os
  mesmos controles, não mostra nada e devolve as escolhas lidas dos
  controles.
- O layout foi conferido por imagem: `--self-test --snapshot ARQUIVO` grava
  um PNG da janela montada. Vistos assim: sem imagem escolhida, com imagem,
  e com o aviso em vermelho de disco recusado, no modo escuro do sistema.
- Os 12 quadros do `smoke` continuam idênticos, byte a byte, aos de antes.

O que essa conferência não cobre está em "Não conferido": a janela de
verdade na tela e o som.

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

## Otimização do desenho por GPU

Frente pedida pelo dono em 2026-12-16, para resoluções acima de 720 linhas.
Até aqui só há investigação; nenhum código do desenho mudou.

**Como o desenho funciona.** A memória de vídeo do console (4 MB) vive na
GPU, ampliada: cada palavra tem escala² cópias, uma por amostra. O desenho é
um rasterizador em compute shader (`toolkit/runtime/src/gs/gpu/gs.wgsl`): as
primitivas de um lote são separadas por tiles de 16 x 16 amostras na CPU
(`gpu.cpp`), e cada amostra percorre, em ordem, as primitivas do seu tile,
com textura, teste de alfa, de profundidade e mistura calculados amostra a
amostra. O custo cresce com o número de amostras, ou seja, com escala².

**Onde o tempo vai**, no trecho mais pesado medido (menu de comandos da
batalha), pelo perfil por comando (`PS2_GPU_PROFILE`). O perfil mede cada
comando num passo próprio, o que infla os valores absolutos; valem as
proporções:

| Passo | 480 | 1080 | 2160 (4K) |
|---|---|---|---|
| `raster` (desenho) | 75% | 78% | 78% |
| `upload` (texturas enviadas pelo jogo) | 10% | 17% | 18% |
| `load_clut` (paletas) | 10% | 4% | 2% |
| `decode` e `snapshot` | 5% | 2% | 1% |

- Um quadro desse menu tem 263 lotes de desenho, 322 envios de textura e 307
  cargas de paleta.
- No `raster`, o que pesa são os retângulos de tela cheia (fundo, painéis
  translúcidos, efeito que lê a própria tela): cada um toca todas as amostras
  da tela, e há vários por quadro. A geometria 3D (um lote com 6,4 mil
  triângulos) pesa pouco em resolução alta.
- O `upload` grava cada texel escala² vezes, embora as cópias sejam iguais:
  o custo dele cresce com a resolução sem necessidade.

**Quanto falta.** O tempo por quadro cresce perto de 2,0 ms por unidade de
escala² nesse menu (1,4 ms no campo), sobre uma parte fixa de 5,6 ms. Para
caber em 16,7 ms, o custo por amostra precisa cair cerca de 1,6 vez a 1080
linhas, 2,9 vezes a 1440 e 4,6 vezes a 2160.

**Experimento: quanto custa o `upload` gravar uma cópia por amostra.** Numa
cópia de rascunho do projeto, fora da árvore, o `upload` passou a gravar cada
amostra duas vezes. A imagem não muda, e a diferença de tempo é o custo dessa
gravação. Tempo por quadro, sem janela, em ms:

| Trecho | Resolução | Normal | Gravando em dobro | Diferença |
|---|---|---|---|---|
| Batalha: menu de comandos | 480 | 7,8 | 8,0 | 0,2 |
| Batalha: menu de comandos | 1080 | 24,7 | 32,5 | 7,8 |
| Batalha: menu de comandos | 2160 | 56,2 | 78,0 | 21,8 |
| Campo, parado | 1080 | 14,5 | 22,6 | 8,1 |
| Campo, parado | 2160 | 39,7 | 55,4 | 15,7 |

A 1080 linhas, a gravação por amostra das texturas custa perto de 8 ms por
quadro nos dois trechos: mais da metade do quadro no campo e um terço no menu
da batalha. É bem mais do que a proporção do perfil sugeria. As texturas são
quase todas de paleta (4 ou 8 bits por texel), em que vários texels dividem
a mesma palavra da memória, e cada cópia é gravada com duas operações
atômicas nessa palavra.

**Estimativa, ainda não medida:** se o `upload` gravar uma cópia só de cada
texel, sobra um nono desse custo a 1080 linhas. O menu da batalha iria de
24,7 para perto de 18 ms e o campo de 14,5 para perto de 7 ms.

Um atalho foi testado e descartado: gravar só a primeira amostra sem mudar
quem lê. O desenho passa a ler lixo nas outras amostras, a imagem sai errada
e o quadro fica mais lento (28,9 ms no menu da batalha a 1080). A mudança
certa precisa tratar junto todos os leitores da memória de vídeo.

**Caminhos**, do mais promissor para o menos:

1. `upload` que não depende da escala: gravar uma cópia só de cada texel
   enviado. As páginas que só receberam envios têm todas as amostras iguais,
   e o runtime já sabe quais são (é assim que ele decide pré-decodificar
   texturas). Falta: os leitores (textura, tela, cópias dentro da memória de
   vídeo) usarem a primeira amostra nessas páginas, as amostras serem
   replicadas quando uma página dessas passa a ser desenhada, e os estados
   salvos continuarem válidos.
2. Menos trabalho fixo por amostra no `raster`: o estado de cada primitiva é
   decodificado de novo em cada amostra, e num retângulo de tela cheia com
   textura sem filtro as amostras de um mesmo pixel refazem a mesma conta.
3. Tiles já cobertos por um retângulo opaco posterior do mesmo lote não
   precisam das primitivas anteriores.

A imagem do jogo sem janela é determinística: toda mudança no desenho é
conferida comparando os quadros, byte a byte, com os de antes, em cada
resolução.

## Pendências

- Segunda sessão jogada pelo dono, agora a 720 linhas e com os 8 programas
  de VU1 traduzidos: batalha com animações de ataque, save e um lugar com
  muita animação. As linhas `[speed]` do log confirmam ou não as medidas
  feitas sem janela.
- O dono conferir o launcher e o volume (lista em "Não conferido").
- Otimização do desenho por GPU: experimentar os caminhos da seção acima.
- Outras plataformas: o port de referência já cobre Linux e Windows.

Menores da revisão, adiados para depois da sessão jogada:

- `regen --explore` só olha o código de saída da exploração: uma exploração
  que não chega ao fim não é avisada.
- `smoke` não olha o código de saída do jogo, só o log e os quadros.
- Sem bash 4, a mensagem aponta para o `doctor` em vez de dizer
  `brew install bash`, e o `regen` sem `--explore` exige bash sem precisar.
- O resumo de velocidade do `run` é da sessão inteira; para um trecho, valem
  as linhas `[speed]` de `build/last-run.log`.
- `.env` com `export DWDS_ISO=` ou comentário na mesma linha não é entendido.

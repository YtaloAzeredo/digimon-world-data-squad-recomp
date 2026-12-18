# Estado do port para macOS

## Estado

O jogo é gerado, compilado e aberto no macOS (Apple Silicon) a partir do
código e da imagem do disco, pela linha de comando `dwds`. Sem janela, ele vai
do boot aos diálogos da introdução do New Game. Com janela, abre pela GPU
(Metal) a 60 quadros por segundo nos logos e no vídeo de abertura.

O dono jogou uma sessão (novo jogo, primeira área, batalha e save) e disse
que tudo funcionou: imagem, som, controle e save. Houve quedas de quadros com
engasgos no som em animações de ataque na batalha, ao salvar e em lugares com
muita animação. A causa principal era o custo da resolução de 1080 linhas na
placa de vídeo, e o padrão do `run` desceu para 720 linhas. Com o desenho
otimizado, o dono jogou de novo a 1080 linhas, sem quedas, e o padrão voltou
para 1080. A investigação está em "Sessão jogada", a sessão nova em "Segunda
sessão jogada" e as medidas em "Desempenho", abaixo.

O `./dwds run` abre um launcher: uma janela nativa do macOS onde se escolhe a
imagem do jogo, a resolução (até 4K), a proporção, a tela cheia e o volume. A
lógica e o layout foram conferidos sem abrir janela, e o dono testou e aprovou
o launcher em 2026-12-16 (ver "Launcher", abaixo).

O foco do projeto é só macOS, por decisão do dono em 2026-12-16.

O `./dwds app` gera um app para distribuir, em `.dmg`, sem nada do jogo
dentro: o código é convertido no Mac de quem joga. O dono abriu o app, processou
o disco, jogou e salvou, e aprovou em 2026-12-17 (ver "App para macOS",
abaixo).

O projeto se chama `dwds-recomp` e o app, "DWDS Recomp", por decisão do dono em
2026-12-17. O nome do jogo ficou só nos textos que explicam com qual jogo o
projeto funciona e nos créditos.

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
| Testes do toolkit | `./dwds test` | 17 de 17 no `ctest`, em arm64 |
| App | `./dwds app` e `./dwds test` | `.dmg` de 41 MB; o disco é processado a partir do `.dmg` montado só para leitura, e os 12 quadros são idênticos aos do `smoke` |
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

- As resoluções de 1440 e 2160 linhas jogadas por uma pessoa: com janela só
  foi medida a velocidade.
- Teclado e controle físico, um a um: a sessão jogada usou um deles e não
  foi dito qual.
- A velocidade com janela trecho a trecho: só o menu de comandos da batalha
  foi medido em separado. A segunda sessão jogada não teve quedas nos lugares
  que antes engasgavam, mas o log não separa as cenas.
- Uma sessão longa a 1080 linhas, com a máquina quente: a segunda sessão durou
  seis minutos.
- O jogo a 720 linhas visto por uma pessoa (as sessões jogadas foram a 1080).
- Tela cheia e 4:3.
- O app baixado pelo navegador e liberado em Ajustes (o que foi testado veio
  direto do build).
- O app no macOS 13.3 a 15, em outros chips e num Mac sem as Command Line
  Tools.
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
- **O que foi feito na hora.** O padrão do `run` passou de 1080 para 720
  linhas, como previa o design ("se não der em 1080, o padrão desce para a
  maior resolução que atingir").
- **O que foi feito depois.** O desenho por GPU do toolkit foi otimizado, a
  pedido do dono (ver "Otimização do desenho por GPU", abaixo), e o padrão
  voltou para 1080 linhas.

## Segunda sessão jogada

Jogada pelo dono em 2026-12-16, com o desenho otimizado e os programas de VU1
da primeira sessão traduzidos, a 1080 linhas e em 21:9, com janela.

- **Resultado**, segundo o dono: 1080 foi muito bem. Ele passou pelos mesmos
  lugares que engasgavam na primeira sessão, e desta vez rodaram normalmente.
- **O que o log mostra.** 21743 quadros, seis minutos. Nas 71 linhas
  `[speed]`, uma a cada cinco segundos, a média é 60,0 quadros por segundo e a
  menor é 58,6. O memory card foi gravado no fim da sessão, sem queda.
- **O que mudou.** O padrão do `run` voltou de 720 para 1080 linhas. Quem já
  tem escolhas guardadas em `save_data/settings.json` continua com elas.
- **O que sobrou.** A sessão encontrou mais 1 programa de VU1 que o build não
  tinha. Ele roda no interpretador até o próximo `./dwds regen && ./dwds build`.
  Apareceu em um só intervalo de cinco segundos do log, a 30 chamadas por
  segundo, e esse intervalo ficou em 60,2 quadros por segundo.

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
| `toolkit/host/game_library.cpp`, `toolkit/host/main.cpp`, `toolkit/recomp/vurecomp.cpp` e os testes deles | código do jogo numa biblioteca e programas de VU1 por lista (ver "App para macOS") | não: é recurso novo |
| `toolkit/runtime/src/iop/sio2.cpp`, `sio2.hpp`, `toolkit/runtime/src/system.cpp` e `toolkit/tests/memory_card_test.cpp` | três perdas de save (ver "Memory card", abaixo) | não: o defeito não é de macOS |
| `toolkit/host/controls.cpp`, `controls_panel.mm`, `window.cpp` e os testes deles | lista de controles durante o jogo (ver "Launcher") | não: é recurso novo |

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

### Memory card: três jeitos de perder o save

Vinham do original e foram achados na revisão do app, em 2026-12-17. Valem
para o `./dwds run` e para o app. Cada um tem um teste que falhava antes
(`toolkit/tests/memory_card_test.cpp`).

- **Disco cheio durante a gravação.** O cartão era gravado por cima do antigo:
  faltando espaço no meio, sobrava um arquivo cortado, sem nova tentativa.
  Agora a gravação vai para um arquivo ao lado, que só toma o lugar do antigo
  quando está completo, e o que falhou é tentado de novo.
- **Fechar logo depois de salvar.** O cartão só vai para o disco 50 quadros
  depois da última escrita do jogo, e nada o gravava ao fechar. Agora ele é
  gravado ao fechar, se o jogo já parou de escrever há 10 quadros. Fechar no
  meio da gravação mantém o cartão anterior inteiro.
- **Cartão de outro tamanho.** Um cartão de 16 MB ou mais era lido pela metade
  e cortado na primeira gravação. Agora só são aceitos cartões de 8 MB
  (8.650.752 bytes); com outro tamanho o jogo não abre, e o arquivo não é
  tocado.

Se o último save não chegou ao disco, o app e o `./dwds run` avisam ao fechar.
O dono salvou dentro do jogo com essa mudança em 2026-12-17, e o jogo carregou o
cartão ao abrir de novo.

## Launcher

Pedido do dono: o jogo sempre abre por um launcher, com resolução até 4K,
volume e a opção de procurar o arquivo da imagem.

- **A janela** é um programa Swift/AppKit (`launcher/macos/`), compilado pelo
  `./dwds build` com o `swiftc` das Command Line Tools. Ela recebe os valores iniciais por argumentos e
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

A janela de verdade na tela e o som, que essa conferência não cobre, foram
testados e aprovados pelo dono em 2026-12-16.

**Pasta do save e controles**, pedidos pelo dono em 2026-12-17, valem para o
`./dwds run` e para o app:

- "Abrir pasta do save" cria a pasta se preciso e a mostra no Finder, com o
  `dwds.ps2` selecionado quando ele existe.
- "Controles" troca o conteúdo da janela pela lista de teclas; "Voltar" devolve
  a mesma tela, com as escolhas como estavam. Um teste compara a lista com o
  mapa de teclas de `toolkit/host/window.cpp`.
- Os testes clicam nos dois botões sem abrir janela nem Finder
  (`tests/launcher_app/main.swift`), e o layout foi visto por imagem.
- **A janela não mudava de tamanho.** Ela ficava sempre com a altura inicial:
  ao receber uma tela, redimensionava a tela para o próprio tamanho antes de o
  código ler o tamanho dela. A tela de controles, mais alta, ficou cortada e sem
  o "Voltar" à vista (relato do dono); o aviso em vermelho também cortava o
  rodapé, e as telas menores sobravam em branco. Os PNGs não pegavam isso
  porque desenham a tela fora da janela. Agora o teste compara o tamanho da
  janela com o da tela mostrada.

**Controles durante o jogo**, pedido pelo dono em 2026-12-18. Os botões da
janela foram testados e aprovados por ele no mesmo dia.

- A tecla Tab mostra e esconde a lista de controles por cima do jogo, no canto
  de cima à direita. O jogo não pausa. O `run` e o app passam a tecla em
  `PS2_HELP_KEY`; sem a variável, não há tecla.
- A lista é uma janela filha da janela do jogo, sem borda, que não recebe mouse
  nem teclado. Ela sai das teclas em uso, inclusive as trocadas por
  `PS2_KEYMAP`.
- Com Command apertado a tecla é ignorada, para não reagir ao Command+Tab.
- Uma tecla trocada por `PS2_KEYMAP` para o mesmo valor do padrão passa a
  valer como o padrão (antes, o analógico direito perdia o teclado numérico).
- Conferido sem janela: o conteúdo da lista (`controls`) e o desenho dela num
  PNG (`controls_panel`), no `ctest`.
- O dono testou a lista no jogo e aprovou em 2026-12-18. No Mac dele o F11
  sozinho não troca a tela cheia e Command+F11 troca, então a lista, a tela
  "Controles" e o README dizem "F11 ou Command + F11".

## App para macOS

Pedido do dono em 2026-12-17: um app público, baixado em `.dmg` do GitHub, em
que os arquivos convertidos do jogo são gerados no Mac de quem joga, ao clicar
em "Jogar", com o aviso de que isso só acontece na primeira vez.

**Como funciona.**

- O executável `dwds-game` tem o runtime, os hooks, a SDL2 e a `wgpu-native`,
  e nenhum código do jogo. Ele carrega o código convertido de uma biblioteca
  indicada por `PS2_GAME_LIB` (`toolkit/host/game_library.cpp`). Sem conseguir
  carregar, termina com o código 3, e o launcher descarta a biblioteca.
- O app leva o `eerecomp`, o `vurecomp`, o `clang` e o `ld64.lld`. Os
  cabeçalhos de C++ são mínimos e nossos (`launcher/conversion/include/`),
  então não é preciso ter Command Line Tools.
- Os programas de VU1 eram lidos de arquivos gravados jogando, que têm bytes
  do jogo. O `vurecomp` ganhou `--describe`, que troca esses arquivos por uma
  lista de endereços e hashes (`config/vu1-programs.txt`, 50 programas), e
  `--programs`, que os reconstrói a partir do executável do disco. A saída é
  idêntica à do modo antigo.
- A lista tem o programa de VU1 encontrado na segunda sessão jogada, que o
  build do projeto ainda não traduziu, por decisão do dono.
- A biblioteca fica numa pasta com o nome da impressão digital do conversor.
  Uma versão nova do app com conversor igual não processa de novo. Um SHA-256
  ao lado é conferido a cada "Jogar": um `.dylib` cortado derruba o processo
  em vez de dar erro.

**Medidas**, num Mac com chip Apple M4: a conversão leva de 28 a 32 segundos e
gera 14 MB. Com o código convertido pelo compilador do app, o tempo por quadro
a 1080 linhas é o mesmo do build do projeto (título 6,66 ms, campo 6,30,
batalha 11,19). O LLVM compila em 17 minutos, só na primeira vez que se gera o
app.

**Conferência do pacote.** O `./dwds app` não gera o `.dmg` se achar, em
qualquer arquivo, um executável de PS2, uma imagem de disco, código convertido,
64 bytes seguidos do executável do disco, um arquivo compactado ou um caminho
da máquina que gerou.
Ela já pegou três coisas:

- A SDL2 guardava o caminho da pasta de compilação, com o nome do usuário.
  Corrigido com `-ffile-prefix-map`.
- O mapa de depuração do linker guardava o caminho da `wgpu-native`. Corrigido
  com `-Wl,-S`.
- 128 bytes iguais entre o executável do disco e o nosso: a tabela de potências
  de dez (1, 10, 100…) em ponto flutuante, que toda biblioteca C traz. Não é
  do jogo. A conferência ignora essa tabela, e só ela, calculada no código.

**Primeira abertura.** O app não é notarizado. Um app de teste, baixado pelo
navegador e liberado em Ajustes, conseguiu rodar o compilador de dentro dele no
macOS 26.5.1.

**A versão 0.1.0 publicada não abre.** Baixada do GitHub pelo dono em
2026-12-18, ela mostra "is damaged and can't be opened", sem a opção "Abrir
Mesmo Assim". A assinatura estava inválida dentro do `.dmg`: o arquivo
`Licença do projeto.txt` era assinado com o "ç" numa forma (NFC), e o `.dmg`,
que usa HFS+, regrava o nome na outra (NFD). Para o macOS o arquivo assinado
sumiu e apareceu outro. Nada pegou isso porque a assinatura só era conferida na
pasta local, antes de gerar o `.dmg`, e porque o Gatekeeper só confere o que vem
da internet. O arquivo virou `dwds-recomp.txt`, e o `./dwds app` passou a montar
o `.dmg` e conferir a assinatura lá dentro; com o nome antigo ele falha com o
mesmo erro do macOS. A assinatura do `.dmg` novo confere. O app novo baixado
pelo navegador ainda **não foi conferido**. A correção sai como versão 0.1.1; a
0.1.0 foi tirada do ar.

**Mudança que vale também para o `./dwds run`.** O código do jogo é registrado
antes de abrir a janela, para um dado danificado não piscar uma janela vazia.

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
| Campo de Walter Island, parado | 2,7 | 3,9 | 6,7 | 10,3 | 15,1 |
| Batalha: menu de comandos | 4,6 | 7,3 | 11,7 | 17,3 | 24,8 |

Estes trechos só foram medidos antes da otimização do desenho (seção
abaixo); hoje devem custar menos, mas não foram refeitos:

| Trecho | 480 | 720 | 1080 |
|---|---|---|---|
| Menu de Load | 4,2 | 10,6 | 22,1 |
| Menu de Save | 4,9 | 11,9 | 24,8 |
| Batalha: ataque "Pepper Breath" | 2,4 | 6,8 | 14,3 |
| Batalha: derrota do inimigo | 2,2 | 6,6 | 14,2 |
| Batalha: tela de resultado | 2,5 | 7,3 | 15,9 |

Com janela, em 16:9, sem som, no menu de comandos da batalha (o trecho mais
pesado medido), com a máquina descansada, por cerca de 15 segundos:

| Resolução | Antes da otimização | Agora |
|---|---|---|
| 1080 | não medido | 60 fps |
| 1440 | 24 fps | 49 a 51 fps |
| 2160 (4K) | não medido | 35 a 37 fps |

O que as tabelas dizem, para este hardware:

- **1080 linhas** cabe na velocidade cheia no campo e no menu de comandos da
  batalha, e é o padrão do `run`.
- **1440 linhas** fica um pouco abaixo da velocidade cheia no trecho mais
  pesado; **2160 linhas**, bem abaixo. No campo, as duas cabem no limite sem
  janela; com janela, não foi medido.
- **Com a máquina quente tudo cai.** Depois de mais de dez minutos de medidas
  pesadas seguidas, o mesmo trecho com janela deu 10 a 16 fps a 1440 linhas e
  8 a 12 fps na versão antiga. Após 4 minutos de descanso, voltou aos números
  da tabela. Numa sessão longa, conte com menos do que a tabela mostra.
- A janela custa perto de 2,5 ms por quadro a mais do que a medida sem
  janela.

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

Frente pedida pelo dono em 2026-12-16, para resoluções acima de 720 linhas,
que eram o padrão na época.

**Como o desenho funciona.** A memória de vídeo do console (4 MB) vive na
GPU, ampliada: cada palavra tem escala² cópias, uma por amostra. O desenho é
um rasterizador em compute shader (`toolkit/runtime/src/gs/gpu/gs.wgsl`): as
primitivas de um lote são separadas por tiles de 16 x 16 amostras na CPU
(`gpu.cpp`), e cada amostra percorre, em ordem, as primitivas do seu tile,
com textura, teste de alfa, de profundidade e mistura calculados amostra a
amostra. O custo cresce com o número de amostras, ou seja, com escala².

**Resultado**, sem janela, em ms por quadro, antes e depois, medidos na mesma
sessão:

| Trecho | 1080 | 1440 | 2160 (4K) |
|---|---|---|---|
| Campo, parado | 16,3 → 6,7 | 25,0 → 10,3 | 38,7 → 15,1 |
| Batalha: menu de comandos | 25,8 → 11,7 | 39,8 → 17,3 | 58,7 → 24,8 |

**O que mudou no desenho:**

1. **Textura enviada é gravada uma vez só.** Uma página que só recebeu envios
   tem todas as amostras iguais, então só a primeira é gravada, e quem lê
   consulta um mapa de páginas. Quando a página passa a ser desenhada, as
   amostras são replicadas antes (`spread`). Ao salvar um estado tudo é
   replicado, e o formato do arquivo não muda.
2. **Programa de desenho especializado.** O shader decidia de novo, em cada
   amostra, o formato, a mistura e os testes de cada primitiva. Agora o que é
   igual no lote inteiro vira constante de compilação. Foi o maior ganho.
   Com janela, os programas são compilados em segundo plano, e o genérico
   desenha até ficarem prontos. `PS2_GPU_PROGRAMS=0` desliga.
3. **Controle por grupo de bits.** O jogo guarda texturas de 4 bits nos 8
   bits livres da profundidade de 24. Esses bits passaram a ser acompanhados
   à parte, e mexer num grupo não fecha mais o lote que usa o outro.
4. **Mistura de textura com os quatro canais de uma vez**: cerca de 7%.
5. **Gravação parcial com uma operação atômica**, e nenhuma quando o valor
   não muda: cerca de 4% na batalha.
6. **Espaço maior para texturas decodificadas** (64 MB), que enchia no meio
   do quadro da batalha: cerca de 1%.

**Erros herdados corrigidos**, cada um com um teste que falhava antes:

- O cache de texturas descartava entradas que não seriam sobrescritas. Uma
  textura vista pela segunda vez esvaziava o cache ou forçava um envio à GPU:
  na batalha, 4390 envios caíram para 130 no mesmo trecho.
- Uma textura que não começa no início de uma página ignorava a última página
  ao perguntar se aquilo já tinha sido desenhado.

**A imagem.** Até o primeiro passo os quadros eram idênticos aos de antes,
byte a byte. Os programas especializados e a mistura nova mudam o
arredondamento: nas 11 combinações de trecho e resolução comparadas, no pior
quadro 12 pixels diferem, sempre por 1 nível em 255. Essa é a tolerância
aceita para mudanças no desenho.

**Testado e descartado**, para não repetir:

- Juntar num lote só as letras do menu, que o jogo envia e desenha uma a uma
  (cerca de 300 lotes por atualização): nenhum ganho a 2160 linhas.
- Guardar cor e profundidade em variáveis locais durante o tile: nenhum ganho.
- Decodificar só o retângulo usado da textura, calcular as coordenadas uma
  vez só e fazer a conta de cor com os canais juntos: dentro do ruído.
- Cortar retângulos opacos encobertos: não existem nos trechos medidos. O
  lote que parecia ser isso é o cenário, em triângulos.
- A estimativa antiga de ganhar 8 ms só com o passo 1 estava errada: ele
  rendeu perto de 1,3 ms no campo e 0,5 ms na batalha, a 1080 linhas.

**Onde o tempo vai agora**, na batalha a 2160 linhas, desligando o desenho
por partes (medido antes dos itens 4 e 5, total de 26,3 ms):

| Parte | ms |
|---|---|
| Fora do desenho: envios, paletas e processador | 5,3 |
| Percorrer a lista de primitivas do tile | 3,6 |
| Cobertura e interpolação | 4,8 |
| Textura | 6,5 |
| Testes, mistura e gravação | 6,1 |

Não há mais um custo dominante. Chegar a 60 fps a 2160 linhas na batalha pede
outra abordagem, como calcular a textura uma vez por pixel e não por amostra,
o que muda a imagem e é decisão do dono.

**Como medir sem se enganar.** A máquina esquenta em poucos minutos de carga e
os números pioram. Use execuções curtas, com pausa, alternando as versões
comparadas, e confira a imagem antes de acreditar num ganho.

## Pendências

- O dono publicar o `.dmg` nas Releases do GitHub.
- O dono jogar uma sessão longa a 1080 linhas e uma a 1440, olhando a imagem e
  a velocidade.

Menores da revisão, adiados para depois da sessão jogada:

- `regen --explore` só olha o código de saída da exploração: uma exploração
  que não chega ao fim não é avisada.
- `smoke` não olha o código de saída do jogo, só o log e os quadros.
- Sem bash 4, a mensagem aponta para o `doctor` em vez de dizer
  `brew install bash`, e o `regen` sem `--explore` exige bash sem precisar.
- O resumo de velocidade do `run` é da sessão inteira; para um trecho, valem
  as linhas `[speed]` de `build/last-run.log`.
- `.env` com `export DWDS_ISO=` ou comentário na mesma linha não é entendido.

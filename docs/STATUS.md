# Estado do port para macOS

## Estado

O jogo é gerado, compilado e aberto no macOS (Apple Silicon) a partir do
código e da imagem do disco, pela linha de comando `dwds`. Sem janela, ele vai
do boot aos diálogos da introdução do New Game. Com janela, abre pela GPU
(Metal) a 60 quadros por segundo nos logos e no vídeo de abertura.

Ainda falta uma pessoa jogar: imagem, som, controle, save e velocidade dentro
do jogo não foram conferidos.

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

- Imagem vista por uma pessoa na janela (só os quadros sem janela foram
  olhados).
- Som.
- Teclado e controle.
- Salvar e carregar no memory card.
- Velocidade na primeira área e em batalha.
- Tela cheia, 4:3, 21:9 e as resoluções diferentes de 1080.
- O projeto numa pasta com espaços no caminho (a imagem com espaços no
  nome foi conferida).
- Macs com Intel.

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
subsistema, os testes sintéticos passam em arm64 e a velocidade medida até
aqui é a de 60 quadros por segundo.

## Desempenho

| Trecho | Proporção e resolução | Quadros por segundo |
|---|---|---|
| Logos e vídeo de abertura (900 quadros) | 16:9, 1080 | 59,9 a 60,0 |

Falta medir na primeira área e numa batalha, depois de uma sessão jogada e de
`./dwds regen && ./dwds build` para compilar os programas de VU1 anotados. O
combinado é 60 quadros por segundo em 1080; se não der, o padrão do `run`
desce para a maior resolução que atingir.

## Pendências

- Sessão jogada pelo dono: novo jogo, primeira área, batalha, salvar, fechar,
  abrir de novo e carregar; imagem, som e controle.
- Medir a velocidade nesse trecho e fixar a resolução padrão.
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

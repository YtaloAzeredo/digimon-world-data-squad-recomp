# dwds-recomp

Port nativo do *Digimon World Data Squad* (PlayStation 2, NTSC-U,
`SLUS-215.98`) para macOS em Apple Silicon, feito por recompilação estática.

> **Estado.** O jogo compila, abre e é jogável no macOS a partir do código:
> uma sessão com novo jogo, primeira área, batalha e save funcionou, com
> imagem, som e controle. O padrão é 1080 linhas, que mantém 60 quadros por
> segundo no Mac usado nas medidas. Os detalhes ficam em
> [docs/STATUS.md](docs/STATUS.md).

## Para que serve

Jogar o *Digimon World Data Squad* no Mac como um programa nativo, sem
emulador de CPU, a partir do disco que você já tem.

Você precisa do seu próprio disco. Nada do jogo está neste repositório: nem a
imagem, nem o executável, nem o código gerado a partir dele.

Há dois jeitos de jogar: com o **app**, que não exige instalar nem compilar
nada (ver "Jogar com o app", abaixo), ou a partir do código (ver "Como rodar a
partir do código").

## Como funciona

- **Recompilação estática.** O código do jogo (MIPS R5900) é traduzido para
  C++ antes do build, a partir da imagem do seu disco. Um runtime faz o papel
  do resto do console: sistema, som, vídeo, controle e memory card. Não é uma
  cópia perfeita do PS2: é o suficiente para este jogo rodar.
- **Toolkit.** O recompilador e o runtime ficam em `toolkit/`. O vídeo é
  desenhado pela GPU (Metal no macOS).
- **Regras do jogo.** O hook de widescreen fica em `src/hooks/` e os
  endereços em `config/`.
- **Linha de comando.** O `dwds` (em `tools/`) confere o disco, prepara,
  gera, compila, roda e testa. O build do jogo para macOS é o
  `CMakeLists.txt` da raiz.

**O projeto é independente.** Tudo o que ele precisa está neste repositório:
não há submódulos nem dependência de outro repositório continuar no ar. O
toolkit e as regras do jogo nasceram como cópias de dois projetos de código
aberto, que seguem sendo só referência e nunca são alterados por aqui. A
origem, as licenças e o que mudou em relação a eles estão em
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) e em
[toolkit/README.md](toolkit/README.md). De fora vêm apenas duas bibliotecas:
a `wgpu-native`, baixada pelo `setup`, e a SDL2, instalada pelo Homebrew. Só
para gerar o app, o `./dwds app` baixa e compila também o LLVM e uma SDL2
própria.

**O app não traz o jogo.** Ele leva o runtime, o recompilador e um compilador
pequeno (LLVM). O código do jogo é convertido no Mac de quem joga, a partir da
imagem escolhida, na primeira vez que se clica em "Jogar". Antes de gerar o
`.dmg`, o `./dwds app` confere que não há nada do jogo dentro dele e se recusa
a continuar se achar.

Tudo o que é gerado na sua máquina vai para pastas fora do git:

| Pasta | O que guarda |
|---|---|
| `build/game-data/` | link para a sua imagem, executável extraído do disco, endereços e programas de VU1 anotados |
| `build/generated/` | C++ gerado a partir do jogo |
| `build/game/` | o executável `dwds_recomp` |
| `build/launcher/` | o launcher compilado (`dwds-launcher`) |
| `toolkit/build/` | as ferramentas do toolkit (`eerecomp`, `vurecomp`) e o build usado pela exploração |
| `toolkit/third_party/wgpu-native/` | a biblioteca de GPU baixada pelo `setup` |
| `build/app/` | o app e o `.dmg`, o LLVM e a SDL2 compilados para ele, e a conferência do app |
| `build/smoke/` | log e quadros da checagem sem janela |
| `build/last-run.log` | log da última execução com janela |
| `build/runs/` | logs das execuções anteriores, um por execução |
| `save_data/` | memory card (`dwds.ps2`), escolhas do launcher (`settings.json`) e estados de depuração (`states/`) |

## Jogar com o app

As versões publicadas ficam em
[Releases](https://github.com/YtaloAzeredo/dwds-recomp/releases). O `.dmg`
também pode ser gerado a partir do código, com `./dwds app` (ver "Gerar o
app").

Precisa de um Mac com chip da Apple (M1 ou mais novo), macOS 13.3 ou mais novo
e da imagem (`.iso`) do seu disco **NTSC-U, `SLUS-215.98`**.

1. Abra o `.dmg` e arraste o app para Aplicativos.
2. **Primeira abertura.** O app não tem a assinatura paga da Apple, então o
   macOS bloqueia a primeira abertura. Abra o app, feche o aviso sem mover
   para o Lixo, vá em Ajustes do Sistema → Privacidade e Segurança, desça até
   Segurança e clique em "Abrir Mesmo Assim". Só é preciso uma vez. O mesmo
   passo a passo está no `LEIA-ME.txt` do `.dmg`.
3. Em "Procurar…", escolha a imagem do disco. Se ela estiver em Documentos,
   Transferências ou num disco externo, o macOS pede permissão para o app ler
   a pasta.
4. Clique em "Jogar". Na primeira vez aparece "Processando dados do jogo…",
   com o progresso e o botão "Cancelar"; isso não usa a internet. Nas vezes
   seguintes o jogo abre direto. Uma versão nova do app pode precisar processar
   os dados de novo.

As opções da janela, as teclas e os atalhos são os mesmos da versão a partir
do código (ver "Jogar", abaixo).

Os dados ficam em `~/Library/Application Support/dwds-recomp/`. O botão "Abrir
pasta do save" leva até o memory card, e "Abrir pasta de dados", no menu do
app, mostra o resto. Atualizar ou apagar o app não mexe nessa pasta.

| Caminho | O que guarda |
|---|---|
| `save/dwds.ps2` | o memory card, no formato `.ps2` do PCSX2 |
| `settings.json` | as escolhas da janela e o caminho da imagem |
| `game/`, `code/` | o que foi processado a partir do disco; pode ser apagado, e o app processa de novo |
| `states/` | estados de depuração |
| `logs/` | o registro do processamento e os das últimas execuções |

Para trazer um save que já existe (o `save_data/dwds.ps2` de quem joga a partir
do código, ou um cartão do PCSX2), feche o jogo, clique em "Abrir pasta do
save" e copie o arquivo para lá com o nome `dwds.ps2`. Só serve cartão de 8 MB,
com 8.650.752 bytes, que é o tamanho padrão do PCSX2. Com um arquivo de outro
tamanho, o jogo não abre, e o arquivo não é alterado.

## O que já foi conferido no Mac

Conferido num Mac com Apple Silicon (o modelo do chip e as medições ficam em
[docs/STATUS.md](docs/STATUS.md)):

- `verify`, `setup`, `regen --explore` e `build`, um a um: o toolkit e o jogo
  compilam para arm64 sem avisos.
- `./dwds smoke`: sem janela, o jogo passa pelos logos, pelo vídeo de
  abertura, pela tela título e entra nos diálogos da introdução do New Game,
  sem código faltando nem chamada de sistema desconhecida.
- O jogo com janela por 15 segundos: ela abre pela GPU (Metal) e mantém 60
  quadros por segundo em 16:9 a 1080 linhas, nos logos e no vídeo de abertura.
- `./dwds test`: os testes do Python, os testes sintéticos do toolkit, o
  autoteste do launcher (sem abrir janela) e o smoke passam.

- Uma sessão jogada por uma pessoa, a 1080 linhas: novo jogo, primeira área,
  batalha e save funcionaram, com imagem, som e controle. Houve quedas de
  quadros com engasgos no som em animações de ataque, ao salvar e em lugares
  com muita animação.
- Outra sessão, depois da otimização do desenho, também a 1080 linhas e em
  21:9: seis minutos a 60 quadros por segundo, sem quedas, e aprovada por quem
  jogou.
- O custo por quadro, sem janela, no campo, nos menus de Load e de Save e
  numa batalha, de 480 a 2160 linhas. Depois da otimização do desenho, o
  campo e o menu da batalha cabem na velocidade cheia a 1080 linhas; com
  janela, o menu da batalha faz perto de 50 quadros por segundo a 1440 linhas
  e 36 a 2160.

- O launcher e o volume do jogo, testados por uma pessoa.
- O app, sem abrir janela: o `.dmg` é gerado sem nada do jogo dentro, processa
  o disco (cerca de 30 segundos) e roda o jogo com os mesmos quadros do
  `smoke`.
- O app aberto por uma pessoa: o disco foi processado, o jogo rodou a 60
  quadros por segundo, e um save feito nele foi carregado ao abrir de novo. Os
  botões "Abrir pasta do save" e "Controles" e a lista aberta com Tab durante o
  jogo também foram testados.
- A versão 0.1.1 baixada das Releases pelo navegador: o app abriu.

Ainda **não conferido**: o app em versões do macOS anteriores à 26, o jogo a
720, 1440 e 2160 linhas visto por uma pessoa, sessões longas, teclado e
controle físico um a um, tela cheia, 4:3 e Macs com Intel.

## Como rodar a partir do código

### Requisitos

- macOS em Apple Silicon.
- Xcode Command Line Tools (`xcode-select --install`), que trazem `git`,
  `clang`, `swiftc` (compila o launcher) e Python 3.9 ou mais novo.
- [Homebrew](https://brew.sh) e os pacotes:

  ```sh
  brew install cmake ninja bash sdl2
  ```

  O `bash` do Homebrew é necessário porque o do macOS é antigo demais para os
  scripts do toolkit. Não é preciso torná-lo o seu shell: o `dwds` o encontra
  sozinho.
- Para desenvolver: `brew install ruff`.

`./dwds doctor` confere tudo isso e diz o que falta instalar.

### Arquivos do jogo

Você precisa da imagem (`.iso`) do seu disco **NTSC-U, `SLUS-215.98`**. As
versões japonesa e europeia são outros executáveis e não são aceitas.
`./dwds verify` confere a imagem sem escrever nada, e todo comando que usa a
imagem faz a mesma conferência antes de começar.

A imagem é indicada, nesta ordem, pela opção `--iso CAMINHO`, pela variável
de ambiente `DWDS_ISO` ou pelo arquivo `.env` na raiz do projeto. Para jogar,
ela também pode ser escolhida na janela do launcher, que grava a escolha no
`.env`.

### Instalação

```sh
git clone https://github.com/YtaloAzeredo/dwds-recomp.git
cd dwds-recomp
cp .env.example .env
```

Abra o `.env` e preencha `DWDS_ISO` com o caminho da sua imagem (pode ter
espaços; um caminho relativo vale a partir da pasta do `.env`). O `.env` fica
fora do git. Depois:

```sh
./dwds doctor
./dwds install
```

O `install` confere o disco, baixa a biblioteca de GPU `wgpu-native`, compila
as ferramentas do toolkit, gera o C++ do jogo e compila o executável e o
launcher. Leva alguns minutos e precisa de internet na primeira vez, só para a
`wgpu-native`.

### Jogar

```sh
./dwds run
```

O `run` abre o launcher, uma janela onde você escolhe antes de jogar:

| Na janela | Escolhas |
|---|---|
| Jogo | o arquivo da imagem do disco; "Procurar…" abre o seletor de arquivos |
| Resolução | 480p (original), 720p, 1080p, 1440p ou 4K |
| Proporção | 4:3 (original), 16:9 ou 21:9 |
| Tela cheia | sim ou não |
| Volume | de 0% a 100% |

"Jogar" (ou Enter) abre o jogo com essas escolhas e as guarda em
`save_data/settings.json` para a próxima vez. "Sair", Esc ou fechar a janela
não abre nada. Na primeira vez valem 1080p, 16:9, janela e volume 100%.

"Abrir pasta do save" mostra no Finder a pasta do memory card, com o arquivo
selecionado se ele já existir. "Controles" mostra as teclas do teclado na
própria janela; "Voltar" retorna sem perder o que foi escolhido.

A imagem escolhida é conferida antes de o jogo abrir. Se o arquivo não for o
disco suportado, o launcher volta com o motivo em vermelho e espera outra
escolha; o detalhe técnico sai no terminal. Uma imagem diferente da que
estava configurada é gravada no `.env`, e passa a valer para os outros
comandos também.

| Opção do `run` | Efeito |
|---|---|
| `--res 480`, `720`, `1080`, `1440` ou `2160` | o launcher abre com essa resolução interna, em linhas |
| `--aspect 4:3`, `16:9` ou `21:9` | o launcher abre com essa proporção |
| `--fullscreen` / `--no-fullscreen` | o launcher abre com tela cheia marcada ou desmarcada |
| `--volume N` | o launcher abre com esse volume, de 0 a 100 |
| `--iso CAMINHO` | o launcher abre com essa imagem |
| `--no-launcher` | pula o launcher: abre o jogo direto, com as últimas escolhas mais as opções dadas, e não grava nada. É o modo para scripts |
| `-- ARGUMENTOS` | repassa argumentos ao executável do jogo |

A resolução interna é o que mais pesa na placa de vídeo. Se o jogo engasgar
(quadros caindo e som falhando), escolha uma resolução menor: as medidas por
resolução estão em [docs/STATUS.md](docs/STATUS.md). Se a placa de vídeo não
comportar a resolução pedida, o jogo usa a maior que cabe e o `run` avisa ao
fechar.

O volume vale para todo o som do jogo. 0% é silêncio e 100% é o som original;
no meio, a escala foi feita para acompanhar o ouvido (50% deve soar perto de
metade).

Qualquer controle que a SDL2 reconheça deve funcionar. O teclado age como o
controle 1, com as teclas padrão do toolkit (as mesmas que o botão "Controles"
mostra):

| Tecla | Comando do PS2 |
|---|---|
| Enter / Backspace | START / SELECT |
| Z / X / A / S | ✕ / ○ / □ / △ |
| Q / W | L1 / R1 |
| 1 / 2 | L2 / R2 |
| Setas | direcional |
| I J K L | analógico esquerdo, que anda com o personagem |
| 8 4 5 6, também no teclado numérico | analógico direito |

**Tab** mostra e esconde a lista de controles por cima do jogo, que continua
rodando. **Ctrl+Q** fecha o jogo na hora; no controle, segure **Select+Start** por 1
segundo. **F11** alterna a tela cheia; se o macOS usar essa tecla para mostrar a
Mesa, use **Command+F11**. **F5** grava um estado de depuração em
`save_data/states/`. O que não foi salvo dentro do jogo se perde ao fechar.

O memory card fica em `save_data/dwds.ps2`, no formato `.ps2` do PCSX2. O
arquivo só é criado quando o jogo grava no cartão pela primeira vez.

Ao fechar, o `run` mostra a velocidade média e mínima e por que o jogo parou;
o log completo fica em `build/last-run.log`, e os das execuções anteriores em
`build/runs/`. Enquanto você joga, o runtime anota os trechos de código e os
programas de VU1 que este build ainda não traduziu. Eles rodam interpretados,
mais devagar: a primeira vez que um efeito novo aparece (um ataque numa
batalha, por exemplo) pode vir com queda de quadros e engasgo no som. Quando
isso acontece, o `run` avisa ao fechar, e basta rodar:

```sh
./dwds regen && ./dwds build
```

Os endereços novos ficam em `config/entries.txt`, que pode ir para o git (são
só endereços, nenhum byte do jogo).

### Comandos

| Comando | O que faz |
|---|---|
| `./dwds doctor` | confere os requisitos da máquina e diz o que falta instalar |
| `./dwds verify [--iso CAMINHO]` | confere, sem escrever nada, se a imagem é o disco suportado |
| `./dwds install [--iso CAMINHO]` | `verify`, `setup`, `regen --explore` e `build`, nessa ordem; para no primeiro erro |
| `./dwds setup` | baixa a `wgpu-native` (só na primeira vez) e compila as ferramentas do toolkit |
| `./dwds regen [--iso CAMINHO] [--explore] [-- ARGUMENTOS]` | gera o C++ do jogo em `build/generated/`; com `--explore`, roda antes o jogo sem janela para anotar os programas de VU1 e os endereços (os argumentos depois de `--` vão para o `port.sh` do toolkit) |
| `./dwds build [--jobs N]` | compila o jogo em `build/game/` e o launcher em `build/launcher/`; o paralelismo padrão sai dos núcleos e da memória da máquina |
| `./dwds run [opções]` | abre o launcher e, dele, o jogo numa janela (ver acima) |
| `./dwds smoke [--iso CAMINHO]` | roda 3600 quadros sem janela, confere o log e os quadros e deixa as imagens em `build/smoke/png/` |
| `./dwds test [--iso CAMINHO]` | testes do Python, testes do toolkit, autoteste do launcher (sem abrir janela), `smoke` e conferência do app, se ele já foi gerado; avisa o que pulou e por quê |
| `./dwds app [--jobs N]` | gera o app para distribuir, em `.dmg`, em `build/app/`; não usa a imagem do disco (ver "Gerar o app") |

Variáveis de ambiente:

| Variável | Efeito |
|---|---|
| `DWDS_ISO` | caminho da imagem do disco |
| `PS2_NINJA_JOBS` | paralelismo do build feito pelo `regen --explore` (o padrão sai da máquina) |
| `PS2_QUIT_KEYS`, `PS2_QUIT_PAD` | atalhos que fecham o jogo (padrão: `ctrl+q` e `select+start`) |
| `PS2_TITLE_STATS` | `0` tira os números de velocidade do título da janela |

### Desenvolvimento

```sh
python3 -m unittest discover -s tests -t . # testes do Python
ruff check . && ruff format --check .      # lint e formatação
./dwds test                                # tudo: Python, toolkit, launcher, smoke e app
```

**Mudar o launcher.** É um programa Swift/AppKit, em `launcher/macos/`,
compilado pelo `./dwds build` com o `swiftc` das Command Line Tools. O mesmo
programa trabalha de dois jeitos:

- **No `./dwds run`**, ele recebe os valores iniciais por argumentos, mostra a
  janela e devolve as escolhas em uma linha de JSON. Preferências, conferência
  da imagem e abertura do jogo ficam no `dwds` (`tools/play.py`,
  `tools/launcher.py`, `tools/settings.py`).
- **Dentro do app**, onde não há Python, ele mesmo guarda as preferências,
  confere a imagem, converte o código do jogo e abre o jogo. Os testes de
  `tests/test_app_launcher_real.py` exercitam tudo isso sem janela
  (`--app-command`) e comparam as regras com as do Python. Quem muda uma regra
  de um lado precisa mudar do outro.

Para conferir o layout sem abrir janela:

```sh
build/launcher/dwds-launcher --res 720 --aspect 16:9 --volume 80 --fullscreen 0 \
  --self-test --snapshot /tmp/launcher.png
```

**Gerar o app.** Depois do `./dwds setup`:

```sh
./dwds app
```

Na primeira vez ele baixa o LLVM e a SDL2 (versões e SHA-256 fixos em
`tools/toolchain.py`) e compila os dois, o que leva de vinte minutos a mais de
uma hora, conforme a máquina, e usa alguns gigabytes em `build/app/` enquanto
compila. Depois disso leva cerca de um minuto. O comando monta o app, assina
(sem conta da Apple), confere e gera o `.dmg`. A conferência procura, em cada
arquivo, imagem de disco, executável de PS2, código convertido e trechos de 64
bytes ou mais do executável do disco, e também caminhos locais da máquina,
dependências de fora do sistema e programas que peçam um macOS mais novo que o
13.3. Se achar qualquer um, o `.dmg` não é gerado. A comparação com o
executável do disco só acontece se ele estiver em `build/` (`./dwds regen
--explore`); sem ele, o comando avisa que pulou essa parte. No fim, o comando
abre o `.dmg` gerado e confere a assinatura do app lá dentro, que é o que o
macOS faz com quem baixa.

A versão do app fica em `tools/app_cmd.py` e o nome em `tools/identity.py`.
Com a imagem do disco configurada, o `./dwds test` abre o `.dmg` gerado,
processa os dados por ele e confere que os quadros do jogo são os mesmos do
`smoke`, sem janela.

O app converte os programas de VU1 listados em `config/vu1-programs.txt`
(endereços e hashes, nenhum byte do jogo).

**Mudar o toolkit.** O código em `toolkit/` é do projeto: edite direto, como
qualquer outro arquivo, e confira com `./dwds test`, que roda os testes
sintéticos dele (`toolkit/tests/`) e o smoke. Depois de mudar o runtime ou o
recompilador:

```sh
./dwds setup && ./dwds regen && ./dwds build && ./dwds test
```

**Projetos de origem.** O `ps2-web-recomp` e o port de referência são só
leitura: servem para consulta e comparação, nunca para edição. Se um dia valer
trazer uma novidade de lá, ela é copiada para cá e adaptada, e a origem é
anotada em [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Créditos

- [snuri00/ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp), de
  Samir Nuri: o recompilador e o runtime de onde `toolkit/` foi copiado.
- [lorransouzaaguiar/Digimon-World-Data-Squad-Recomp](https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp),
  de Lorran Aguiar: o port deste jogo para Linux e Windows, de onde vieram as
  mudanças do runtime específicas do jogo, o hook de widescreen e os
  endereços.

Os commits de origem e as licenças estão em
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Aviso legal

Projeto de fãs, não oficial, sem vínculo com Bandai Namco, Toei Animation ou
Sony. *Digimon World Data Squad* e todos os nomes e artes relacionados
pertencem aos respectivos donos.

## Licença

O código deste repositório está sob a [licença MIT](LICENSE); as partes
copiadas mantêm os avisos de seus autores, listados em
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). A licença não cobre o
jogo: o C++ gerado a partir do seu disco fica na sua máquina e não deve ser
redistribuído.

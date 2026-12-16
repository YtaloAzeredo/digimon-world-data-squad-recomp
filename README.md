# Digimon World Data Squad — Recomp

Port nativo do *Digimon World Data Squad* (PlayStation 2, NTSC-U,
`SLUS-215.98`) para macOS em Apple Silicon, feito por recompilação estática.

> **Estado.** O jogo compila, abre e é jogável no macOS a partir do código:
> uma sessão com novo jogo, primeira área, batalha e save funcionou, com
> imagem, som e controle. A 1080 linhas houve quedas de quadros com engasgos
> no som nas cenas pesadas (menus de batalha e de save); por isso o padrão é
> 720 linhas. Os detalhes e as medidas ficam em
> [docs/STATUS.md](docs/STATUS.md).

## Para que serve

Jogar o *Digimon World Data Squad* no Mac como um programa nativo, sem
emulador de CPU, a partir do disco que você já tem.

Você precisa do seu próprio disco. Nada do jogo está neste repositório: nem a
imagem, nem o executável, nem o código gerado a partir dele.

## Como funciona

- **Recompilação estática.** O código do jogo (MIPS R5900) é traduzido para
  C++ antes do build, a partir da imagem do seu disco. Um runtime faz o papel
  do resto do console: sistema, som, vídeo, controle e memory card. Não é uma
  cópia perfeita do PS2: é o suficiente para este jogo rodar.
- **Toolkit.** O recompilador e o runtime vêm do
  [ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp), incluído como
  submódulo em `thirdparty/ps2-web-recomp`. O vídeo é desenhado pela GPU
  (Metal no macOS).
- **Regras do jogo.** O patch do toolkit específico deste jogo, o widescreen
  e os endereços vêm do
  [port de referência para Linux e Windows](https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp),
  incluído como submódulo em `thirdparty/dwds-port`.
- **O que é deste repositório.** A linha de comando `dwds`, o build para
  macOS (`CMakeLists.txt`), as correções do toolkit para macOS (em
  `patches/toolkit/`) e os testes.

Os dois submódulos ficam fixados em commits conhecidos. Toda mudança no
toolkit existe como arquivo de patch, nunca como edição solta na árvore dele.

Tudo o que é gerado na sua máquina vai para pastas fora do git:

| Pasta | O que guarda |
|---|---|
| `build/game-data/` | link para a sua imagem, executável extraído do disco, endereços e programas de VU1 anotados |
| `build/generated/` | C++ gerado a partir do jogo |
| `build/game/` | o executável `dwds_recomp` |
| `build/smoke/` | log e quadros da checagem sem janela |
| `build/last-run.log` | log da última execução com janela |
| `build/runs/` | logs das execuções anteriores, um por execução |
| `save_data/` | memory card (`dwds.ps2`) e estados de depuração (`states/`) |

## O que já foi conferido no Mac

Conferido num Mac com Apple Silicon (o modelo do chip e as medições ficam em
[docs/STATUS.md](docs/STATUS.md)):

- `verify`, `setup`, `regen --explore` e `build`, um a um: o toolkit e o jogo
  compilam para arm64 sem avisos.
- `./dwds smoke`: sem janela, o jogo passa pelos logos, pelo vídeo de
  abertura, pela tela título e entra nos diálogos da introdução do New Game,
  sem código faltando nem chamada de sistema desconhecida.
- `./dwds run` por 15 segundos: a janela abre pela GPU (Metal) e mantém 60
  quadros por segundo em 16:9 a 1080 linhas, nos logos e no vídeo de abertura.
- `./dwds test`: os testes do Python, os testes sintéticos do toolkit e o
  smoke passam.

- Uma sessão jogada por uma pessoa, a 1080 linhas: novo jogo, primeira área,
  batalha e save funcionaram, com imagem, som e controle. Houve quedas de
  quadros com engasgos no som em animações de ataque, ao salvar e em lugares
  com muita animação.
- O custo por quadro, sem janela, no campo, nos menus de Load e de Save e
  numa batalha, de 480 a 2160 linhas: a 720 linhas tudo o que foi medido cabe
  na velocidade cheia.

Ainda **não conferido**: a velocidade com janela nesses mesmos trechos, o
jogo a 720 linhas visto por uma pessoa, teclado e controle físico um a um,
tela cheia, 4:3 e 21:9, e Macs com Intel.

## Como rodar

### Requisitos

- macOS em Apple Silicon.
- Xcode Command Line Tools (`xcode-select --install`), que trazem `git`,
  `clang` e Python 3.9 ou mais novo.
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
de ambiente `DWDS_ISO` ou pelo arquivo `.env` na raiz do projeto.

### Instalação

```sh
git clone <url-deste-repositório>
cd digimon-world-data-squad-recomp
cp .env.example .env
```

Abra o `.env` e preencha `DWDS_ISO` com o caminho da sua imagem (pode ter
espaços; um caminho relativo vale a partir da pasta do `.env`). O `.env` fica
fora do git. Depois:

```sh
./dwds doctor
./dwds install
```

O `install` confere o disco, baixa os submódulos, aplica os patches no
toolkit, compila as ferramentas dele, gera o C++ do jogo e compila o
executável. Leva alguns minutos e precisa de internet na primeira vez (os
submódulos e a biblioteca de GPU `wgpu-native` são baixados).

Não clone com `--recursive`: o submódulo interno do port de referência não é
usado.

### Jogar

```sh
./dwds run
```

| Opção | Efeito |
|---|---|
| `--aspect 4:3`, `16:9` ou `21:9` | proporção da tela (padrão: `16:9`) |
| `--res 480`, `720`, `1080`, `1440` ou `2160` | resolução interna, em linhas (padrão: `720`) |
| `--fullscreen` | abre em tela cheia |
| `-- ARGUMENTOS` | repassa argumentos ao executável do jogo |

A resolução interna é o que mais pesa na placa de vídeo. Se o jogo engasgar
(quadros caindo e som falhando), escolha uma resolução menor: as medidas por
resolução estão em [docs/STATUS.md](docs/STATUS.md).

Qualquer controle que a SDL2 reconheça deve funcionar. O teclado age como o
controle 1, com as teclas padrão do toolkit:

| Tecla | Comando do PS2 |
|---|---|
| Enter / Backspace | START / SELECT |
| Z / X / A / S | ✕ / ○ / □ / △ |
| Q / W | L1 / R1 |
| 1 / 2 | L2 / R2 |
| Setas | direcional |
| I J K L | analógico esquerdo |
| 8 4 5 6 | analógico direito |

**Ctrl+Q** fecha o jogo na hora; no controle, segure **Select+Start** por 1
segundo. **F11** alterna a tela cheia. **F5** grava um estado de depuração em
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
| `./dwds setup [--force]` | baixa os submódulos nos commits fixados, aplica os patches no toolkit e compila as ferramentas dele; `--force` descarta edições soltas no toolkit e reaplica tudo |
| `./dwds regen [--iso CAMINHO] [--explore] [-- ARGUMENTOS]` | gera o C++ do jogo em `build/generated/`; com `--explore`, roda antes o jogo sem janela para anotar os programas de VU1 e os endereços (os argumentos depois de `--` vão para o `port.sh` do toolkit) |
| `./dwds build [--jobs N]` | compila o jogo em `build/game/`; o paralelismo padrão sai dos núcleos e da memória da máquina |
| `./dwds run [opções]` | executa o jogo numa janela (ver acima) |
| `./dwds smoke [--iso CAMINHO]` | roda 3600 quadros sem janela, confere o log e os quadros e deixa as imagens em `build/smoke/png/` |
| `./dwds test [--iso CAMINHO]` | testes do Python, testes do toolkit e `smoke`; avisa o que pulou e por quê |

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
./dwds test                                # tudo: Python, toolkit e smoke
```

**Mudar o toolkit.** Edite dentro de `thirdparty/ps2-web-recomp/`, teste e
exporte só a sua mudança para um arquivo de patch:

```sh
git -C thirdparty/ps2-web-recomp add -N .
git -C thirdparty/ps2-web-recomp diff > patches/toolkit/NNNN-descricao.patch
./dwds setup --force
```

O `setup` aplica, em ordem, o patch do port de referência e depois os
arquivos de `patches/toolkit/`. Sem `--force`, ele se recusa a mexer numa
árvore com edição que ainda não virou patch, e diz quais arquivos estão no
caminho. O registro do que foi aplicado fica em `build/`: se essa pasta for
apagada, o `setup` não tem como saber o que é seu e também pede `--force`.
Com `--force`, tudo o que não está nos arquivos de patch é descartado.

**Atualizar os commits fixados.** Os dois submódulos sobem juntos: o `setup`
confere que o port de referência fixa o mesmo commit do toolkit que este
repositório.

```sh
git -C thirdparty/dwds-port fetch origin
git -C thirdparty/dwds-port checkout <commit-do-port>
git -C thirdparty/dwds-port ls-tree HEAD ps2recomp   # commit do toolkit que ele fixa
git -C thirdparty/ps2-web-recomp fetch origin
git -C thirdparty/ps2-web-recomp reset --hard <commit-do-toolkit>
git add thirdparty/dwds-port thirdparty/ps2-web-recomp
./dwds setup
./dwds regen --explore && ./dwds build && ./dwds test
```

O `reset --hard` descarta os patches aplicados na árvore do toolkit (eles
continuam nos arquivos de patch) e o `setup` reaplica a série no commit novo.
Se um patch não aplicar mais, o `setup` diz qual.

## Créditos

- [snuri00/ps2-web-recomp](https://github.com/snuri00/ps2-web-recomp): o
  recompilador e o runtime.
- [lorransouzaaguiar/Digimon-World-Data-Squad-Recomp](https://github.com/lorransouzaaguiar/Digimon-World-Data-Squad-Recomp):
  o port deste jogo para Linux e Windows, de onde vêm o patch, os hooks e os
  endereços.

Os detalhes e as licenças estão em
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Aviso legal

Projeto de fãs, não oficial, sem vínculo com Bandai Namco, Toei Animation ou
Sony. *Digimon World Data Squad* e todos os nomes e artes relacionados
pertencem aos respectivos donos.

## Licença

O código deste repositório está sob a [licença MIT](LICENSE). Ela não cobre o
jogo: o C++ gerado a partir do seu disco fica na sua máquina e não deve ser
redistribuído.

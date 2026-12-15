# digimon-world-data-squad-recomp

Port nativo do *Digimon World Data Squad* (PS2, `SLUS-215.98`) para macOS em
Apple Silicon, por recompilação estática. Em construção: ver `docs/STATUS.md`.

## Stack

- Linha de comando `dwds`: Python 3.9+, só biblioteca padrão. O código fica
  em `tools/` e os testes em `tests/` (`unittest`).
- Toolkit `ps2-web-recomp` (C++20, CMake, Ninja, SDL2, `wgpu-native`) e o
  port de referência do jogo, como submódulos fixados em `thirdparty/`.
- Lint e formatação do Python: `ruff` (`ruff.toml`).

## Comandos

```sh
./dwds --help                              # rodar: ajuda da linha de comando
python3 -m unittest discover -s tests -t . # testes
ruff check .                               # lint
ruff format --check .                      # formatação (sem --check, corrige)
```

Ainda não há comando de build: ele entra junto com `./dwds build`.

## Regras do projeto

- Nada do jogo entra no git: imagem, executável, C++ gerado, quadros,
  estados, memory cards. Tudo que é gerado vai para `build/` ou `save_data/`.
- Não edite os submódulos nem o código gerado à mão. Mudança no toolkit só
  existe como arquivo em `patches/toolkit/`.
- Python compatível com 3.9 e sem dependência de terceiros.
- Erros esperados sobem como `DwdsError`; só `tools/cli.py` os captura.

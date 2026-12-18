#include "controls.hpp"

#include <cstdio>
#include <string>
#include <vector>

namespace {

int g_failures = 0;

std::string text(const std::vector<host::HelpRow> &rows) {
    std::string out;
    for (const host::HelpRow &row : rows) out += row.keys + " = " + row.action + "\n";
    return out;
}

void expect(const char *what, const std::string &found, const std::string &expected) {
    if (found == expected) return;
    ++g_failures;
    std::fprintf(stderr, "FAIL %s\n--- esperado\n%s--- encontrado\n%s", what, expected.c_str(), found.c_str());
}

}   // namespace

int main() {
    const host::BoundKeys defaults = host::bound_keys(nullptr);
    for (int c = 0; c < host::kControls; ++c)
        if (defaults[static_cast<std::size_t>(c)] != host::kDefaultKeys[c]) {
            ++g_failures;
            std::fprintf(stderr, "FAIL tecla padrão de %s\n", host::kControlNames[c]);
        }

    const host::Help standard = host::help(defaults, "ctrl+q", "tab");
    expect("controles padrão", text(standard.controls),
           "I J K L = Analógico esquerdo (anda)\n"
           "8 4 5 6 = Analógico direito\n"
           "↑ ← ↓ → = Direcional\n"
           "Z = ✕\n"
           "X = ○\n"
           "A = □\n"
           "S = △\n"
           "Q = L1\n"
           "W = R1\n"
           "1 = L2\n"
           "2 = R2\n"
           "Enter ⏎ = START\n"
           "Backspace ⌫ = SELECT\n");
    expect("atalhos padrão", text(standard.shortcuts),
           "Control + Q = Fechar o jogo\n"
           "F11 ou Command + F11 = Tela cheia\n"
           "Tab = Mostrar ou esconder esta lista\n");

    const host::BoundKeys changed = host::bound_keys("cross=c;l3=f;select=;lstick_up=;nada=p;r3=space");
    const host::Help custom = host::help(changed, "", "f1");
    expect("controles trocados", text(custom.controls),
           "J K L = Analógico esquerdo (anda)\n"
           "8 4 5 6 = Analógico direito\n"
           "↑ ← ↓ → = Direcional\n"
           "C = ✕\n"
           "X = ○\n"
           "A = □\n"
           "S = △\n"
           "Q = L1\n"
           "W = R1\n"
           "1 = L2\n"
           "2 = R2\n"
           "F = L3\n"
           "Espaço = R3\n"
           "Enter ⏎ = START\n");
    expect("atalhos sem tecla de fechar", text(custom.shortcuts),
           "F11 ou Command + F11 = Tela cheia\n"
           "F1 = Mostrar ou esconder esta lista\n");

    expect("sem tecla da lista", text(host::help(defaults, "", "").shortcuts), "F11 ou Command + F11 = Tela cheia\n");

    if (g_failures) return 1;
    std::puts("ok");
    return 0;
}

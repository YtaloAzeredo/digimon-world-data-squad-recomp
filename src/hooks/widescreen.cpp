// Widescreen do Digimon World Data Squad (hook próprio; PORT_NOTES §4b).
//
// O jogo só sabe desenhar 4:3 e ignora a configuração 16:9 do PS2. Com PS2_ASPECT=W:H (o launcher
// passa a proporção escolhida) a imagem do PS2 é esticada na janela até W:H (runtime) e aqui a
// cena 3D é desenhada mais larga na mesma proporção, para nada sair achatado:
//
//   - 0x1C9420 é a sceVu0ViewScreenMatrix(m, scrz, ax, ay, cx, cy, zmin, zmax, nearz, farz) da
//     biblioteca da Sony; ax (escala horizontal da projeção) chega em $f13. Dividido por
//     (W/H) / (4/3), cada ponto fica mais perto do centro e cabe mais cenário nos lados.
//   - Salas da DATS (área 1 em 0x36C120): o cenário só tem paredes para o 4:3; ali a câmera da sala
//     dá zoom (corta em cima e embaixo) em vez de alargar.
//   - 0x368C9C guarda -426,67 (= -320 * 4/3): a meia-largura do plano lateral do frustum que o
//     jogo usa para descartar objetos fora da tela (0x1E26A4 / 0x1E2760). Sem alargar, as
//     bordas novas ficariam vazias.
//
//   - A interface 2D (caixas de diálogo, retratos, menus) é desenhada pelo VU1 numa camada plana
//     (w = 1/Q perto de 32000) que passa pela mesma matriz de projeção: com o ax estreitado ela já
//     sai em 4:3 no meio da tela. Os textos não: são sprites em coordenadas de tela (Q = 1, Z no
//     máximo) cuja origem de linha o jogo já calcula pela projeção (fica no lugar certo), mas o
//     avanço de cada letra é somado em pixels de 4:3. O filtro de primitiva do GS espreme cada
//     linha em torno do próprio começo: as letras voltam à largura de 4:3 dentro da caixa.
//   - Os vídeos (.PSS) são faixas de sprites de 16 linhas pelo caminho 2 com Z = FFFF00: também
//     voltam a 4:3 no meio da tela, como no DW4.
//   - Menus de tela cheia: o fundo e as barras do rodapé vão de ponta a ponta (escolha do usuário,
//     2026-12-11); painéis, ícones e textos ficam na coluna 4:3 do meio.
//     Fades e efeitos de tela cheia vêm pelos caminhos 2 e 3 com Z = 0 e ficam de ponta a ponta.
//     Medido nas capturas do GS (PS2_CAPTURE) de um diálogo e da ilha: PORT_NOTES §4b.
//
// Com 4:3 (padrão) nada muda: o jogo fica idêntico ao original. DWDS_WS_3D=0 desliga a cena larga
// e DWDS_WS_2D=0 desliga o 4:3 da interface (para comparar).
#include "ps2/generated.hpp"
#include "ps2/gs_filter.hpp"
#include "ps2/memory.hpp"
#include "ps2/system.hpp"
#include "ps2/video.hpp"

#include <algorithm>
#include <bit>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <unordered_map>

namespace {

constexpr std::uint32_t kViewScreenMatrix = 0x001C9420;
constexpr std::uint32_t kFrustumHalfWidth = 0x00368C9C;
constexpr float kFrustumHalfWidth43 = -1280.0f / 3.0f;     // o valor do disco: -426,67

float wide_factor() {
    static const float factor = [] {
        const float f = ps2::display_aspect() / (4.0f / 3.0f);
        if (f <= 1.001f) return 1.0f;
        std::fprintf(stderr, "[dwds] widescreen: proporção %.3f, cena %.3fx mais larga\n", ps2::display_aspect(), f);
        return f;
    }();
    return factor;
}

bool flag(const char *name);

// Área atual: 0 Walter Island, 1 DATS Headquarters, 2 Sneyato Forest (achado comparando a RAM em
// três áreas, na conversa da DATS e numa batalha na ilha; o nome "DATS Headquarters" fica ao lado).
constexpr std::uint32_t kCurrentArea = 0x0036C120;
constexpr std::uint32_t kAreaDats = 1;
// Cenário carregado: 7 nas salas da DATS, 9 na ilha, 13 nas batalhas, 10 na cidade. Nas cenas de
// história na DATS (a primeira ida, depois do Creepymon) a área acima ainda é a de onde o jogador
// veio (0), mas o cenário já é o da sala: vale qualquer um dos dois.
constexpr std::uint32_t kCurrentStage = 0x00301E7C;
constexpr std::uint32_t kStageDats = 7;
bool in_dats_room() { return ps2::ld32(kCurrentArea) == kAreaDats || ps2::ld32(kCurrentStage) == kStageDats; }

// A câmera padrão do jogo (scrz 512, ax 1, ay 0,47) é a da camada 2D: diálogos, menus, retratos.
bool is_2d_camera(const ps2::Cpu &c) {
    return std::bit_cast<float>(c.f[12]) == 512.0f && std::bit_cast<float>(c.f[13]) == 1.0f &&
           std::fabs(std::bit_cast<float>(c.f[14]) - 0.47f) < 1e-4f;
}

// Câmera da sala na DATS: 0x5E2950 (achada dando zoom numa câmera por vez no "DATS Menu" e na
// conversa com o Sampson). A 0x5E3550 desenha o painel do "DATS Menu" e não pode levar zoom.
constexpr std::uint32_t kDatsRoomCamera = 0x005E2950;
bool is_scene_camera(const ps2::Cpu &c) { return c.r[4].w[0] == kDatsRoomCamera; }

// Cenas com a câmera baixa (relato do usuário, cidade: canto preto no alto à direita em 16:9 e
// 21:9). O céu é uma malha do próprio cenário que acaba logo depois da borda da tela 4:3: alargar
// a cena mostra o fim dele. Quando o horizonte entra no quadro, a cena leva o mesmo zoom das salas
// da DATS (campo de visão horizontal do 4:3) -- escolha do usuário, 2026-12-12. Na exploração da
// cidade e da floresta a câmera olha 30 graus para baixo (frente.y = -0,5), o céu não aparece e a
// cena continua larga. Ficam de fora os cenários cujo céu sobra dos lados (conferidos em 21:9):
// a ilha (9), onde a própria exploração é de câmera baixa, e a arena das batalhas (13).
// A struct da câmera começa 0x30 antes da matriz passada à função; a direção para onde ela olha
// fica em +0xC0 (x, y, z; y negativo = para baixo).
constexpr std::uint32_t kStageIsland = 9, kStageBattle = 13;
constexpr std::uint32_t kCameraForwardY = 0xC4 - 0x30;
// O horizonte está no quadro quando a câmera olha menos para baixo do que a metade do campo de
// visão vertical: tan = 224 / (640 x 0,9333) -> 20,6 graus, seno 0,35.
constexpr float kHorizonInView = -0.36f;
bool sky_ends_at_43(const ps2::Cpu &c) {
    static const bool on = flag("DWDS_WS_SCENE_ZOOM");
    const std::uint32_t stage = ps2::ld32(kCurrentStage);
    if (!on || stage == kStageIsland || stage == kStageBattle) return false;
    return std::bit_cast<float>(ps2::ld32(c.r[4].w[0] + kCameraForwardY)) > kHorizonInView;
}

void on_view_screen_matrix(ps2::Cpu &c, std::uint32_t) {
    static const bool on = flag("DWDS_WS_3D");
    const float f = wide_factor();
    if (f == 1.0f || !on) return;
    // Salas da DATS: o cenário só tem paredes para o enquadramento 4:3 e, alargado, a câmera via
    // além delas (preto dos lados). Ali as câmeras de cenário dão zoom (ay x f: corta em cima e
    // embaixo, mesmo campo de visão horizontal do 4:3) em vez de alargar -- escolha do usuário,
    // 2026-12-12. Câmeras da interface (2D e 3D) são sempre estreitadas, para diálogos e menus
    // saírem certos.
    const bool zoom = is_scene_camera(c) && (in_dats_room() || sky_ends_at_43(c));
    // DWDS_WS_LOG=1: registra área, cenário e câmera a cada mudança (para achar salas que saiam erradas).
    static const bool log = std::getenv("DWDS_WS_LOG") && std::atoi(std::getenv("DWDS_WS_LOG")) != 0;
    if (log && !is_2d_camera(c)) {
        static std::uint32_t last_area = ~0u, last_stage = ~0u, last_camera = ~0u;
        const std::uint32_t area = ps2::ld32(kCurrentArea), stage = ps2::ld32(kCurrentStage), camera = c.r[4].w[0];
        if (area != last_area || stage != last_stage || (camera != last_camera && is_scene_camera(c))) {
            std::fprintf(stderr, "[dwds] área %u cenário %u câmera %08X zoom %d\n", area, stage, camera, zoom ? 1 : 0);
            last_area = area;
            last_stage = stage;
            last_camera = camera;
        }
    }
    // Ultrawide híbrido (DWDS_WS_FOV=hybrid, o padrão; "max" desliga): os cenários não têm
    // geometria para um campo de visão muito largo (em 21:9 aparece o fim do mapa nas laterais).
    // A cena alarga só até o campo de visão do 16:9 e o que passa disso vira zoom (corta em cima e
    // embaixo). Até 16:9 nada muda.
    static const bool hybrid = [] {
        const char *v = std::getenv("DWDS_WS_FOV");
        return !(v && v[0] == 'm');
    }();
    constexpr float kWidestScene = (16.0f / 9.0f) / (4.0f / 3.0f);
    // Só a câmera do cenário: as da interface (2D e 3D, como a do HUD) continuam só estreitadas.
    const float crop = hybrid && is_scene_camera(c) && !zoom && f > kWidestScene ? f / kWidestScene : 1.0f;
    if (zoom) c.f[14] = std::bit_cast<std::uint32_t>(std::bit_cast<float>(c.f[14]) * f);
    else {
        c.f[13] = std::bit_cast<std::uint32_t>(std::bit_cast<float>(c.f[13]) / f * crop);
        c.f[14] = std::bit_cast<std::uint32_t>(std::bit_cast<float>(c.f[14]) * crop);
    }
    // Frustum: largo na medida em que o cenário alarga; o do disco no zoom (mesma largura do 4:3).
    // Só troca a constante se ela é a do disco ou a que nós mesmos escrevemos: nunca sobre outra coisa.
    static std::uint32_t written = std::bit_cast<std::uint32_t>(kFrustumHalfWidth43);
    const std::uint32_t was = ps2::ld32(kFrustumHalfWidth), disc = std::bit_cast<std::uint32_t>(kFrustumHalfWidth43);
    if (is_scene_camera(c) && (was == disc || was == written)) {
        written = zoom ? disc : std::bit_cast<std::uint32_t>(kFrustumHalfWidth43 * f / crop);
        ps2::st32(kFrustumHalfWidth, written);
    }
}

bool flag(const char *name) {
    const char *v = std::getenv(name);
    return !(v && std::atoi(v) == 0);
}

// Meio da imagem visível: FBW x 64 / 2 (256 aqui). O scissor do jogo vai até 639, não serve.
float frame_centre(const ps2::GsPrimInfo &p) {
    const std::uint32_t fbw = (p.frame >> 16) & 0x3Fu;
    return fbw ? static_cast<float>(fbw * 32u) : 256.0f;
}

// Vídeo: faixas de sprite com textura, de 16 linhas, pelo caminho 2 com Z = FFFF00 -> 4:3 no meio.
bool squeeze_movie(ps2::GsPrimInfo &p, float f) {
    // só sprites com textura: clarões de tela cheia das cenas (sprites lisos no mesmo Z) ficam de ponta a ponta
    if (p.path != 2 || (p.prim & 7u) != 6u || !(p.prim & 0x10u) || p.z[0] != 0xFFFF00u || p.z[1] != 0xFFFF00u) return false;
    const float c = frame_centre(p);
    for (int i = 0; i < p.count; ++i) p.x[i] = c + (p.x[i] - c) / f;
    return true;
}

// Texto dos diálogos em coordenadas de tela (sprites do VU1, Q = 1, Z = FFFFFD). A origem de cada linha o jogo
// já calcula pela projeção; o avanço das letras é de 4:3. Cada texto é estreitado em torno do
// próprio começo: letras seguidas na mesma altura, cada uma um avanço à direita da anterior (cada
// letra vem em dois sprites: a sombra, 2 px à direita, e depois a letra).
// Quanto a caixa de diálogo alarga para cada lado, em pixels do quadro: até a borda da tela ou, com
// DWDS_WS_DIALOG=16:9 (opção do launcher para o 21:9), só até a largura de uma tela 16:9 no meio.
float dialog_edge(float c, float f) {
    static const bool narrow = [] {
        const char *v = std::getenv("DWDS_WS_DIALOG");
        return v && v[0] == '1';
    }();
    constexpr float k169 = (16.0f / 9.0f) / (4.0f / 3.0f);
    return narrow && f > k169 ? (c / f) * (k169 - 1.0f) : c - c / f;
}

// Quadro em que o corpo de uma caixa de diálogo foi visto (widen_dialog) e a faixa da tela dela.
std::uint64_t g_dialog_frame = ~0ull;
bool dialog_open() { return g_dialog_frame != ~0ull && ps2::frame_count() - g_dialog_frame <= 1; }
bool in_dialog_band(const ps2::GsPrimInfo &p, float y0, float y1) {
    const float height = frame_centre(p) * 2.0f * 448.0f / 512.0f;     // 448 linhas para 512 de largura
    return y0 >= 0.6f * height && y1 <= 1.02f * height;
}

bool squeeze_text(ps2::GsPrimInfo &p, float f) {
    // Só os sprites de texto (diálogos: Q = 1, Z no máximo). As letras dos menus e dos painéis de
    // comando da batalha (faixas de 2 triângulos, Z da camada 2D) o jogo já projeta: em 16:9 elas
    // saem 0,75x mais estreitas sozinhas (medido com PS2_CAPTURE: 12,4 -> 9,3 px no menu do
    // triângulo, 7,9 -> 5,9 px na batalha); espremer de novo embolava as letras.
    if (p.path != 1 || !(p.prim & 0x100u) || (p.prim & 7u) != 6u) return false;
    for (int i = 0; i < p.count; ++i)
        if (p.q[i] != 1.0f || p.z[i] < 0xFFFF00u) return false;
    static float line_y = -1e9f, line_x = -1e9f, last_x = -1e9f;
    float x = p.x[0], y = p.y[0];
    for (int i = 1; i < p.count; ++i) {
        x = std::min(x, p.x[i]);
        y = std::min(y, p.y[i]);
    }
    // Mesmo texto: a letra logo depois da própria sombra (2 px à esquerda dela) ou a sombra da
    // letra seguinte (avanço de 14 a 17 px; os espaços também são desenhados). Qualquer outro salto
    // é outro texto na mesma linha, com origem própria já projetada -- nas legendas das cenas o nome
    // e a fala vêm assim, e em 21:9 a fala começa só 3 px depois da última letra do nome.
    const float step = x - last_x;
    const bool same_text = (step >= -3.0f && step <= -1.0f) || (step >= 10.0f && step <= 20.0f);
    if (std::fabs(y - line_y) > 3.0f || !same_text) {
        line_y = y;
        line_x = x;
    }
    last_x = x;
    // Dentro da caixa de diálogo o nome e o texto acompanham a borda esquerda da caixa alargada,
    // junto com o retrato (como no original, em que ficam logo ao lado dele).
    float y1 = p.y[0];
    for (int i = 1; i < p.count; ++i) y1 = std::max(y1, p.y[i]);
    const float c = frame_centre(p), shift = dialog_open() && in_dialog_band(p, y, y1) ? dialog_edge(c, f) : 0.0f;
    for (int i = 0; i < p.count; ++i) p.x[i] = line_x - shift + (p.x[i] - line_x) / f;
    return true;
}

// Textura de "fundo de tela cheia": algum pacote do VU1 (um XGKICK) com ela cobriu há pouco a
// coluna 4:3 inteira. O efeito do aviso de batalha ("Battle Drive") é uma grade de hexágonos feita
// sob medida para a tela 4:3 e desenhada em vários pacotes, cada um com um pedaço: marcar a textura
// faz a grade inteira esticar junto, sem desalinhar. Só contam pacotes de uma textura só (os
// pedaços da grade); uma textura marcada vale por 30 quadros sem reaparecer.
bool fullscreen_texture(const ps2::GsPrimInfo &p, float c, float edge) {
    static std::unordered_map<std::uint64_t, std::uint64_t> marked;
    const std::uint64_t key = p.tex0 & ((1ull << 34) - 1);     // TBP, TBW, PSM, TW, TH
    const std::uint64_t now = ps2::frame_count();
    // só pacotes de uma textura: diálogos e HUD vêm num pacote só com várias (caixa, retrato, fundo)
    if (p.group_x0 <= p.group_x1 && p.group_textures <= 1 && p.group_x0 <= edge + 2.0f && p.group_x1 >= 2.0f * c - edge - 2.0f)
        marked[key] = now;
    const auto it = marked.find(key);
    return it != marked.end() && now - it->second <= 30;
}

// Camada 2D projetada (Q constante com w perto de 32000): já sai 4:3 no meio pela projeção.
//   - Texturas de fundo de tela cheia (acima): a peça é esticada por inteiro até a largura da tela.
//   - Fundos e barras baixas e compridas que encostam na borda da coluna 4:3: só os vértices da
//     borda vão até a borda da tela.
// O mundo 3D não aparece mais dos lados dos menus; painéis, ícones, logos e retratos ficam em 4:3.
bool stretch_backdrop(ps2::GsPrimInfo &p, float f) {
    if (p.path != 1) return false;
    const float q = p.q[0];
    if (!(q > 1.0f / 33000.0f && q < 1.0f / 30000.0f)) return false;
    float x0 = p.x[0], x1 = p.x[0], y0 = p.y[0], y1 = p.y[0];
    for (int i = 1; i < p.count; ++i) {
        if (p.q[i] != q) return false;
        x0 = std::min(x0, p.x[i]);
        x1 = std::max(x1, p.x[i]);
        y0 = std::min(y0, p.y[i]);
        y1 = std::max(y1, p.y[i]);
    }
    const float c = frame_centre(p), edge = c - c / f;     // borda esquerda da coluna 4:3
    if ((p.prim & 0x10u) && fullscreen_texture(p, c, edge)) {
        for (int i = 0; i < p.count; ++i) p.x[i] = c + (p.x[i] - c) * f;
        return true;
    }
    const float left = edge + 1.5f, right = 2.0f * c - edge - 1.5f;
    if (x0 > left && x1 < right) return false;
    // barra: baixa e comprida (as do rodapé têm 154 px de 512); rótulos pequenos que começam um
    // pouco fora da tela no original, como o "LOAD" do menu do triângulo (65 x 20 px em x = -9),
    // ficam como estão
    const float column = 2.0f * c / f;
    const bool backdrop = (x1 - x0) >= 0.9f * column, bar = (y1 - y0) <= 64.0f && (x1 - x0) >= 0.25f * column;
    if (!backdrop && !bar) return false;
    for (int i = 0; i < p.count; ++i) {
        if (p.x[i] <= left) p.x[i] -= edge;
        else if (p.x[i] >= right) p.x[i] += edge;
    }
    return true;
}

// Caixa de diálogo de ponta a ponta, com o arranjo do original: retrato no canto esquerdo, nome e
// texto ao lado dele, logo "MESSAGE" e o brilho azul atrás dele no canto direito. O diálogo ocupa a
// faixa de baixo da tela (y 286..446 de 448) e cada peça vem num pacote próprio. O corpo da caixa
// -- peça da camada 2D nessa faixa cobrindo >= 80% da coluna -- marca que há diálogo naquele
// quadro; só então, na faixa:
//   - corpo e sombra da caixa (peças largas de textura pequena, esticada: 32 px de largura) e peças
//     baixas (<= 40 px: as três partes da linha do nome, o logo, o botão X): vértices à esquerda do
//     meio vão até a borda esquerda, os da direita até a direita -- a caixa alarga sem deformar os
//     cantos e os enfeites acompanham as bordas;
//   - enfeites largos de textura própria (>= 64 px), que esticados ficariam deformados: a
//     marca-d'água "DIGIMON WORLD" fica no meio;
//   - peças altas e estreitas (retrato, que começa acima da caixa; a boca animada por cima dele;
//     as duas curvas de brilho azul, embaixo à esquerda e em cima à direita atrás do "MESSAGE";
//     pontas da caixa): inteiras para o lado em que estão, sem esticar.
// O nome e o texto são deslocados em squeeze_text. Sem o corpo da caixa nada disto vale (a tela de
// carregar tem slots largos na mesma faixa).
bool widen_dialog(ps2::GsPrimInfo &p, float f) {
    if (p.path != 1) return false;
    const float q = p.q[0];
    if (!(q > 1.0f / 33000.0f && q < 1.0f / 30000.0f)) return false;
    float x0 = p.x[0], x1 = p.x[0], y0 = p.y[0], y1 = p.y[0];
    for (int i = 1; i < p.count; ++i) {
        if (p.q[i] != q) return false;
        x0 = std::min(x0, p.x[i]);
        x1 = std::max(x1, p.x[i]);
        y0 = std::min(y0, p.y[i]);
        y1 = std::max(y1, p.y[i]);
    }
    const float c = frame_centre(p), column = 2.0f * c / f, edge = dialog_edge(c, f);
    const std::uint32_t texture_width = 1u << ((p.tex0 >> 26) & 15u);
    const bool wide = x1 - x0 >= 0.5f * column;
    // o retrato começa acima da caixa e vai até o pé da tela: y 237..448 e 136 px de largura nas
    // pessoas; y 171..466 (passa do pé) e 184 px no Creepymon
    const float height = 2.0f * c * 448.0f / 512.0f;
    const bool portrait = x1 - x0 < 0.6f * column && y1 - y0 >= 0.4f * height && y0 >= 0.25f * height && y1 >= 0.95f * height && y1 <= 1.1f * height;
    if (!in_dialog_band(p, y0, y1) && !portrait) return false;
    if (x1 - x0 >= 0.8f * column && texture_width < 64) g_dialog_frame = ps2::frame_count();
    if (!dialog_open()) return false;
    if (wide && !portrait && (p.prim & 0x10u) && texture_width >= 64) return false;     // marca-d'água: fica no meio
    if (portrait || (!wide && y1 - y0 > 40.0f)) {
        const float move = 0.5f * (x0 + x1) < c ? -edge : edge;
        for (int i = 0; i < p.count; ++i) p.x[i] += move;
        return true;
    }
    for (int i = 0; i < p.count; ++i) p.x[i] += p.x[i] < c ? -edge : edge;
    return true;
}

// Tela "Now Loading": outra camada 2D projetada (w = 27000, na frente da dos menus), com um fundo
// preto do tamanho da tela 4:3, o logo do jogo em cima à esquerda e "Now Loading..." embaixo à
// direita. O fundo (cobre a coluna 4:3 inteira, na largura e na altura) marca o quadro e vai de
// ponta a ponta; as outras peças da camada vão inteiras para o canto do lado em que estão, sem
// esticar -- como no original, em que ficam nos cantos da tela.
bool widen_loading(ps2::GsPrimInfo &p, float f) {
    if (p.path != 1) return false;
    const float q = p.q[0];
    if (!(q > 1.0f / 28000.0f && q < 1.0f / 26000.0f)) return false;
    float x0 = p.x[0], x1 = p.x[0], y0 = p.y[0], y1 = p.y[0];
    for (int i = 1; i < p.count; ++i) {
        if (p.q[i] != q) return false;
        x0 = std::min(x0, p.x[i]);
        x1 = std::max(x1, p.x[i]);
        y0 = std::min(y0, p.y[i]);
        y1 = std::max(y1, p.y[i]);
    }
    const float c = frame_centre(p), column = 2.0f * c / f, edge = c - c / f;
    const float height = 2.0f * c * 448.0f / 512.0f;
    static std::uint64_t loading_frame = ~0ull;
    const std::uint64_t now = ps2::frame_count();
    if (x1 - x0 >= 0.95f * column && y1 - y0 >= 0.95f * height) {
        loading_frame = now;
        for (int i = 0; i < p.count; ++i) p.x[i] += p.x[i] < c ? -edge : edge;
        return true;
    }
    if (loading_frame == ~0ull || now - loading_frame > 1) return false;
    const float move = 0.5f * (x0 + x1) < c ? -edge : edge;
    for (int i = 0; i < p.count; ++i) p.x[i] += move;
    return true;
}

bool filter_2d(ps2::GsPrimInfo &p) {
    static const bool on = flag("DWDS_WS_2D");
    const float f = wide_factor();
    if (f == 1.0f || !on) return false;
    return squeeze_movie(p, f) || squeeze_text(p, f) || widen_loading(p, f) || stretch_backdrop(p, f) || widen_dialog(p, f);
}

const bool g_registered = (ps2::set_probe(kViewScreenMatrix, on_view_screen_matrix), ps2::set_gs_prim_filter(filter_2d), true);

}

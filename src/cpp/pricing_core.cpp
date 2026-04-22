#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <vector>
#include <map>
#include <algorithm>

using namespace std;
namespace py = pybind11;

enum ChoiceType { NONE, PIECE, V_CUT, H_CUT };

struct Decision {
    ChoiceType type;
    int value;
    Decision() : type(NONE), value(-1) {}
    Decision(ChoiceType t, int v) : type(t), value(v) {}
};

struct Piece {
    int id;
    int w, h;
    double dual_val;
};

void ricostruisci(int w, int h, int H, const vector<Decision>& scelte, map<int, int>& conteggio) {
    if (w <= 0 || h <= 0) return;
    const Decision& d = scelte[w * (H + 1) + h];
    switch (d.type) {
        case PIECE:
            conteggio[d.value]++;
            break;
        case V_CUT:
            ricostruisci(d.value, h, H, scelte, conteggio);
            ricostruisci(w - d.value, h, H, scelte, conteggio);
            break;
        case H_CUT:
            ricostruisci(w, d.value, H, scelte, conteggio);
            ricostruisci(w, h - d.value, H, scelte, conteggio);
            break;
        default: break;
    }
}

pair<double, map<int, int>> solve_pricing_cpp(int W, int H, const vector<Piece>& pieces) {
    // --- CALCOLO AUTOMATICO DELLO STEP ---
    // Se la lastra è > 1000, usa step 10. Se > 2000, step 20. Sotto 500, step 1.
    int max_dim = max(W, H);
    int step = 1;
    if (max_dim > 2500) step = 25;
    else if (max_dim > 1500) step = 15;
    else if (max_dim > 800) step = 5;

    int size = (W + 1) * (H + 1);
    vector<double> dp(size, 0.0);
    vector<Decision> scelte(size);

    int min_w = 1e9, min_h = 1e9;
    for (const auto& p : pieces) {
        min_w = min(min_w, p.w);
        min_h = min(min_h, p.h);
    }

    for (int w = 1; w <= W; w++) {
        for (int h = 1; h <= H; h++) {
            int idx = w * (H + 1) + h;

            // Trascinamento dei valori per non perdere i massimi tra gli step
            if (w > 1) {
                int prev_w_idx = (w - 1) * (H + 1) + h;
                if (dp[prev_w_idx] > dp[idx]) {
                    dp[idx] = dp[prev_w_idx];
                    scelte[idx] = scelte[prev_w_idx];
                }
            }
            if (h > 1) {
                int prev_h_idx = w * (H + 1) + (h - 1);
                if (dp[prev_h_idx] > dp[idx]) {
                    dp[idx] = prev_h_idx; // Errore corretto qui sotto
                    dp[idx] = dp[prev_h_idx];
                    scelte[idx] = scelte[prev_h_idx];
                }
            }

            if (w < min_w || h < min_h) continue;

            // Inserimento pezzi (sempre preciso al millimetro)
            for (const auto& p : pieces) {
                if (p.w <= w && p.h <= h && p.dual_val > dp[idx]) {
                    dp[idx] = p.dual_val;
                    scelte[idx] = {PIECE, p.id};
                }
            }

            // Tagli Verticali (solo se w è multiplo dello step o è la fine della lastra)
            if (w % step == 0 || w == W) {
                for (int i = step; i <= w / 2; i += step) {
                    double v = dp[i * (H + 1) + h] + dp[(w - i) * (H + 1) + h];
                    if (v > dp[idx]) {
                        dp[idx] = v;
                        scelte[idx] = {V_CUT, i};
                    }
                }
            }

            // Tagli Orizzontali (solo se h è multiplo dello step o è la fine della lastra)
            if (h % step == 0 || h == H) {
                for (int j = step; j <= h / 2; j += step) {
                    double v = dp[w * (H + 1) + j] + dp[w * (H + 1) + (h - j)];
                    if (v > dp[idx]) {
                        dp[idx] = v;
                        scelte[idx] = {H_CUT, j};
                    }
                }
            }
        }
    }

    double max_val = dp[W * (H + 1) + H];
    map<int, int> pezzi_usati;
    if (max_val > 1e-7) {
        ricostruisci(W, H, H, scelte, pezzi_usati);
    }

    return {max_val, pezzi_usati};
}

PYBIND11_MODULE(pricing_cpp, m) {
    py::class_<Piece>(m, "Piece")
        .def(py::init<int, int, int, double>())
        .def_readwrite("id", &Piece::id)
        .def_readwrite("w", &Piece::w)
        .def_readwrite("h", &Piece::h)
        .def_readwrite("dual_val", &Piece::dual_val);

    m.def("solve_pricing", &solve_pricing_cpp);
}
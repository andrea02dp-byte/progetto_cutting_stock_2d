#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <vector>
#include <map>
#include <algorithm>

using namespace std;
namespace py = pybind11;


// ============================================================
// TIPI DI DECISIONE
// ============================================================

enum ChoiceType {
    NONE,
    PIECE,
    V_CUT,
    H_CUT
};


// ============================================================
// DECISIONE DI BACKTRACKING
// ============================================================

struct Decision {

    ChoiceType type;
    int value;

    Decision()
        : type(NONE), value(-1) {}

    Decision(ChoiceType t, int v)
        : type(t), value(v) {}
};


// ============================================================
// PEZZO
// ============================================================

struct Piece {

    int id;
    int w;
    int h;
    double dual_val;
};


// ============================================================
// CALCOLO DELLO STEP
//
// Lo step dipende  dalla dimensione massima della lastra.
//
// Questa scelta è deterministica perche
// evita di introdurre ulteriori analisi durante il pricing
// mantenendo prevedibile il tempo di calcolo.
// ============================================================
int calcola_step(int W, int H) {

    int max_dim = max(W, H);

    int step;

    if (max_dim <= 1000)
        step = max_dim / 80;

    else if (max_dim <= 2000)
        step = max_dim / 100;

    else if (max_dim <= 4000)
        step = max_dim / 120;

    else
        step = max_dim / 150;

    return max(1, step);
}



// ============================================================
// RICOSTRUZIONE DEL PATTERN
// ============================================================

void ricostruisci(
    int w,
    int h,
    int H,
    const vector<Decision>& scelte,
    map<int, int>& conteggio
) {

    if (w <= 0 || h <= 0)
        return;

    const Decision& d =
        scelte[w * (H + 1) + h];

    switch (d.type) {

        case PIECE:

            conteggio[d.value]++;
            break;


        case V_CUT:

            ricostruisci(
                d.value,
                h,
                H,
                scelte,
                conteggio
            );

            ricostruisci(
                w - d.value,
                h,
                H,
                scelte,
                conteggio
            );

            break;


        case H_CUT:

            ricostruisci(
                w,
                d.value,
                H,
                scelte,
                conteggio
            );

            ricostruisci(
                w,
                h - d.value,
                H,
                scelte,
                conteggio
            );

            break;


        default:
            break;
    }
}


// ============================================================
// PRICING
// ============================================================

pair<double, map<int, int>> solve_pricing_cpp(
    int W,
    int H,
    const vector<Piece>& pieces
) {

    // ========================================================
    // STEP
    // ========================================================

    int step = calcola_step(W, H);


    // ========================================================
    // MATRICE DP
    // ========================================================

    const int stride = H + 1;

    const int size =
        (W + 1) * stride;

    vector<double> dp(
        size,
        0.0
    );

    vector<Decision> scelte(
        size
    );


    // ========================================================
    // DIMENSIONI MINIME DEI PEZZI
    //
    // Permettono di evitare immediatamente stati nei quali
    // nessun pezzo può essere inserito.
    // ========================================================

    int min_w = 1e9;
    int min_h = 1e9;

    for (const auto& p : pieces) {

        min_w = min(min_w, p.w);
        min_h = min(min_h, p.h);
    }


    // ========================================================
    // PROGRAMMAZIONE DINAMICA
    // ========================================================

    for (int w = 1; w <= W; ++w) {

        for (int h = 1; h <= H; ++h) {

            const int idx =
                w * stride + h;


            // =================================================
            // TRASCINAMENTO SULLA LARGHEZZA
            // =================================================

            if (w > 1) {

                const int prev =
                    (w - 1) * stride + h;

                if (dp[prev] > dp[idx]) {

                    dp[idx] = dp[prev];

                    scelte[idx] =
                        scelte[prev];
                }
            }


            // =================================================
            // TRASCINAMENTO SULL'ALTEZZA
            // =================================================

            if (h > 1) {

                const int prev =
                    w * stride + (h - 1);

                if (dp[prev] > dp[idx]) {

                    dp[idx] = dp[prev];

                    scelte[idx] =
                        scelte[prev];
                }
            }


            // =================================================
            // NESSUN PEZZO PUÒ ENTRARE
            // =================================================

            if (w < min_w || h < min_h)
                continue;


            // =================================================
            // INSERIMENTO PEZZI
            //
    
            // =================================================

            for (const auto& p : pieces) {

                if (p.w <= w &&
                    p.h <= h &&
                    p.dual_val > dp[idx]) {

                    dp[idx] =
                        p.dual_val;

                    scelte[idx] =
                        Decision(
                            PIECE,
                            p.id
                        );
                }
            }


            // =================================================
            // TAGLI VERTICALI
            //
            // Si usano soltanto tagli multipli dello
            // step sfruttando la simmetria (w/2)
            // =================================================

            if (w >= 2) {

                for (
                    int cut = step;
                    cut <= w / 2;
                    cut += step
                ) {

                    const double value =
                        dp[cut * stride + h]
                        +
                        dp[(w - cut) * stride + h];


                    if (value > dp[idx]) {

                        dp[idx] = value;

                        scelte[idx] =
                            Decision(
                                V_CUT,
                                cut
                            );
                    }
                }
            }


            // =================================================
            // TAGLI ORIZZONTALI
            //
            // Anche in questo caso si sfrutta la simmetria.
            // =================================================

            if (h >= 2) {

                for (
                    int cut = step;
                    cut <= h / 2;
                    cut += step
                ) {

                    const double value =
                        dp[w * stride + cut]
                        +
                        dp[w * stride + (h - cut)];


                    if (value > dp[idx]) {

                        dp[idx] = value;

                        scelte[idx] =
                            Decision(
                                H_CUT,
                                cut
                            );
                    }
                }
            }
        }
    }


    // ========================================================
    // VALORE OTTIMO DEL PRICING
    // ========================================================

    const double max_val =
        dp[W * stride + H];


    // ========================================================
    // BACKTRACKING
    // ========================================================

    map<int, int> pezzi_usati;

    if (max_val > 1e-7) {

        ricostruisci(
            W,
            H,
            H,
            scelte,
            pezzi_usati
        );
    }


    return {
        max_val,
        pezzi_usati
    };
}


// ============================================================
// PYBIND11
// ============================================================

PYBIND11_MODULE(pricing_cpp, m) {

    py::class_<Piece>(
        m,
        "Piece"
    )

        .def(
            py::init<
                int,
                int,
                int,
                double
            >()
        )

        .def_readwrite(
            "id",
            &Piece::id
        )

        .def_readwrite(
            "w",
            &Piece::w
        )

        .def_readwrite(
            "h",
            &Piece::h
        )

        .def_readwrite(
            "dual_val",
            &Piece::dual_val
        );


    m.def(
        "solve_pricing",
        &solve_pricing_cpp
    );
}
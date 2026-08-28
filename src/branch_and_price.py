import pulp
import math


# ============================================================
# PARAMETRI
# ============================================================

MAX_NODES = 5000


# ============================================================
# RESTRICTED MASTER PROBLEM
# ============================================================

def solve_rmp(
    plates,
    pieces,
    patterns,
    extra_constraints=None,
    integer=False
):
    """
    Risolve il Restricted Master Problem.

    integer=False:
        rilassamento LP utilizzato nel Branch-and-Bound.

    integer=True:
        Restricted Master intero utilizzato per ottenere
        una soluzione iniziale (incumbent).
    """

    model = pulp.LpProblem(
        "Restricted_Master",
        pulp.LpMinimize
    )

    # --------------------------------------------------------
    # VARIABILI DEI PATTERN
    # --------------------------------------------------------

    x = [
        pulp.LpVariable(
            f"x_{p}",
            lowBound=0,
            cat="Integer" if integer else "Continuous"
        )
        for p in range(len(patterns))
    ]

    # --------------------------------------------------------
    # SLACK
    # --------------------------------------------------------

    slack = [
        pulp.LpVariable(
            f"slack_{i}",
            lowBound=0,
            upBound=piece.demand,
            cat="Integer" if integer else "Continuous"
        )
        for i, piece in enumerate(pieces)
    ]

    # --------------------------------------------------------
    # PENALITÀ DINAMICA
    # --------------------------------------------------------

    #
    # La penalità deve essere maggiore del massimo numero
    # di lastre disponibili.
    #
    # In questo modo il solver preferisce soddisfare la domanda
    # piuttosto che risparmiare una lastra.
    #
    # Esempio:
    # 80 + 120 lastre disponibili -> BIG_M = 201
    #

    BIG_M = sum(
        plate.quantity
        for plate in plates
    ) + 1

    # --------------------------------------------------------
    # FUNZIONE OBIETTIVO
    # --------------------------------------------------------

    model += (
        pulp.lpSum(x)
        + BIG_M * pulp.lpSum(slack)
    )

    # --------------------------------------------------------
    # VINCOLI DI DOMANDA
    # --------------------------------------------------------

    for i, piece in enumerate(pieces):
        model += (
            pulp.lpSum(
                x[p] * patterns[p].get_count(piece.id)
                for p in range(len(patterns))
            )
            + slack[i]
            >= piece.demand
        )

    # --------------------------------------------------------
    # VINCOLI DI DISPONIBILITÀ DELLE LASTRE
    # --------------------------------------------------------

    for plate in plates:
        model += (
            pulp.lpSum(
                x[p]
                for p in range(len(patterns))
                if patterns[p].plate_id == plate.id
            )
            <= plate.quantity
        )

    # --------------------------------------------------------
    # VINCOLI DI BRANCHING
    # --------------------------------------------------------

    if extra_constraints:
        for p, sense, value in extra_constraints:

            if sense == "<=":
                model += (
                    x[p] <= value
                )

            elif sense == ">=":
                model += (
                    x[p] >= value
                )

    # --------------------------------------------------------
    # RISOLUZIONE
    # --------------------------------------------------------

    model.solve(
        pulp.PULP_CBC_CMD(msg=0)
    )

    if pulp.LpStatus[model.status] != "Optimal":
        return None

    # --------------------------------------------------------
    # RISULTATO
    # --------------------------------------------------------

    return {
        "objective": pulp.value(model.objective),

        "x": [
            pulp.value(var) or 0
            for var in x
        ],

        "slack": [
            pulp.value(var) or 0
            for var in slack
        ]
    }


# ============================================================
# BRANCH-AND-BOUND SUL RESTRICTED MASTER
# ============================================================

def run_branch_and_price(
    plates,
    pieces,
    patterns
):

    print(
        "\n--- Branch-and-Bound sul Restricted Master ---"
    )

    # ========================================================
    # 1. SOLUZIONE INTERA INIZIALE
    # ========================================================

    print(
        "Ricerca soluzione intera iniziale..."
    )

    incumbent = solve_rmp(
        plates,
        pieces,
        patterns,
        integer=True
    )

    if incumbent is None:
        print(
            " Nessuna soluzione intera trovata."
        )
        return None

    # --------------------------------------------------------
    # Salviamo il primo incumbent
    # --------------------------------------------------------

    best_objective = incumbent["objective"]

    best_solution = {
        p: int(round(value))
        for p, value in enumerate(incumbent["x"])
        if value > 1e-6
    }

    print(
        f"Soluzione intera iniziale: "
        f"{best_objective:.4f} lastre/costo"
    )

    # ========================================================
    # 2. STACK DEI NODI
    # ========================================================

    # Ogni elemento contiene i vincoli di branching
    # appartenenti a quel nodo.

    nodes = [[]]
    explored_nodes = 0

    # ========================================================
    # 3. BRANCH-AND-BOUND
    # ========================================================

    while nodes:

        # ----------------------------------------------------
        # LIMITAZIONE DEL NUMERO DI NODI
        # ----------------------------------------------------

        if explored_nodes >= MAX_NODES:
            print(
                f"\n Raggiunto il limite di "
                f"{MAX_NODES} nodi."
            )
            break

        # ----------------------------------------------------
        # PRELEVIAMO UN NODO
        # ----------------------------------------------------

        constraints = nodes.pop()
        explored_nodes += 1

        # ----------------------------------------------------
        # RISOLVIAMO IL RILASSAMENTO LP
        # ----------------------------------------------------

        result = solve_rmp(
            plates,
            pieces,
            patterns,
            constraints,
            integer=False
        )

        # ----------------------------------------------------
        # NODO INFEASIBLE
        # ----------------------------------------------------

        if result is None:
            continue

        lower_bound = result["objective"]

        # ----------------------------------------------------
        # PRUNING PER BOUND
        # ----------------------------------------------------

        if lower_bound >= best_objective - 1e-6:
            continue

        # ====================================================
        # CERCA LA MIGLIORE VARIABILE FRAZIONARIA
        # ====================================================

        fractional_pattern = None
        fractional_value = None
        best_fractionality = 0.0

        for p, value in enumerate(result["x"]):

            if value <= 1e-6:
                continue

            # Distanza dall'intero più vicino

            fractionality = abs(
                value - round(value)
            )

            # Ignoriamo valori praticamente interi

            if fractionality <= 1e-6:
                continue

            # Preferiamo variabili vicine a 0.5

            if fractionality > best_fractionality:
                best_fractionality = fractionality
                fractional_pattern = p
                fractional_value = value

        # ====================================================
        # SOLUZIONE INTERA
        # ====================================================

        if fractional_pattern is None:

            candidate = {
                p: int(round(value))
                for p, value in enumerate(result["x"])
                if value > 1e-6
            }

            candidate_obj = sum(
                candidate.values()
            )

            # ------------------------------------------------
            # NUOVO INCUMBENT
            # ------------------------------------------------

            if candidate_obj < best_objective:

                best_objective = candidate_obj
                best_solution = candidate

                print(
                    f"Nuovo incumbent: "
                    f"{best_objective:.0f} lastre"
                )

            continue

        # ====================================================
        # BRANCHING
        # ====================================================

        p = fractional_pattern

        lower = math.floor(
            fractional_value
        )

        upper = math.ceil(
            fractional_value
        )

        # ----------------------------------------------------
        # RAMO SINISTRO
        #
        # x[p] <= floor(x[p])
        # ----------------------------------------------------

        left_constraints = (
            constraints
            + [(p, "<=", lower)]
        )

        # ----------------------------------------------------
        # RAMO DESTRO
        #
        # x[p] >= ceil(x[p])
        # ----------------------------------------------------

        right_constraints = (
            constraints
            + [(p, ">=", upper)]
        )

        # ----------------------------------------------------
        # Inserimento nello stack
        # ----------------------------------------------------

        nodes.append(
            left_constraints
        )

        nodes.append(
            right_constraints
        )

        # ----------------------------------------------------
        # STAMPA PERIODICA
        # ----------------------------------------------------

        if explored_nodes % 100 == 0:

            print(
                f"Nodi esplorati: "
                f"{explored_nodes} | "
                f"Nodi aperti: "
                f"{len(nodes)} | "
                f"Best: "
                f"{best_objective:.0f}"
            )

    # ========================================================
    # 4. RISULTATO FINALE
    # ========================================================

    print(
        f"\nNodi esplorati: "
        f"{explored_nodes}"
    )

    print(
        f"Miglior soluzione: "
        f"{best_objective:.0f} lastre/costo"
    )

    # ========================================================
    # 5. CONTROLLO DOMANDA
    # ========================================================

    missing_total = 0

    for piece in pieces:

        produced = sum(
            best_solution.get(p, 0)
            * patterns[p].get_count(piece.id)
            for p in range(len(patterns))
        )

        missing = max(
            0,
            piece.demand - produced
        )

        if missing > 0:

            missing_total += missing

            print(
                f" - Pezzo {piece.id}: "
                f"{missing:.0f} unità non tagliate"
            )

    # ========================================================
    # 6. REPORT DOMANDA
    # ========================================================

    if missing_total == 0:

        print(
            "\n Tutta la domanda è stata soddisfatta."
        )

    else:

        print(
            f"\n Pezzi mancanti: "
            f"{missing_total:.0f}"
        )

    # ========================================================
    # 7. RESTITUZIONE
    # ========================================================

    return best_solution
